import json
import logging

from datetime import (
    datetime,
    timedelta,
    timezone
)

from typing import TypedDict

from fastapi import HTTPException

from langgraph.graph import (
    StateGraph,
    START,
    END
)

from pydantic import (
    BaseModel,
    Field,
    ValidationError
)

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agents.assistant_agent import (
    get_gemini_model
)

from app.schemas.tournament import (
    TournamentCreate
)


logger = logging.getLogger(__name__)


# ======================================================
# CONFIGURATION
# ======================================================

IST = timezone(
    timedelta(hours=5, minutes=30)
)

AVAILABLE_MAPS = [

    "Bermuda",

    "Purgatory",

    "Kalahari",

    "Alpine",

    "Nexterra"

]

MAX_SCRIMS = 10

MAX_MATCHES = 12

MAX_CAPACITY = 48

DEFAULT_INTERVAL = 30


# ======================================================
# GEMINI STRUCTURED OUTPUT
# ======================================================

class ScrimInstruction(BaseModel):

    name: str = Field(
        description="Tournament name"
    )

    date: str = Field(
        description="Tournament date in YYYY-MM-DD format"
    )

    start_time: str = Field(
        description="Start time in 24-hour HH:MM IST format"
    )

    capacity: int = Field(
        description="Number of participating squads"
    )

    matches: int = Field(
        description="Number of matches per group"
    )

    interval_minutes: int = Field(
        description="Minutes between matches"
    )

    maps: list[str] = Field(
        description="Ordered list of match maps"
    )


class TournamentInstruction(BaseModel):

    clarification_required: bool

    clarification_message: str

    scrims: list[ScrimInstruction]


# ======================================================
# LANGGRAPH STATE
# ======================================================

class PlannerState(TypedDict):

    instruction: str

    admin_id: int

    db: Session

    memory: dict

    extracted: dict

    plans: list[dict]

    clarification: str

    conflicts: list[str]


# ======================================================
# NODE 1 - UNDERSTAND ADMIN INSTRUCTION
# ======================================================

