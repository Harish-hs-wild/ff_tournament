import logging

from app.models.user import User

from app.services.auth_service import require_admin

from app.utils.security import hash_password

from sqlalchemy import select, func

from typing import Literal

from app.config import GOOGLE_CLIENT_ID

from app.services.auth_service import (
    verify_google_token,
    authenticate_google_user
)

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

# ======================================================
# RENDER HTML TEMPLATE
# ======================================================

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

            "csrf_token": get_csrf_token(request),

            "google_client_id": GOOGLE_CLIENT_ID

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

# ======================================================
# GOOGLE LOGIN
# ======================================================

@router.post("/auth/google")
@limiter.limit("5/minute")
def google_login(

    request: Request,

    credential: str = Form(
        ...,
        max_length=8192
    ),

    csrf_token: str = Form(...),

    password: str | None = Form(
        None,
        max_length=128
    ),

    db: Session = Depends(get_db)

):

    # Verify ArenaAI CSRF token

    verify_csrf(
        request,
        csrf_token
    )

    # Verify Google ID token

    google_data = verify_google_token(
        credential
    )

    try:

        # Login or create account

        user = authenticate_google_user(

            db=db,

            google_data=google_data,

            password=password

        )

        # Determine dashboard using database role

        if user.role == "admin":

            redirect_url = "/admin-dashboard.html"

        elif user.role == "player":

            redirect_url = "/player-home.html"

        else:

            raise HTTPException(
                status_code=403,
                detail="Invalid account role."
            )

        user_id = user.user_id

        db.commit()

    except HTTPException:

        db.rollback()

        raise

    except IntegrityError as exc:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Account conflict. Please sign in again."
        ) from exc

    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(
            "Google login database error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to complete Google login."
        ) from exc

    # Clear previous session

    request.session.clear()

    # Create authenticated session

    request.session["user_id"] = user_id

    # Generate new CSRF token

    get_csrf_token(request)

    return JSONResponse(

        content={

            "success": True,

            "message": "Google login successful.",

            "redirect": redirect_url

        },

        headers={

            "Cache-Control": "no-store"

        }

    )

# ======================================================
# ADMIN CREATE NEW USER
# ======================================================

@router.post("/admin/users/create", status_code=201)
@limiter.limit("20/minute")
def admin_create_user(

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
        min_length=12,
        max_length=128
    ),

    confirm_password: str = Form(
        ...,
        max_length=128
    ),

    role: Literal["admin", "player"] = Form(...),

    grant_admin: bool = Form(False),

    csrf_token: str = Form(...),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    # ==================================================
    # VERIFY CSRF TOKEN
    # ==================================================

    verify_csrf(
        request,
        csrf_token
    )


    # ==================================================
    # NORMALIZE USER DETAILS
    # ==================================================

    full_name = full_name.strip()

    email = email.strip().lower()


    # ==================================================
    # VALIDATE FULL NAME
    # ==================================================

    if not full_name:

        raise HTTPException(
            status_code=422,
            detail="Full name is required."
        )


    # ==================================================
    # VERIFY PASSWORD CONFIRMATION
    # ==================================================

    if password != confirm_password:

        raise HTTPException(
            status_code=422,
            detail="Passwords do not match."
        )


    # ==================================================
    # VERIFY ADMIN ACCESS CONFIRMATION
    # ==================================================

    if role == "admin" and not grant_admin:

        raise HTTPException(
            status_code=422,
            detail="Confirm administrator access."
        )


    # ==================================================
    # VALIDATE REGISTRATION DETAILS
    # ==================================================

    try:

        data = RegisterInput(

            full_name=full_name,

            email=email,

            password=password

        )

    except ValidationError as exc:

        raise HTTPException(
            status_code=422,
            detail=(
                "Enter valid account details. "
                "Password must contain at least 12 characters."
            )
        ) from exc


    try:

        # ==============================================
        # CHECK WHETHER EMAIL ALREADY EXISTS
        # ==============================================

        existing_user = db.scalar(

            select(User)

            .where(

                func.lower(User.email) == email

            )

        )


        if existing_user is not None:

            raise HTTPException(
                status_code=409,
                detail="An account already uses this email address."
            )


        # ==============================================
        # HASH PASSWORD
        # ==============================================

        hashed_password = hash_password(
            data.password
        )


        # ==============================================
        # CREATE NEW USER
        # ==============================================

        new_user = User(

            full_name=data.full_name,

            email=str(data.email).lower(),

            password_hash=hashed_password,

            role=role,

            is_active=True

        )


        # ==============================================
        # SAVE USER IN POSTGRESQL
        # ==============================================

        db.add(new_user)

        db.flush()

        new_user_id = new_user.user_id

        db.commit()


        # ==============================================
        # RETURN SUCCESS RESPONSE
        # ==============================================

        return {

            "success": True,

            "message": (
                "Admin account created successfully."
                if role == "admin"
                else "Player account created successfully."
            ),

            "user": {

                "user_id": new_user_id,

                "full_name": data.full_name,

                "email": str(data.email).lower(),

                "role": role,

                "is_active": True

            }

        }


    except HTTPException:

        db.rollback()

        raise


    except IntegrityError as exc:

        db.rollback()

        logger.error(
            "Create user integrity error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=409,
            detail="Account details conflict with an existing record."
        ) from exc


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(
            "Create user database error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to create the account."
        ) from exc