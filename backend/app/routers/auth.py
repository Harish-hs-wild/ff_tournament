import logging

from fastapi import (
    APIRouter,
    Request,
    Form,
    Depends,
    HTTPException
)

from fastapi.responses import (
    RedirectResponse,
    JSONResponse
)

from fastapi.templating import Jinja2Templates

from sqlalchemy.orm import Session

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError
)

from pydantic import ValidationError

from app.config import FRONTEND_DIR
from app.database import get_db

from app.schemas.auth import RegisterInput

from app.services.auth_service import (
    register_user,
    authenticate_user,
    get_current_user
)

from app.utils.security import (
    get_csrf_token,
    verify_csrf,
    limiter
)


logger = logging.getLogger(__name__)


# ==========================================
# ROUTER CONFIGURATION
# ==========================================

router = APIRouter(
    tags=["Authentication"]
)


templates = Jinja2Templates(
    directory=str(FRONTEND_DIR)
)


# ==========================================
# RENDER HTML TEMPLATE
# ==========================================

def render_page(
    request,
    page,
    error=None,
    status=200
):

    return templates.TemplateResponse(
        request=request,
        name=page,
        context={
            "error": error,
            "csrf_token": get_csrf_token(request)
        },
        status_code=status,
        headers={
            "Cache-Control": "no-store"
        }
    )


# ==========================================
# REDIRECT ACCORDING TO ROLE
# ==========================================

def redirect_user(user):

    if user.role == "admin":

        return RedirectResponse(
            url="/admin-dashboard.html",
            status_code=303
        )

    elif user.role == "player":

        return RedirectResponse(
            url="/player-home.html",
            status_code=303
        )

    raise HTTPException(
        status_code=403,
        detail="Invalid account role"
    )


# ==========================================
# DISPLAY COMMON LOGIN PAGE
# ==========================================

@router.get("/login")
@router.get("/login.html")
def login_page(
    request: Request,
    user=Depends(get_current_user)
):

    if user:

        return redirect_user(user)

    return render_page(
        request,
        "login.html"
    )


# ==========================================
# DISPLAY REGISTRATION PAGE
# ==========================================

@router.get("/register")
@router.get("/register.html")
def register_page(
    request: Request,
    user=Depends(get_current_user)
):

    if user:

        return redirect_user(user)

    return render_page(
        request,
        "register.html"
    )


# ==========================================
# REGISTER NEW PLAYER
# ==========================================

@router.post("/auth/register")
@limiter.limit("5/hour")
def register(

    request: Request,

    full_name: str = Form(
        ...,
        max_length=100
    ),

    email: str = Form(
        ...,
        max_length=254
    ),

    password: str = Form(
        ...,
        max_length=128
    ),

    confirm_password: str = Form(
        ...,
        max_length=128
    ),

    csrf_token: str = Form(...),

    db: Session = Depends(get_db)

):

    # Verify CSRF token

    verify_csrf(
        request,
        csrf_token
    )

    # Verify passwords match

    if password != confirm_password:

        return render_page(
            request,
            "register.html",
            "Passwords do not match.",
            400
        )

    # Validate registration details

    try:

        data = RegisterInput(
            full_name=full_name.strip(),
            email=email.strip(),
            password=password
        )

    except ValidationError:

        return render_page(
            request,
            "register.html",
            "Enter valid details. "
            "Password must contain at least 12 characters.",
            400
        )

    # Store account in PostgreSQL

    try:

        register_user(
            db=db,
            full_name=data.full_name,
            email=data.email,
            password=data.password
        )

    except IntegrityError:

        db.rollback()

        return render_page(
            request,
            "register.html",
            "Unable to create an account with these details.",
            400
        )

    except SQLAlchemyError as exc:

        db.rollback()

        # Avoid logging SQL parameters or password hashes

        logger.error(
            "Registration database error: %s",
            type(exc).__name__
        )

        return render_page(
            request,
            "register.html",
            "Unable to create account. Please try again.",
            500
        )

    # Redirect to common login page

    return RedirectResponse(
        url="/login",
        status_code=303
    )


# ==========================================
# COMMON ADMIN AND PLAYER LOGIN
# ==========================================

@router.post("/auth/login")
@limiter.limit("5/minute")
def login(

    request: Request,

    email: str = Form(
        ...,
        max_length=254
    ),

    password: str = Form(
        ...,
        max_length=128
    ),

    csrf_token: str = Form(...),

    db: Session = Depends(get_db)

):

    # Verify CSRF protection

    verify_csrf(
        request,
        csrf_token
    )

    # Verify account using PostgreSQL

    user = authenticate_user(
        db=db,
        email=email.strip().lower(),
        password=password
    )

    # Reject invalid credentials

    if user is None:

        return render_page(
            request,
            "login.html",
            "Invalid email or password.",
            401
        )

    # Remove previous session

    request.session.clear()

    # Create authenticated session

    request.session["user_id"] = user.user_id

    # Generate new security token

    get_csrf_token(request)

    # Redirect according to database role

    return redirect_user(user)


# ==========================================
# CURRENT USER DETAILS
# ==========================================

@router.get("/auth/me")
def current_user(
    user=Depends(get_current_user)
):

    if not user:

        raise HTTPException(
            status_code=401,
            detail="Not authenticated"
        )

    return JSONResponse(
        content={
            "user_id": user.user_id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role
        },
        headers={
            "Cache-Control": "no-store"
        }
    )


# ==========================================
# GET CSRF TOKEN
# ==========================================

@router.get("/auth/csrf")
def csrf(

    request: Request,

    user=Depends(get_current_user)

):

    if not user:

        raise HTTPException(
            status_code=401,
            detail="Not authenticated"
        )

    return JSONResponse(
        content={
            "csrf_token": get_csrf_token(request)
        },
        headers={
            "Cache-Control": "no-store"
        }
    )


# ==========================================
# LOGOUT
# ==========================================

@router.post("/auth/logout")
def logout(

    request: Request,

    csrf_token: str = Form(...)

):

    # Verify security token

    verify_csrf(
        request,
        csrf_token
    )

    # Clear current session

    request.session.clear()

    # Redirect to login

    return RedirectResponse(
        url="/login",
        status_code=303
    )

# ==========================================
# CURRENT SESSION FOR FRONTEND JAVASCRIPT
# ==========================================

@router.get("/api/v1/auth/me")
def frontend_current_user(

    request: Request,

    user=Depends(get_current_user)

):

    if not user or not user.is_active:

        raise HTTPException(
            status_code=401,
            detail="Please login again."
        )

    return JSONResponse(

        content={

            "id": user.user_id,

            "user_id": user.user_id,

            "name": user.full_name,

            "full_name": user.full_name,

            "email": user.email,

            "role": user.role,

            "csrf_token": get_csrf_token(request)
        },

        headers={
            "Cache-Control": "no-store"
        }
    )


# ==========================================
# JAVASCRIPT LOGOUT
# ==========================================

@router.post("/api/v1/auth/logout")
def frontend_logout(

    request: Request,

    user=Depends(get_current_user)

):

    if not user:

        raise HTTPException(
            status_code=401,
            detail="Not authenticated."
        )

    csrf_token = request.headers.get(
        "X-CSRF-Token"
    )

    if not csrf_token:

        raise HTTPException(
            status_code=403,
            detail="Missing CSRF token."
        )

    verify_csrf(
        request,
        csrf_token
    )

    request.session.clear()

    return {
        "success": True,
        "message": "Logged out successfully."
    }