import logging


import json

from uuid import UUID, uuid4

from pydantic import ValidationError

from sqlalchemy.exc import IntegrityError

from app.agents.tournament_agent import (
    generate_tournament_plan,
    find_schedule_conflicts
)

from app.schemas.tournament import (
    TournamentCreate
)

from app.services.tournament_service import (
    create_tournament
)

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

# ======================================================
# AI TOURNAMENT PLANNER INPUT
# ======================================================

class PlannerInput(BaseModel):

    instruction: str = Field(

        min_length=5,

        max_length=3000

    )


# ======================================================
# GENERATE TOURNAMENT PLAN
# ======================================================

# ======================================================
# GENERATE TOURNAMENT PLAN
# ======================================================

@router.post("/plans")
@limiter.limit("10/minute")
def generate_plan(

    request: Request,

    response: Response,

    data: PlannerInput,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    # ==================================================
    # VERIFY CSRF TOKEN
    # ==================================================

    verify_csrf(

        request,

        csrf_token

    )


    # ==================================================
    # VALIDATE INSTRUCTION
    # ==================================================

    instruction = data.instruction.strip()

    if len(instruction) < 5:

        raise HTTPException(

            status_code=422,

            detail="Enter valid tournament instructions."

        )


    admin_id = admin.user_id

    stage = "database connection"


    try:

        # ==============================================
        # CHECK DATABASE CONNECTION
        # ==============================================

        database_info = db.execute(

            text("""

                SELECT

                    current_database() AS database_name,

                    to_regclass(
                        'arenaai.assistant_plans'
                    ) IS NOT NULL AS table_exists

            """)

        ).mappings().one()


        logger.info(

            "Planner database connected. Table exists: %s",

            database_info["table_exists"]

        )


        if not database_info["table_exists"]:

            raise HTTPException(

                status_code=500,

                detail=(

                    "The assistant_plans table is missing "
                    "from the connected database."

                )

            )


        # ==============================================
        # CHECK REQUIRED TABLE COLUMNS
        # ==============================================

        stage = "checking assistant_plans columns"

        columns = db.execute(

            text("""

                SELECT column_name

                FROM information_schema.columns

                WHERE table_schema = 'arenaai'

                AND table_name = 'assistant_plans'

            """)

        ).scalars().all()


        required_columns = {

            "id",

            "admin_id",

            "payload",

            "expires_at"

        }


        missing_columns = required_columns - set(columns)


        if missing_columns:

            logger.error(

                "Missing or inaccessible planner columns: %s",

                sorted(missing_columns)

            )

            raise HTTPException(

                status_code=500,

                detail=(

                    "Missing or inaccessible planner columns: "

                    + ", ".join(sorted(missing_columns))

                )

            )


        # ==============================================
        # GENERATE PLAN USING GEMINI AND LANGGRAPH
        # ==============================================

        stage = "generating plan and checking conflicts"

        result = generate_tournament_plan(

            db=db,

            admin_id=admin_id,

            instruction=instruction

        )


        # ==============================================
        # CHECK AI RESPONSE
        # ==============================================

        if not result.get("success"):

            return result


        plans = result.get("plans")


        if not isinstance(plans, list) or not plans:

            raise HTTPException(

                status_code=422,

                detail="Gemini returned an empty tournament plan."

            )


        # ==============================================
        # GENERATE UNIQUE PLAN ID
        # ==============================================

        plan_id = uuid4()


        # ==============================================
        # CONVERT PLAN INTO JSON
        # ==============================================

        stage = "converting plan to JSON"

        payload = json.dumps(

            plans,

            ensure_ascii=False,

            allow_nan=False

        )


        # ==============================================
        # REMOVE CURRENT ADMIN'S EXPIRED PLANS
        # ==============================================

        stage = "removing expired plans"

        db.execute(

            text("""

                DELETE FROM arenaai.assistant_plans

                WHERE admin_id = :admin_id

                AND expires_at <= clock_timestamp()

            """),

            {

                "admin_id": admin_id

            }

        )


        # ==============================================
        # SAVE PROPOSED TOURNAMENT PLAN
        # ==============================================

        stage = "inserting assistant plan"

        saved_plan = db.execute(

            text("""

                INSERT INTO arenaai.assistant_plans (

                    id,

                    admin_id,

                    payload,

                    expires_at

                )

                VALUES (

                    CAST(:plan_id AS UUID),

                    :admin_id,

                    CAST(:payload AS JSONB),

                    clock_timestamp() + INTERVAL '15 minutes'

                )

                RETURNING

                    id,

                    expires_at

            """),

            {

                "plan_id": str(plan_id),

                "admin_id": admin_id,

                "payload": payload

            }

        ).mappings().one()


        # ==============================================
        # COMMIT DATABASE TRANSACTION
        # ==============================================

        stage = "committing assistant plan"

        db.commit()


        logger.info(

            "Tournament plan saved successfully."

        )


        # ==============================================
        # RETURN PLAN TO FRONTEND
        # ==============================================

        return {

            "success": True,

            "status": "ready",

            "message": (

                "Tournament plan generated successfully. "
                "Review the schedule before approval."

            ),

            "plan_id": str(saved_plan["id"]),

            "expires_at": saved_plan["expires_at"],

            "expires_in_minutes": 15,

            "plans": plans,

            "conflicts": []

        }


    # ==================================================
    # HANDLE HTTP ERRORS
    # ==================================================

    except HTTPException:

        db.rollback()

        raise


    # ==================================================
    # HANDLE DATABASE ERRORS
    # ==================================================

    except SQLAlchemyError as exc:

        db.rollback()


        original = getattr(

            exc,

            "orig",

            None

        )


        sqlstate = getattr(

            original,

            "sqlstate",

            None

        )


        diagnostics = getattr(

            original,

            "diag",

            None

        )


        logger.error(

            "PLANNER ERROR | Stage=%s | "
            "Type=%s | SQLSTATE=%s | "
            "Table=%s | Column=%s | Constraint=%s",

            stage,

            type(exc).__name__,

            sqlstate,

            getattr(
                diagnostics,
                "table_name",
                None
            ),

            getattr(
                diagnostics,
                "column_name",
                None
            ),

            getattr(
                diagnostics,
                "constraint_name",
                None
            )

        )


        # Specific database error messages

        error_messages = {

            "42P01": (
                "A required database table does not exist."
            ),

            "42703": (
                "A required database column does not exist."
            ),

            "23503": (
                "A database foreign key constraint failed."
            ),

            "23502": (
                "A required database value is missing."
            ),

            "23505": (
                "A duplicate database record was detected."
            ),

            "42501": (
                "The database account has insufficient permissions."
            ),

            "42804": (
                "A database column has an incompatible data type."
            ),

            "22P02": (
                "Invalid UUID, JSON or database input."
            ),

            "42601": (
                "A database query contains a syntax error."
            )

        }


        message = error_messages.get(

            sqlstate,

            "A database operation failed."

        )


        raise HTTPException(

            status_code=500,

            detail=f"{message} Stage: {stage}."

        ) from exc


    # ==================================================
    # HANDLE JSON SERIALIZATION ERRORS
    # ==================================================

    except (TypeError, ValueError) as exc:

        db.rollback()

        logger.error(

            "Planner validation error | Stage=%s | Type=%s",

            stage,

            type(exc).__name__

        )

        raise HTTPException(

            status_code=422,

            detail=f"Invalid tournament data during {stage}."

        ) from exc


# ======================================================
# APPROVE AND CREATE TOURNAMENTS
# ======================================================

@router.post("/plans/{plan_id}/approve")
@limiter.limit("10/minute")
def approve_plan(

    plan_id: UUID,

    request: Request,

    response: Response,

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

    try:

        # Serialize simultaneous AI approvals
        # for the same administrator

        db.execute(

            text("""

                SELECT pg_advisory_xact_lock(

                    CAST(:admin_id AS BIGINT)

                )

            """),

            {

                "admin_id": admin.user_id

            }

        )


        # Consume the plan exactly once
        # Rollback restores it if creation fails

        plans = db.scalar(

            text("""

                DELETE FROM arenaai.assistant_plans

                WHERE id = :plan_id

                AND admin_id = :admin_id

                AND expires_at > clock_timestamp()

                RETURNING payload

            """),

            {

                "plan_id": plan_id,

                "admin_id": admin.user_id

            }

        )

        if plans is None:

            raise HTTPException(

                status_code=409,

                detail=(

                    "Plan expired, already approved "
                    "or unavailable. Generate a new plan."

                )

            )


        # Validate stored plan

        if not isinstance(plans, list) or not plans:

            raise HTTPException(

                status_code=422,

                detail="Invalid tournament plan."

            )


        # Recheck conflicts immediately before creation

        conflicts = find_schedule_conflicts(

            db=db,

            admin_id=admin.user_id,

            plans=plans

        )

        if conflicts:

            raise HTTPException(

                status_code=409,

                detail=" ".join(conflicts)

            )


        # Validate all tournaments before insertion

        validated = [

            TournamentCreate.model_validate(

                plan["tournament"]

            )

            for plan in plans

        ]


        created = []


        # Create tournaments using existing service

        for tournament in validated:

            result = create_tournament(

                db=db,

                data=tournament,

                admin=admin,

                commit=False

            )

            created.append(result)


        # Save all tournaments together

        db.commit()


        return {

            "success": True,

            "message": (

                f"{len(created)} tournament(s) "
                "created successfully."

            ),

            "total_tournaments": len(created),

            "total_slots": sum(

                item["total_slots"]

                for item in created

            ),

            "total_groups": sum(

                item["total_groups"]

                for item in created

            ),

            "total_matches": sum(

                item["total_matches"]

                for item in created

            ),

            "tournaments": created

        }

    except HTTPException:

        db.rollback()

        raise

    except (ValueError, ValidationError) as exc:

        db.rollback()

        raise HTTPException(

            status_code=422,

            detail=(

                "Tournament validation failed. "
                "Please generate a new plan."

            )

        ) from exc

    except IntegrityError as exc:

        db.rollback()

        logger.error(

            "AI tournament integrity error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=409,

            detail=(

                "Tournament data conflicts with "
                "database constraints."

            )

        ) from exc

    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(

            "AI tournament database error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=500,

            detail=(

                "Unable to create tournaments. "
                "The transaction was rolled back."

            )

        ) from exc


# ======================================================
# DISCARD PROPOSED PLAN
# ======================================================

@router.delete("/plans/{plan_id}")
def discard_plan(

    plan_id: UUID,

    request: Request,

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

        db.execute(

            text("""

                DELETE FROM arenaai.assistant_plans

                WHERE id = :plan_id

                AND admin_id = :admin_id

            """),

            {

                "plan_id": plan_id,

                "admin_id": admin.user_id

            }

        )

        db.commit()

        return {

            "success": True,

            "message": "Plan discarded."

        }

    except SQLAlchemyError as exc:

        db.rollback()

        raise HTTPException(

            status_code=500,

            detail="Unable to discard the plan."

        ) from exc