import logging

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