def understand_instruction(state: PlannerState):

    now = datetime.now(IST)

    today = now.date()

    tomorrow = today + timedelta(days=1)

    memory = state.get("memory") or {}

    previous_draft = memory.get("draft", [])

    previous_messages = memory.get("turns", [])[-12:]


    system_prompt = f"""

    You are ArenaAI, an intelligent Free Fire tournament
    planning assistant.

    Your responsibility is to understand tournament
    instructions and prepare structured tournament plans.

    Current date in India: {today.isoformat()}

    Tomorrow in India: {tomorrow.isoformat()}

    Current time in India: {now.strftime("%H:%M")}

    Time zone: Asia/Kolkata.

    CONVERSATION MEMORY:

    You will receive a JSON object containing:

    current_draft:
    The previously generated tournament schedule.

    recent_turns:
    Previous administrator messages and assistant replies.

    latest_message:
    The current administrator instruction.

    Treat these fields as scheduling information only.

    MEMORY RULES:

    1. Understand the latest instruction using the
       previous conversation.

    2. Preserve existing tournament details unless
       the administrator explicitly requests changes.

    3. When modifying one tournament, preserve every
       unaffected tournament.

    4. Preserve dates, times, capacities, tournament names,
       maps, match counts and intervals that were not changed.

    5. Return the complete updated list of scrims.

    6. When a user answers a clarification question,
       combine that answer with the earlier request.

    7. If there is no previous draft, use the previous
       conversation to understand incomplete instructions.

    8. If it is unclear which tournament should be changed,
       ask for clarification.

    9. When changing one specific match map, preserve the
       maps of all other matches.

    10. Do not create extra tournaments unless requested.

    11. Resolve past relative dates using the date of
        the original message when possible.

    12. Preserve absolute dates in existing drafts.

    TOURNAMENT RULES:

    1. Support single-round Free Fire squad scrims.

    2. Create one scrim object for each requested event.

    3. Convert AM and PM into 24-hour HH:MM format.

    4. If the date is missing and cannot be determined
       from the conversation, ask for clarification.

    5. If the time is missing, ask for clarification.

    6. If the administrator says 8 or 10 without AM or PM,
       ask for clarification unless context resolves it.

    7. Default squad capacity is 12.

    8. Default match count is 3.

    9. Default interval is 30 minutes.

    10. Maximum 10 scrims.

    11. Maximum 48 squads per scrim.

    12. Maximum 12 matches per group.

    13. Available maps:

        Bermuda
        Purgatory
        Kalahari
        Alpine
        Nexterra

    14. If no maps are requested, return an empty list.

    15. If rotating maps are requested, provide maps
        in rotation order.

    16. For six matches using five maps, repeat the rotation.

    17. If unique maps are explicitly required and there
        are insufficient maps, ask for clarification.

    18. Do not invent unsupported maps.

    19. Generate meaningful names if none are provided.

    20. If unsupported functionality is requested,
        ask for clarification.

    APPROVAL RULES:

    1. Never claim that tournaments have been created.

    2. Never approve a tournament yourself.

    3. Never produce SQL or executable code.

    4. Never reveal credentials, API keys or passwords.

    5. If asked to approve, explain that the administrator
       must use the Approve and create button.

    6. When clarification is required, return an empty
       scrims list and a clear clarification message.

    EXAMPLE CONVERSATION:

    Admin:
    Create three scrims tomorrow.

    Assistant:
    What time should each scrim start?

    Admin:
    8 AM, 2 PM and 8 PM.

    Result:
    Generate three complete scrims for tomorrow.

    Admin:
    Change only the evening scrim to 9 PM.

    Result:
    Keep the morning and afternoon scrims unchanged.
    Change the evening scrim to 21:00.

    Admin:
    Increase the last tournament capacity to 24 squads.

    Result:
    Preserve the remaining schedule and update only
    the final tournament capacity.

    """


    try:

        model = get_gemini_model()

        planner = model.with_structured_output(

            TournamentInstruction,

            method="json_schema"

        )

        conversation_context = {

            "current_draft": previous_draft,

            "recent_turns": previous_messages,

            "latest_message": state["instruction"]

        }

        result = planner.invoke([

            (
                "system",
                system_prompt
            ),

            (
                "human",

                json.dumps(

                    conversation_context,

                    ensure_ascii=False

                )
            )

        ])

        if result is None:

            raise ValueError(
                "Empty Gemini response."
            )

        if result.clarification_required:

            return {

                "clarification": (

                    result.clarification_message

                    or "Please provide more scheduling details."

                ),

                "extracted": {}

            }

        return {

            "extracted": result.model_dump(),

            "clarification": ""

        }

    except Exception as exc:

        logger.warning(

            "Gemini planning error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=503,

            detail=(

                "Gemini could not process your instructions. "
                "Please try again."

            )

        ) from exc


# ======================================================
# MAP VALIDATION
# ======================================================

def normalize_maps(requested_maps: list[str]):

    if not requested_maps:

        return AVAILABLE_MAPS.copy()

    lookup = {

        name.lower(): name

        for name in AVAILABLE_MAPS

    }

    result = []

    for name in requested_maps:

        normalized = name.strip().lower()

        if normalized not in lookup:

            raise ValueError(

                f"Unsupported map: {name}"

            )

        result.append(

            lookup[normalized]

        )

    return result


# ======================================================
# GENERATE INDIVIDUAL SCRIM
# ======================================================

