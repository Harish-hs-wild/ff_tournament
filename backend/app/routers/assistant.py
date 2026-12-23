import logging
import json

from datetime import datetime

from contextlib import contextmanager

from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Request,
    Response
)

from pydantic import (
    BaseModel,
    Field,
    ValidationError
)

from sqlalchemy import text

from sqlalchemy.orm import Session

from sqlalchemy.exc import SQLAlchemyError

from app.database import get_db

from app.services.auth_service import require_admin

from app.utils.security import (
    verify_csrf,
    limiter
)

from app.agents.assistant_agent import (
    run_assistant
)

from app.agents.tournament_agent import (
    IST,
    generate_tournament_plan,
    find_schedule_conflicts
)

from app.schemas.tournament import (
    TournamentCreate
)

from app.services.tournament_service import (
    create_tournament
)


logger = logging.getLogger(__name__)


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(

    prefix="/api/v1/admin/assistant",

    tags=["AI Assistant"]

)


# ======================================================
# INPUT VALIDATION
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


class Revision(BaseModel):

    revision: UUID


class PlannerInput(Revision):

    instruction: str = Field(

        min_length=1,

        max_length=3000

    )


EMPTY_REVISION = UUID(int=0)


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

    verify_csrf(request, csrf_token)

    question = data.question.strip()

    if len(question) < 2:

        raise HTTPException(

            status_code=422,

            detail="Enter a valid question."

        )


    try:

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


        return run_assistant(

            db=db,

            admin_id=admin.user_id,

            question=question,

            tournament_id=data.tournament_id

        )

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
# DATABASE TRANSACTION MANAGEMENT
# ======================================================

@contextmanager
def planner_transaction(db: Session):

    try:

        yield

        db.commit()

    except SQLAlchemyError as exc:

        db.rollback()

        original = getattr(exc, "orig", None)

        logger.error(

            "Planner database error: %s SQLSTATE=%s",

            type(exc).__name__,

            getattr(original, "sqlstate", None)

        )

        raise HTTPException(

            status_code=500,

            detail=(

                "Planner database error. "
                "Check the database tables and refresh."

            )

        ) from exc

    except Exception:

        db.rollback()

        raise


# ======================================================
# LOAD CONVERSATION MEMORY
# ======================================================

def read_memory(

    db: Session,

    admin_id: int,

    lock: bool = False

):

    query = """

        SELECT

            m.revision,

            m.state,

            m.plan_id,

            p.expires_at,

            COALESCE(

                p.expires_at > clock_timestamp(),

                FALSE

            ) AS live

        FROM arenaai.planner_memory m

        LEFT JOIN arenaai.assistant_plans p

            ON p.id = m.plan_id

            AND p.admin_id = m.admin_id

        WHERE m.admin_id = :uid

    """

    if lock:

        query += " FOR UPDATE OF m"


    row = db.execute(

        text(query),

        {

            "uid": admin_id

        }

    ).mappings().first()


    if row is None:

        return {

            "revision": EMPTY_REVISION,

            "state": {},

            "plan_id": None,

            "expires_at": None,

            "live": False

        }

    return row


# ======================================================
# FORMAT CONVERSATION RESPONSE
# ======================================================

def format_memory(row):

    state = row["state"]

    status = state.get("status", "empty")


    if status == "ready" and not row["live"]:

        status = "expired"


    if status == "expired":

        message = (

            "Approval expired. Send a revision "
            "or regenerate the draft."

        )

    else:

        message = state.get("message", "")


    return {

        "revision": str(row["revision"]),

        "status": status,

        "success": status in ("ready", "created"),

        "message": message,

        "turns": state.get("turns", []),

        "plans": state.get("plans", []),

        "conflicts": state.get("conflicts", []),

        "plan_id": (

            str(row["plan_id"])

            if row["live"] and status == "ready"

            else None

        ),

        "expires_at": row["expires_at"],

        "tournaments": state.get("tournaments", [])

    }


# ======================================================
# VERIFY CONVERSATION VERSION
# Prevent stale approvals from another browser tab
# ======================================================

def check_revision(row, revision: UUID):

    if str(row["revision"]) != str(revision):

        raise HTTPException(

            status_code=409,

            detail=(

                "This conversation was updated elsewhere. "
                "Reload the latest draft."

            )

        )


# ======================================================
# LOCK ADMIN CONVERSATION
# ======================================================

def lock_memory(

    db: Session,

    admin_id: int,

    revision: UUID

):

    db.execute(

        text("""

            SELECT pg_advisory_xact_lock(

                CAST(:uid AS BIGINT)

            )

        """),

        {

            "uid": admin_id

        }

    )


    row = read_memory(

        db,

        admin_id,

        lock=True

    )

    check_revision(row, revision)

    return row


