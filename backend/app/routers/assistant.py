import logging

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Request,
    Response
)

from pydantic import BaseModel, Field

from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.database import get_db

from app.services.auth_service import require_admin

from app.utils.security import (
    verify_csrf,
    limiter
)

from app.agents.assistant_agent import run_assistant


logger = logging.getLogger(__name__)


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(

    prefix="/api/v1/admin/assistant",

    tags=["AI Assistant"]

)


# ======================================================
# QUESTION VALIDATION
# ======================================================

class AssistantQuestion(BaseModel):

    question: str = Field(

        min_length=2,

        max_length=3000

    )

    tournament_id: int = Field(

        default=0,

        ge=0,

        le=9223372036854775807

    )


# ======================================================
# GET ADMIN TOURNAMENTS
# ======================================================

@router.get("/tournaments")
def assistant_tournaments(

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    rows = db.execute(

        text("""

            SELECT

                tournament_id AS id,

                tournament_name AS name

            FROM arenaai.tournaments

            WHERE organizer_id = :admin_id

            AND status NOT IN (
                'draft',
                'cancelled'
            )

            ORDER BY

                created_at DESC,

                tournament_id DESC

        """),

        {

            "admin_id": admin.user_id

        }

    ).mappings().all()

    return [

        dict(row)

        for row in rows

    ]


# ======================================================
# ASK AI ASSISTANT
# ======================================================

@router.post("/ask")
@limiter.limit("20/minute")
def ask_assistant(

    request: Request,

    response: Response,

    data: AssistantQuestion,

    csrf_token: str = Header(
        ...,
        alias="X-CSRF-Token"
    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    verify_csrf(

        request,

        csrf_token

    )

    question = data.question.strip()

    if len(question) < 2:

        raise HTTPException(

            status_code=422,

            detail="Enter a valid question."

        )

    try:

        # Verify tournament ownership

        if data.tournament_id:

            tournament = db.scalar(

                text("""

                    SELECT tournament_id

                    FROM arenaai.tournaments

                    WHERE tournament_id = :event_id

                    AND organizer_id = :admin_id

                    AND status NOT IN (
                        'draft',
                        'cancelled'
                    )

                """),

                {

                    "event_id": data.tournament_id,

                    "admin_id": admin.user_id

                }

            )

            if tournament is None:

                raise HTTPException(

                    status_code=404,

                    detail="Tournament not found."

                )

        result = run_assistant(

            db=db,

            admin_id=admin.user_id,

            question=question,

            tournament_id=data.tournament_id

        )

        return result

    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(

            "Assistant database error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to retrieve tournament information."

        ) from exc