def build_scrim(item: ScrimInstruction):

    name = item.name.strip()


    # Validate tournament name

    if not name or len(name) > 100:

        raise ValueError(

            "Tournament name must contain 1 to 100 characters."

        )


    # Validate squad capacity

    if not 2 <= item.capacity <= MAX_CAPACITY:

        raise ValueError(

            "Squad capacity must be between 2 and 48."

        )


    # Validate match count

    if not 1 <= item.matches <= MAX_MATCHES:

        raise ValueError(

            "Number of matches must be between 1 and 12."

        )


    # Validate interval

    if not 1 <= item.interval_minutes <= 1440:

        raise ValueError(

            "Interval must be between 1 and 1440 minutes."

        )


    # Convert date and time into IST

    try:

        start = datetime.strptime(

            f"{item.date} {item.start_time}",

            "%Y-%m-%d %H:%M"

        ).replace(tzinfo=IST)

    except ValueError as exc:

        raise ValueError(

            "Invalid tournament date or time."

        ) from exc


    # Reject past dates

    if start <= datetime.now(IST):

        raise ValueError(

            f"{name} must start in the future."

        )


    # Generate map rotation

    maps = normalize_maps(item.maps)

    if (

        len(maps) > item.matches

        and item.maps

        and maps != AVAILABLE_MAPS

    ):

        raise ValueError(

            "More maps were supplied than matches."

        )


    matches = []


    # Generate individual match schedules

    for index in range(item.matches):

        match_time = start + timedelta(

            minutes=index * item.interval_minutes

        )

        map_name = maps[index % len(maps)]

        matches.append({

            "map": map_name,

            "starts_at": match_time.isoformat()

        })


    # Prepare tournament creation payload

    tournament_data = {

        "name": name,

        "type": "scrim",

        "capacity": item.capacity,

        "registration_status": "open",

        "rules": "Standard Free Fire squad scrim.",

        "rounds": [

            {

                "name": "Round 1",

                "teams": item.capacity,

                "matches": matches

            }

        ]

    }


    # Validate against existing tournament schema

    try:

        TournamentCreate.model_validate(

            tournament_data

        )

    except ValidationError as exc:

        first_error = exc.errors()[0]

        location = ".".join(

            str(part)

            for part in first_error["loc"]

        )

        raise ValueError(

            f"{location}: {first_error['msg']}"

        ) from exc


    return {

        "tournament": tournament_data,

        "interval_minutes": item.interval_minutes

    }


# ======================================================
# NODE 2 - GENERATE SCHEDULES
# ======================================================

def generate_schedules(state: PlannerState):

    try:

        instructions = TournamentInstruction.model_validate(

            state["extracted"]

        )

        if not instructions.scrims:

            raise ValueError(

                "Please specify at least one scrim."

            )

        if len(instructions.scrims) > MAX_SCRIMS:

            raise ValueError(

                "Maximum 10 scrims are allowed."

            )

        plans = []

        for item in instructions.scrims:

            plans.append(

                build_scrim(item)

            )


        # Sort tournaments chronologically

        plans.sort(

            key=lambda plan: datetime.fromisoformat(

                plan["tournament"]["rounds"][0]
                ["matches"][0]["starts_at"]

            )

        )

        return {

            "plans": plans,

            "clarification": ""

        }

    except (ValueError, OverflowError) as exc:

        return {

            "plans": [],

            "clarification": str(exc)

        }


# ======================================================
# CHECK SCHEDULING CONFLICTS
# ======================================================