# ======================================================
# SAVE CONVERSATION MEMORY
# ======================================================

def save_memory(

    db: Session,

    admin_id: int,

    state: dict,

    plan_id: UUID | None = None

):

    db.execute(

        text("""

            INSERT INTO arenaai.planner_memory (

                admin_id,

                revision,

                state,

                plan_id

            )

            VALUES (

                :uid,

                :revision,

                CAST(:state AS JSONB),

                :pid

            )

            ON CONFLICT (admin_id)

            DO UPDATE SET

                revision = EXCLUDED.revision,

                state = EXCLUDED.state,

                plan_id = EXCLUDED.plan_id,

                updated_at = clock_timestamp()

        """),

        {

            "uid": admin_id,

            "revision": uuid4(),

            "state": json.dumps(

                state,

                ensure_ascii=False

            ),

            "pid": plan_id

        }

    )


    return format_memory(

        read_memory(db, admin_id)

    )


# ======================================================
# REMOVE PREVIOUS APPROVAL PLAN
# ======================================================

def remove_plan(

    db: Session,

    admin_id: int,

    plan_id: UUID | None

):

    if plan_id is None:

        return


    db.execute(

        text("""

            DELETE FROM arenaai.assistant_plans

            WHERE id = :pid

            AND admin_id = :uid

        """),

        {

            "pid": plan_id,

            "uid": admin_id

        }

    )


# ======================================================
# CREATE COMPACT MEMORY FOR GEMINI
# ======================================================

def compact_plans(plans: list[dict]):

    draft = []

    for plan in plans:

        tournament = plan["tournament"]

        matches = tournament["rounds"][0]["matches"]

        start = datetime.fromisoformat(

            matches[0]["starts_at"]

        ).astimezone(IST)


        draft.append({

            "name": tournament["name"],

            "capacity": tournament["capacity"],

            "date": start.date().isoformat(),

            "start_time": start.strftime("%H:%M"),

            "interval_minutes": plan["interval_minutes"],

            "matches": len(matches),

            "maps": [

                match["map"]

                for match in matches

            ]

        })

    return draft


# ======================================================
# CREATE CONVERSATION MESSAGE
# ======================================================

def create_turn(role: str, message: str):

    return {

        "role": role,

        "text": message,

        "at": datetime.now(IST).isoformat()

    }


# ======================================================
# RESTORE CURRENT CONVERSATION
# ======================================================

