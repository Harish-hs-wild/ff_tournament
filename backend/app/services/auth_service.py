from fastapi import (
    Request,
    Depends,
    HTTPException
)

from sqlalchemy import (
    select,
    func
)

from sqlalchemy.orm import Session

from google.oauth2 import id_token

from google.auth.transport import (
    requests as google_requests
)

from google.auth.exceptions import (
    GoogleAuthError,
    TransportError
)

from app.config import GOOGLE_CLIENT_ID

from app.database import get_db

from app.models.user import User

from app.repositories import user_repository

from app.utils.security import (
    hash_password,
    verify_password,
    DUMMY_HASH
)


# ======================================================
# REGISTER NEW PLAYER
# ======================================================

def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str
):

    # Normalize user details

    full_name = full_name.strip()

    email = email.strip().lower()

    # Hash password before storing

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


# ======================================================
# EMAIL AND PASSWORD AUTHENTICATION
# ======================================================

def authenticate_user(
    db: Session,
    email: str,
    password: str
):

    # Normalize email

    email = email.strip().lower()

    # Retrieve user from PostgreSQL

    user = user_repository.get_user_by_email(
        db,
        email
    )

    # Use dummy hash for missing accounts
    # and Google-only accounts

    stored_hash = (
        user.password_hash
        if user and user.password_hash
        else DUMMY_HASH
    )

    # Verify submitted password

    valid_password = verify_password(
        password,
        stored_hash
    )

    # Reject missing accounts

    if user is None:
        return None

    # Google-only accounts have no local password

    if not user.password_hash:
        return None

    # Reject incorrect passwords

    if not valid_password:
        return None

    # Reject inactive accounts

    if not user.is_active:
        return None

    # Validate account role

    if user.role not in ("admin", "player"):
        return None

    return user


# ======================================================
# VERIFY GOOGLE ID TOKEN
# ======================================================

def verify_google_token(
    credential: str
):

    # Validate Google credential

    if not credential or not credential.strip():

        raise HTTPException(
            status_code=400,
            detail="Google credential is required."
        )

    # Validate Google configuration

    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_ID.strip():

        raise HTTPException(
            status_code=503,
            detail="Google login is not configured."
        )

    try:

        # Verify Google token signature, audience,
        # issuer and expiration

        google_user = id_token.verify_oauth2_token(
            credential.strip(),
            google_requests.Request(),
            GOOGLE_CLIENT_ID.strip(),
            clock_skew_in_seconds=10
        )

    except TransportError as exc:

        raise HTTPException(
            status_code=503,
            detail=(
                "Google authentication is temporarily "
                "unavailable. Please try again."
            )
        ) from exc

    except (ValueError, GoogleAuthError) as exc:

        # Safe diagnostic information

        message = str(exc).lower()

        if "too early" in message:

            reason = "Computer clock is behind."

        elif "expired" in message:

            reason = "Google token expired."

        elif "audience" in message:

            reason = "Google Client ID mismatch."

        elif "issuer" in message:

            reason = "Invalid Google token issuer."

        elif "signature" in message:

            reason = "Google signature verification failed."

        else:

            reason = type(exc).__name__

        print("GOOGLE LOGIN ERROR:", reason)

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired Google login."
        ) from exc


    # ==================================================
    # EXTRACT VERIFIED GOOGLE ACCOUNT DETAILS
    # ==================================================

    google_id = google_user.get("sub")

    email = google_user.get("email")

    full_name = google_user.get("name")

    email_verified = google_user.get("email_verified")


    # ==================================================
    # VALIDATE GOOGLE ACCOUNT ID
    # ==================================================

    if (
        not isinstance(google_id, str)
        or not google_id.strip()
        or len(google_id) > 255
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid Google account ID."
        )


    # ==================================================
    # VALIDATE GOOGLE EMAIL
    # ==================================================

    if (
        not isinstance(email, str)
        or not email.strip()
        or len(email) > 255
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid Google email address."
        )


    # ==================================================
    # REQUIRE VERIFIED EMAIL
    # ==================================================

    if email_verified is not True:

        raise HTTPException(
            status_code=403,
            detail="Your Google email is not verified."
        )


    # ==================================================
    # NORMALIZE ACCOUNT DETAILS
    # ==================================================

    email = email.strip().lower()

    if not isinstance(full_name, str):

        full_name = "Player"

    full_name = full_name.strip()[:100] or "Player"


    # ==================================================
    # RETURN VERIFIED GOOGLE DATA
    # ==================================================

    return {
        "google_id": google_id,
        "email": email,
        "full_name": full_name
    }


# ======================================================
# GOOGLE LOGIN AND AUTOMATIC REGISTRATION
# ======================================================

