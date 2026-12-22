from fastapi import (
    FastAPI,
    Request,
    Depends,
    HTTPException
)

from fastapi.responses import (
    FileResponse,
    RedirectResponse
)

from fastapi.staticfiles import StaticFiles

from starlette.middleware.sessions import SessionMiddleware

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import (
    FRONTEND_DIR,
    SESSION_SECRET,
    COOKIE_SECURE
)

from app.routers import (
    auth,
    tournament,
    player_scrims,
    player_team,
    admin_dashboard,
    rooms,
    result,
    admin_teams,
    disputes,
    analytics,
    assistant
)

from app.utils.security import (
    limiter,
    get_csrf_token
)

from app.services.auth_service import (
    get_current_user,
    require_admin
)


app = FastAPI(
    title="ArenaAI",
    description="Free Fire Tournament Management System",
    version="1.0.0"
)


# Rate limiting

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)


# Session middleware

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="arenaai_session",
    max_age=3600,
    same_site="strict",
    https_only=COOKIE_SECURE
)


# Serve frontend CSS and JavaScript

app.mount(
    "/assets",
    StaticFiles(
        directory=str(FRONTEND_DIR / "assets")
    ),
    name="assets"
)


# Authentication routes

app.include_router(auth.router)


# Admin dashboard

app.include_router(admin_dashboard.router)


# Tournament management

app.include_router(tournament.router)


# Player scrims

app.include_router(player_scrims.router)


# Player team management

app.include_router(player_team.router)

#rooms id for admins

app.include_router(rooms.router)


app.include_router(result.router)

# Admin team management

app.include_router(admin_teams.router)

# Dispute management

app.include_router(disputes.router)

# Admin analytics dashboard

app.include_router(analytics.router)

app.include_router(assistant.router)

# Public homepage

@app.get("/")
@app.get("/index.html")
def home():

    return FileResponse(
        FRONTEND_DIR / "index.html"
    )


# Protected admin API

@app.get("/api/admin/dashboard")
def admin_dashboard_api(
    admin=Depends(require_admin)
):

    return {
        "message": "Welcome to ArenaAI",
        "admin": admin.full_name,
        "role": admin.role
    }


# Serve protected frontend pages

@app.get("/{page}.html")
def protected_pages(
    page: str,
    request: Request,
    user=Depends(get_current_user)
):

    # Only allow admin and player pages

    if page.startswith("admin-"):
        required_role = "admin"

    elif page.startswith("player-"):
        required_role = "player"

    else:
        raise HTTPException(
            status_code=404,
            detail="Page not found"
        )


    # Check whether the user is logged in

    if not user:
        return RedirectResponse("/login")


    # Check user role

    if user.role != required_role:

        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )


    # Find the requested HTML file

    file_path = FRONTEND_DIR / f"{page}.html"

    if not file_path.is_file():

        raise HTTPException(
            status_code=404,
            detail="Page not found"
        )


    # Render the requested page

    return auth.templates.TemplateResponse(
        request=request,
        name=f"{page}.html",
        context={
            "user": user,
            "csrf_token": get_csrf_token(request)
        },
        headers={
            "Cache-Control": "no-store"
        }
    )

