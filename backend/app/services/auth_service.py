from fastapi import Request, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

from app.repositories import user_repository

from app.utils.security import (
    hash_password,
    verify_password,
    DUMMY_HASH
)


# ==========================================
# REGISTER NEW PLAYER
# ==========================================

def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str
):

    # Normalize user details

    full_name = full_name.strip()

    email = email.strip().lower()

    # Hash password before storing it

    hashed_password = hash_password(password)

    # Public registration creates players only

    user = user_repository.create_user(
        db=db,
        full_name=full_name,
        email=email,
        password_hash=hashed_password,
        role="player"
    )

    return user


# ==========================================
# AUTHENTICATE USER
# ==========================================

def authenticate_user(
    db: Session,
    email: str,
    password: str
):

    email = email.strip().lower()

    # Retrieve user from PostgreSQL

    user = user_repository.get_user_by_email(
        db,
        email
    )

    # Dummy hash helps reduce account enumeration
    # through password verification timing

    stored_hash = (
        user.password_hash if user else DUMMY_HASH
    )

    # Verify submitted password

    valid_password = verify_password(
        password,
        stored_hash
    )

    if not user or not valid_password:
        return None

    # Check whether account is active

    if not user.is_active:
        return None

    # Validate account role

    if user.role not in ("admin", "player"):
        return None

    return user


# ==========================================
# GET CURRENT AUTHENTICATED USER
# ==========================================

def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
):

    # Retrieve user ID from signed session

    user_id = request.session.get("user_id")

    if user_id is None:
        return None

    # Retrieve current user from PostgreSQL

    user = user_repository.get_user_by_id(
        db,
        user_id
    )

    # Reject missing or disabled accounts

    if not user or not user.is_active:

        request.session.clear()

        return None

    return user


# ==========================================
# REQUIRE AUTHENTICATED USER
# ==========================================

def require_user(
    user=Depends(get_current_user)
):

    if user is None:

        raise HTTPException(
            status_code=401,
            detail="Login required"
        )

    return user


# ==========================================
# ADMIN AUTHORIZATION
# ==========================================

def require_admin(
    user=Depends(require_user)
):

    if user.role != "admin":

        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return user


# ==========================================
# PLAYER AUTHORIZATION
# ==========================================

def require_player(
    user=Depends(require_user)
):

    if user.role != "player":

        raise HTTPException(
            status_code=403,
            detail="Player access required"
        )

    return user