def authenticate_google_user(
    db: Session,
    google_data: dict,
    password: str | None = None
):

    # Only use data returned by verify_google_token()

    google_id = google_data["google_id"]

    email = google_data["email"]

    full_name = google_data["full_name"]


    # ==================================================
    # STEP 1
    # CHECK PREVIOUSLY LINKED GOOGLE ACCOUNT
    # ==================================================

    user = db.scalar(

        select(User)

        .where(
            User.google_id == google_id
        )

    )


    if user is not None:

        # Reject inactive accounts

        if not user.is_active:

            raise HTTPException(
                status_code=403,
                detail="Your account is inactive."
            )

        # Validate account role

        if user.role not in ("admin", "player"):

            raise HTTPException(
                status_code=403,
                detail="Invalid account role."
            )

        # Direct login without ArenaAI password

        return user


    # ==================================================
    # STEP 2
    # CHECK WHETHER EMAIL ALREADY EXISTS
    # ==================================================

    existing_user = db.scalar(

        select(User)

        .where(
            func.lower(User.email) == email
        )

        .with_for_update()

        .execution_options(
            populate_existing=True
        )

    )


    if existing_user is not None:

        # ==============================================
        # CHECK ACCOUNT STATUS
        # ==============================================

        if not existing_user.is_active:

            raise HTTPException(
                status_code=403,
                detail="Your account is inactive."
            )


        # ==============================================
        # VALIDATE ACCOUNT ROLE
        # ==============================================

        if existing_user.role not in ("admin", "player"):

            raise HTTPException(
                status_code=403,
                detail="Invalid account role."
            )


        # ==============================================
        # CHECK EXISTING GOOGLE CONNECTION
        # ==============================================

        if existing_user.google_id:

            # Same Google account

            if existing_user.google_id == google_id:

                return existing_user

            # Different Google account

            raise HTTPException(
                status_code=409,
                detail=(
                    "This account is already linked "
                    "to another Google account."
                )
            )


        # ==============================================
        # STEP 3
        # AUTOMATIC GOOGLE LINKING FOR GMAIL PLAYERS
        # ==============================================

        if (
            existing_user.role == "player"
            and email.endswith("@gmail.com")
        ):

            # Google has verified Gmail ownership

            existing_user.google_id = google_id

            # Preserve existing name, password,
            # team, bookings and account role

            db.flush()

            # Direct login without password confirmation

            return existing_user


        # ==============================================
        # STEP 4
        # FIRST-TIME ADMIN OR THIRD-PARTY EMAIL LINKING
        # ==============================================

        if not existing_user.password_hash:

            raise HTTPException(
                status_code=409,
                detail=(
                    "Unable to link this account. "
                    "Please contact the administrator."
                )
            )


        # Request one-time password confirmation

        if not password:

            raise HTTPException(
                status_code=409,
                detail={
                    "code": "PASSWORD_REQUIRED",
                    "message": (
                        "Enter your existing ArenaAI "
                        "password to link Google."
                    )
                }
            )


        # Verify existing password

        valid_password = verify_password(
            password,
            existing_user.password_hash
        )


        if not valid_password:

            raise HTTPException(
                status_code=401,
                detail="Incorrect ArenaAI password."
            )


        # Link Google after successful verification

        existing_user.google_id = google_id

        db.flush()

        return existing_user


    # ==================================================
    # STEP 5
    # AUTOMATIC REGISTRATION FOR NEW GOOGLE USERS
    # ==================================================

    new_user = User(

        full_name=full_name,

        email=email,

        google_id=google_id,

        password_hash=None,

        role="player",

        is_active=True

    )


    # Add new user to PostgreSQL

    db.add(new_user)


    # Generate the user ID

    db.flush()


    # Return newly registered player

    return new_user


# ======================================================
# GET CURRENT AUTHENTICATED USER
# ======================================================

def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
):

    # Read user ID from signed session

    user_id = request.session.get("user_id")

    if user_id is None:

        return None


    # Retrieve user from PostgreSQL

    user = user_repository.get_user_by_id(
        db,
        user_id
    )


    # Reject deleted or inactive accounts

    if not user or not user.is_active:

        request.session.clear()

        return None


    # Reject invalid account roles

    if user.role not in ("admin", "player"):

        request.session.clear()

        return None


    return user


# ======================================================
# REQUIRE AUTHENTICATED USER
# ======================================================

def require_user(
    user=Depends(get_current_user)
):

    if user is None:

        raise HTTPException(
            status_code=401,
            detail="Login required."
        )

    return user


# ======================================================
# ADMIN AUTHORIZATION
# ======================================================

def require_admin(
    user=Depends(require_user)
):

    if user.role != "admin":

        raise HTTPException(
            status_code=403,
            detail="Admin access required."
        )

    return user


# ======================================================
# PLAYER AUTHORIZATION
# ======================================================

def require_player(
    user=Depends(require_user)
):

    if user.role != "player":

        raise HTTPException(
            status_code=403,
            detail="Player access required."
        )

    return user