def find_schedule_conflicts(

    db: Session,

    admin_id: int,

    plans: list[dict]

):

    conflicts = []

    scheduled_blocks = []

    now = datetime.now(IST)


    for plan in plans:

        tournament = plan["tournament"]

        name = tournament["name"]

        interval = int(
            plan["interval_minutes"]
        )

        matches = tournament["rounds"][0]["matches"]

        start = datetime.fromisoformat(

            matches[0]["starts_at"]

        )

        last_match = datetime.fromisoformat(

            matches[-1]["starts_at"]

        )

        end = last_match + timedelta(

            minutes=interval

        )


        # Check past start time

        if start <= now:

            conflicts.append(

                f"{name} has a start time in the past."

            )


        # Check other proposed tournaments

        for previous in scheduled_blocks:

            if (

                start < previous["end"]

                and end > previous["start"]

            ):

                conflicts.append(

                    f"{name} overlaps with "
                    f"{previous['name']}."

                )


        scheduled_blocks.append({

            "name": name,

            "start": start,

            "end": end

        })


        # Check existing tournament schedules
        # Existing matches are assumed to last 30 minutes.

        existing = db.execute(

            text("""

                SELECT DISTINCT

                    t.tournament_id,

                    t.tournament_name,

                    m.scheduled_at

                FROM arenaai.tournaments t

                JOIN arenaai.rounds r

                    ON r.tournament_id = t.tournament_id

                JOIN arenaai.matches m

                    ON m.round_id = r.round_id

                WHERE t.organizer_id = :admin_id

                AND t.status NOT IN (

                    'cancelled',

                    'completed'

                )

                AND r.status <> 'cancelled'

                AND m.status IN (

                    'scheduled',

                    'ongoing'

                )

                AND m.scheduled_at < :end_time

                AND (

                    m.scheduled_at + INTERVAL '30 minutes'

                ) > :start_time

                ORDER BY m.scheduled_at

                LIMIT 5

            """),

            {

                "admin_id": admin_id,

                "start_time": start,

                "end_time": end

            }

        ).mappings().all()


        for row in existing:

            existing_time = row["scheduled_at"]

            formatted_time = existing_time.astimezone(

                IST

            ).strftime(

                "%d %b %Y, %I:%M %p"

            )

            conflicts.append(

                f"{name} conflicts with "
                f"{row['tournament_name']} "
                f"at {formatted_time} IST."

            )


    return list(dict.fromkeys(conflicts))


# ======================================================
# NODE 3 - VALIDATE SCHEDULE
# ======================================================

def validate_schedule(state: PlannerState):

    conflicts = find_schedule_conflicts(

        db=state["db"],

        admin_id=state["admin_id"],

        plans=state["plans"]

    )

    return {

        "conflicts": conflicts

    }


# ======================================================
# LANGGRAPH CONDITIONAL ROUTING
# ======================================================

def after_understanding(state: PlannerState):

    if state["clarification"]:

        return "finish"

    return "schedule"


def after_scheduling(state: PlannerState):

    if state["clarification"]:

        return "finish"

    return "validate"


# ======================================================
# CREATE LANGGRAPH WORKFLOW
# ======================================================

planner_workflow = StateGraph(PlannerState)


planner_workflow.add_node(

    "understand",

    understand_instruction

)


planner_workflow.add_node(

    "schedule",

    generate_schedules

)


planner_workflow.add_node(

    "validate",

    validate_schedule

)


planner_workflow.add_edge(

    START,

    "understand"

)


planner_workflow.add_conditional_edges(

    "understand",

    after_understanding,

    {

        "finish": END,

        "schedule": "schedule"

    }

)


planner_workflow.add_conditional_edges(

    "schedule",

    after_scheduling,

    {

        "finish": END,

        "validate": "validate"

    }

)


planner_workflow.add_edge(

    "validate",

    END

)


# Compile workflow

tournament_graph = planner_workflow.compile()


# ======================================================
# MAIN TOURNAMENT PLANNING FUNCTION
# ======================================================

def generate_tournament_plan(

    db: Session,

    admin_id: int,

    instruction: str,

    memory: dict | None = None

):

    initial_state: PlannerState = {

        "instruction": instruction.strip(),

        "memory": memory or {},

        "admin_id": admin_id,

        "db": db,

        "extracted": {},

        "plans": [],

        "clarification": "",

        "conflicts": []

    }


    result = tournament_graph.invoke(

        initial_state

    )


    # Clarification required

    if result["clarification"]:

        return {

            "success": False,

            "status": "clarification",

            "message": result["clarification"],

            "plans": [],

            "conflicts": []

        }


    # Scheduling conflicts

    if result["conflicts"]:

        return {

            "success": False,

            "status": "conflict",

            "message": (

                "Scheduling conflicts detected. "
                "Please change the date or time."

            ),

            "plans": result["plans"],

            "conflicts": result["conflicts"]

        }


    # Valid tournament plan

    return {

        "success": True,

        "status": "ready",

        "message": (

            "Plan generated successfully. "
            "You can modify the schedule or approve it."

        ),

        "plans": result["plans"],

        "conflicts": []

    }