@router.get("/plans/current")
def current_plan(

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    return format_memory(

        read_memory(

            db,

            admin.user_id

        )

    )


# ======================================================
# GENERATE OR MODIFY TOURNAMENT PLAN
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

    verify_csrf(request, csrf_token)

    instruction = data.instruction.strip()

    if not instruction:

        raise HTTPException(

            status_code=422,

            detail="Enter a tournament instruction."

        )


    admin_id = admin.user_id


    # Retrieve previous conversation

    previous = read_memory(

        db,

        admin_id

    )

    check_revision(

        previous,

        data.revision

    )

    memory = previous["state"]


    if memory.get("status") == "created":

        raise HTTPException(

            status_code=409,

            detail=(

                "This plan has already been created. "
                "Start a new planner chat."

            )

        )


    # Release the initial read transaction before Gemini

    db.rollback()


    user_turn = create_turn(

        "admin",

        instruction

    )


    # Execute LangGraph with previous memory

    result = generate_tournament_plan(

        db=db,

        admin_id=admin_id,

        instruction=instruction,

        memory=memory

    )


    plans = result["plans"]


    with planner_transaction(db):

        # Check whether another request modified the plan

        old = lock_memory(

            db,

            admin_id,

            data.revision

        )


        # Invalidate the previous approval

        remove_plan(

            db,

            admin_id,

            old["plan_id"]

        )


        plan_id = None


        # Store only valid plans for approval

        if result["success"] and plans:

            plan_id = uuid4()

            db.execute(

                text("""

                    INSERT INTO arenaai.assistant_plans (

                        id,

                        admin_id,

                        payload,

                        expires_at

                    )

                    VALUES (

                        :pid,

                        :uid,

                        CAST(:payload AS JSONB),

                        clock_timestamp()
                        + INTERVAL '15 minutes'

                    )

                """),

                {

                    "pid": plan_id,

                    "uid": admin_id,

                    "payload": json.dumps(

                        plans,

                        ensure_ascii=False

                    )

                }

            )


        # Save AI response

        assistant_turn = create_turn(

            "assistant",

            result["message"]

        )


        previous_turns = memory.get("turns", [])


        # Keep the latest 40 messages

        conversation = (

            previous_turns +

            [

                user_turn,

                assistant_turn

            ]

        )[-40:]


        updated_memory = {

            "status": result["status"],

            "message": result["message"],

            "conflicts": result["conflicts"],

            "plans": plans,

            "draft": (

                compact_plans(plans)

                if plans

                else memory.get("draft", [])

            ),

            "turns": conversation

        }


        view = save_memory(

            db=db,

            admin_id=admin_id,

            state=updated_memory,

            plan_id=plan_id

        )


    return view


# ======================================================
# START NEW CONVERSATION
# ======================================================

@router.post("/plans/reset")
def reset_plan(

    request: Request,

    response: Response,

    data: Revision,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    verify_csrf(request, csrf_token)

    admin_id = admin.user_id


    with planner_transaction(db):

        old = lock_memory(

            db,

            admin_id,

            data.revision

        )

        remove_plan(

            db,

            admin_id,

            old["plan_id"]

        )

        view = save_memory(

            db,

            admin_id,

            {}

        )


    return {

        **view,

        "success": True,

        "message": "New planner conversation started."

    }


# ======================================================
# DISCARD PROPOSED PLAN
# ======================================================

@router.delete("/plans/{plan_id}")
def discard_plan(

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

    verify_csrf(request, csrf_token)

    admin_id = admin.user_id


    with planner_transaction(db):

        row = read_memory(

            db,

            admin_id,

            lock=True

        )

        if row["plan_id"] != plan_id:

            raise HTTPException(

                status_code=409,

                detail="This draft is no longer current."

            )

        remove_plan(

            db,

            admin_id,

            plan_id

        )

        view = save_memory(

            db,

            admin_id,

            {}

        )


    return {

        **view,

        "success": True,

        "message": "Draft and conversation cleared."

    }


# ======================================================
# APPROVE AND CREATE TOURNAMENTS
# ======================================================

@router.post("/plans/{plan_id}/approve")
@limiter.limit("10/minute")
def approve_plan(

    plan_id: UUID,

    request: Request,

    response: Response,

    data: Revision,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    verify_csrf(request, csrf_token)

    admin_id = admin.user_id


    with planner_transaction(db):

        row = lock_memory(

            db,

            admin_id,

            data.revision

        )


        # Reject old approvals

        if (

            row["plan_id"] != plan_id

            or row["state"].get("status") != "ready"

        ):

            raise HTTPException(

                status_code=409,

                detail="Review the latest draft before approval."

            )


        # Consume approval exactly once

        plans = db.scalar(

            text("""

                DELETE FROM arenaai.assistant_plans

                WHERE id = :pid

                AND admin_id = :uid

                AND expires_at > clock_timestamp()

                RETURNING payload

            """),

            {

                "pid": plan_id,

                "uid": admin_id

            }

        )


        # Ensure stored payload matches the preview

        if not plans or plans != row["state"]["plans"]:

            raise HTTPException(

                status_code=409,

                detail=(

                    "Plan expired or changed. "
                    "Generate a fresh preview."

                )

            )


        # Recheck scheduling conflicts

        conflicts = find_schedule_conflicts(

            db=db,

            admin_id=admin_id,

            plans=plans

        )

        if conflicts:

            raise HTTPException(

                status_code=409,

                detail=" ".join(conflicts)

            )


        # Validate and create tournaments

        try:

            validated = [

                TournamentCreate.model_validate(

                    plan["tournament"]

                )

                for plan in plans

            ]

            created = []

            for tournament in validated:

                result = create_tournament(

                    db=db,

                    data=tournament,

                    admin=admin,

                    commit=False

                )

                created.append(result)

        except (ValueError, ValidationError) as exc:

            raise HTTPException(

                status_code=422,

                detail=(

                    "Tournament validation failed. "
                    "Review the proposed schedule."

                )

            ) from exc


        # Record successful execution

        message = (

            f"{len(created)} tournament(s) created successfully. "
            "Registration is open."

        )


        state = {

            "status": "created",

            "message": message,

            "tournaments": [

                {

                    "id": tournament["id"],

                    "name": tournament["name"]

                }

                for tournament in created

            ],

            "turns": (

                row["state"].get("turns", [])

                + [

                    create_turn(

                        "assistant",

                        message

                    )

                ]

            )[-40:]

        }


        view = save_memory(

            db,

            admin_id,

            state

        )


        view["total_tournaments"] = len(created)

        view["total_slots"] = sum(

            item["total_slots"]

            for item in created

        )

        view["total_groups"] = sum(

            item["total_groups"]

            for item in created

        )

        view["total_matches"] = sum(

            item["total_matches"]

            for item in created

        )

        view["tournaments"] = created


    return view