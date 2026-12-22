import logging

from fastapi import Response

from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    AwareDatetime,
    ConfigDict
)

from app.services.tournament_service import (
    get_tournament_actions,
    delete_tournament,
    cancel_tournament
)

from app.services.tournament_service import (
    get_admin_tournaments,
    get_admin_rounds,
    add_tournament_round
)

from fastapi import (
    APIRouter,
    Request,
    Depends,
    HTTPException,
    Header
)

from sqlalchemy.orm import Session

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError
)

from app.database import get_db

from app.schemas.tournament import TournamentCreate

from app.services.auth_service import require_admin

from app.services.tournament_service import (
    create_tournament,
    get_tournaments,
    get_tournament_by_id
)

from app.utils.security import verify_csrf


logger = logging.getLogger(__name__)


router = APIRouter(

    prefix="/api/v1/tournaments",

    tags=["Tournaments"]
)


# ==========================================
# CREATE TOURNAMENT
# ==========================================

@router.post("", status_code=201)
def create_new_tournament(

    request: Request,

    data: TournamentCreate,

    csrf_token: str = Header(
        ...,
        alias="X-CSRF-Token"
    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    verify_csrf(
        request,
        csrf_token
    )

    try:

        return create_tournament(

            db=db,

            data=data,

            admin=admin
        )

    except ValueError as exc:

        db.rollback()

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except IntegrityError as exc:

        db.rollback()

        logger.error(
            "Tournament integrity error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=409,
            detail="Tournament data conflicts "
                   "with database constraints."
        ) from exc

    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(
            "Tournament database error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to create tournament."
        ) from exc


# ==========================================
# GET ALL TOURNAMENTS
# ==========================================

@router.get("")
def list_tournaments(

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    return get_tournaments(db)


# ==========================================
# GET TOURNAMENT DETAILS
# ==========================================

# ======================================================
# GET TOURNAMENT MANAGEMENT ACTIONS
# ======================================================

@router.get("/management/actions")
def tournament_management_actions(

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    return get_tournament_actions(

        db=db,

        admin_id=admin.user_id

    )


# ======================================================
# DELETE TOURNAMENT
# ======================================================

@router.delete("/{tournament_id}")
def delete_tournament_api(

    tournament_id: int,

    request: Request,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    # Verify CSRF protection

    verify_csrf(

        request,

        csrf_token

    )


    try:

        result = delete_tournament(

            db=db,

            tournament_id=tournament_id,

            admin_id=admin.user_id

        )

        db.commit()

        return result


    except HTTPException:

        db.rollback()

        raise


    except IntegrityError as exc:

        db.rollback()

        logger.error(

            "Tournament deletion conflict: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=409,

            detail=(

                "Tournament has dependent records "

                "and cannot be deleted."

            )

        ) from exc


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(

            "Tournament deletion error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to delete tournament."

        ) from exc


# ======================================================
# CANCEL TOURNAMENT
# ======================================================

@router.post("/{tournament_id}/cancel")
def cancel_tournament_api(

    tournament_id: int,

    request: Request,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    # Verify CSRF protection

    verify_csrf(

        request,

        csrf_token

    )


    try:

        result = cancel_tournament(

            db=db,

            tournament_id=tournament_id,

            admin_id=admin.user_id

        )

        db.commit()

        return result


    except HTTPException:

        db.rollback()

        raise


    except IntegrityError as exc:

        db.rollback()

        logger.error(

            "Tournament cancellation conflict: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=409,

            detail="Tournament cancellation conflict."

        ) from exc


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(

            "Tournament cancellation error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to cancel tournament."

        ) from exc

@router.get("/{tournament_id}")
def tournament_details(

    tournament_id: int,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    tournament = get_tournament_by_id(

        db=db,

        tournament_id=tournament_id
    )

    if tournament is None:

        raise HTTPException(
            status_code=404,
            detail="Tournament not found."
        )

    return tournament

# ======================================================
# MATCH INPUT VALIDATION
# ======================================================

class AdminMatchInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    map: Literal[
        "Bermuda",
        "Purgatory",
        "Kalahari",
        "Alpine",
        "Nexterra"
    ]

    starts_at: AwareDatetime


# ======================================================
# ROUND INPUT VALIDATION
# ======================================================

class AdminRoundInput(BaseModel):

    model_config = ConfigDict(

        extra="forbid",

        str_strip_whitespace=True

    )

    name: str = Field(

        min_length=1,

        max_length=100

    )

    teams: int = Field(

        ge=1

    )

    matches: list[AdminMatchInput] = Field(

        min_length=1,

        max_length=100

    )


# ======================================================
# GET ADMIN TOURNAMENT DROPDOWN
# ======================================================

@router.get("/management/options")
def admin_tournament_options(

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    try:

        return get_admin_tournaments(

            db=db,

            admin_id=admin.user_id

        )


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(

            "Tournament options error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to load tournaments."

        ) from exc


# ======================================================
# GET ADMIN ROUNDS AND GROUPS
# ======================================================

@router.get("/{tournament_id}/rounds")
def admin_rounds(

    tournament_id: int,

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    try:

        result = get_admin_rounds(

            db=db,

            tournament_id=tournament_id,

            admin_id=admin.user_id

        )


        if result is None:

            raise HTTPException(

                status_code=404,

                detail="Tournament not found."

            )


        return result


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(

            "Admin rounds database error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to load rounds and groups."

        ) from exc


# ======================================================
# CREATE ADDITIONAL ROUND
# ======================================================

@router.post(
    "/{tournament_id}/rounds",
    status_code=201
)
def create_additional_round(

    tournament_id: int,

    request: Request,

    data: AdminRoundInput,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    verify_csrf(

        request,

        csrf_token

    )


    try:

        result = add_tournament_round(

            db=db,

            tournament_id=tournament_id,

            data=data,

            admin_id=admin.user_id

        )


        if result is None:

            raise HTTPException(

                status_code=404,

                detail="Tournament not found."

            )


        return result


    except HTTPException:

        db.rollback()

        raise


    except ValueError as exc:

        db.rollback()

        raise HTTPException(

            status_code=422,

            detail=str(exc)

        ) from exc


    except IntegrityError as exc:

        db.rollback()

        logger.error(

            "Round integrity error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=409,

            detail="Round or match already exists."

        ) from exc


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(

            "Round creation database error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to create round."

        ) from exc