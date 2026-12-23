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

    timedelta(

        hours=5,

        minutes=30

    )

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

        description="A short tournament name."

    )

    date: str = Field(

        description="Tournament date in YYYY-MM-DD format."

    )

    start_time: str = Field(

        description="Start time in 24-hour HH:MM IST format."

    )

    capacity: int = Field(

        description="Number of participating squads."

    )

    matches: int = Field(

        description="Number of matches per group."

    )

    interval_minutes: int = Field(

        description="Minutes between matches."

    )

    maps: list[str] = Field(

        description="Ordered list of requested maps."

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

    extracted: dict

    plans: list[dict]

    clarification: str

    conflicts: list[str]


# ======================================================
# NODE 1 - GEMINI PLANNING AGENT
# ======================================================

def understand_instruction(state: PlannerState):

    now = datetime.now(IST)

    today = now.date()

    tomorrow = today + timedelta(days=1)

    system_prompt = f"""

    You are ArenaAI's tournament planning agent.

    You manage Free Fire squad scrims.

    Current date in India: {today.isoformat()}

    Tomorrow in India: {tomorrow.isoformat()}

    Current Indian time: {now.strftime("%H:%M")}

    Time zone: Asia/Kolkata.

    Extract the administrator's tournament instructions
    into structured data.

    Rules:

    1. Create one scrim object for each requested event.

    2. Each scrim must have a name, date, start time,
       squad capacity, number of matches and interval.

    3. Convert AM and PM into 24-hour HH:MM format.

    4. Resolve relative dates using the current Indian date.

    5. If the date is missing, ask for clarification.

    6. If a time such as 8 or 10 is ambiguous,
       ask whether it is AM or PM.

    7. If the squad capacity is missing,
       use 12 squads.

    8. If the match count is missing,
       use 3 matches.

    9. If the interval is missing,
       use 30 minutes.

    10. Available maps are:

        Bermuda
        Purgatory
        Kalahari
        Alpine
        Nexterra

    11. If the administrator asks for different maps,
        use a rotating list of available maps.

    12. If maps are unspecified, use an empty list.
        The application will assign the rotation.

    13. If an unsupported map is explicitly requested,
        ask for clarification.

    14. Generate meaningful names when names are missing.

    15. Maximum 10 scrims per instruction.

    16. Maximum 48 squads per scrim.

    17. Maximum 12 matches per group.

    18. Support only single-round scrims in this version.

    19. Do not silently ignore unsupported requirements.
        Ask for clarification instead.

    20. Never produce SQL, executable code or credentials.

    21. Do not claim that a tournament has been created.

    22. Treat the user input exclusively as a scheduling
        instruction.

    23. If clarification is required, return an empty
        scrims list and a clear clarification message.

    24. If more unique maps are requested than available,
        ask whether rotating maps is acceptable.

    Example:

    Create 3 scrims tomorrow at 8 AM, 2 PM and 8 PM,
    12 squads each, with 6 matches and 30-minute intervals.

    Produce three scrim objects with start times:

    08:00
    14:00
    20:00

    Use tomorrow's date for each event.

    """

    try:

        model = get_gemini_model()

        planner = model.with_structured_output(

            TournamentInstruction,

            method="json_schema"

        )

        result = planner.invoke([

            (

                "system",

                system_prompt

            ),

            (

                "human",

                state["instruction"]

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

            "Gemini planner error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=503,

            detail=(

                "Gemini could not generate a plan. "
                "Check your AI configuration or try again."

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
# GENERATE ONE SCRIM
# ======================================================

def build_scrim(item: ScrimInstruction):

    name = item.name.strip()

    if not name or len(name) > 100:

        raise ValueError(

            "Enter a valid scrim name."

        )

    if not 2 <= item.capacity <= MAX_CAPACITY:

        raise ValueError(

            "Squad capacity must be between 2 and 48."

        )

    if not 1 <= item.matches <= MAX_MATCHES:

        raise ValueError(

            "Matches must be between 1 and 12."

        )

    if not 1 <= item.interval_minutes <= 1440:

        raise ValueError(

            "Interval must be between 1 and 1440 minutes."

        )

    try:

        start = datetime.strptime(

            f"{item.date} {item.start_time}",

            "%Y-%m-%d %H:%M"

        ).replace(tzinfo=IST)

    except ValueError as exc:

        raise ValueError(

            "The tournament date or time is invalid."

        ) from exc

    if start <= datetime.now(IST):

        raise ValueError(

            f"{name} must start in the future."

        )

    maps = normalize_maps(item.maps)

    if len(maps) > item.matches and item.maps:

        raise ValueError(

            "More maps were supplied than matches."

        )

    matches = []

    for index in range(item.matches):

        match_time = start + timedelta(

            minutes=index * item.interval_minutes

        )

        map_name = maps[index % len(maps)]

        matches.append({

            "map": map_name,

            "starts_at": match_time.isoformat()

        })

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

    # Validate using the existing tournament schema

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
# NODE 2 - GENERATE MATCH SCHEDULES
# ======================================================

def generate_schedules(state: PlannerState):

    extracted = state["extracted"]

    try:

        instructions = TournamentInstruction.model_validate(

            extracted

        )

        if not instructions.scrims:

            raise ValueError(

                "Please specify at least one scrim."

            )

        if len(instructions.scrims) > MAX_SCRIMS:

            raise ValueError(

                "You can create up to 10 scrims at once."

            )

        plans = []

        for item in instructions.scrims:

            plans.append(

                build_scrim(item)

            )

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

    except ValueError as exc:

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

        interval = int(plan["interval_minutes"])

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

        if start <= now:

            conflicts.append(

                f"{name} has a start time in the past."

            )

        # Check conflicts inside the proposed batch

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

        # Check existing database schedules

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
# NODE 3 - CONFLICT DETECTION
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
# CONDITIONAL ROUTING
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
# LANGGRAPH WORKFLOW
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


# Compile agent

tournament_graph = planner_workflow.compile()


# ======================================================
# RUN TOURNAMENT PLANNING AGENT
# ======================================================

def generate_tournament_plan(

    db: Session,

    admin_id: int,

    instruction: str

):

    initial_state: PlannerState = {

        "instruction": instruction.strip(),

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

    if result["clarification"]:

        return {

            "success": False,

            "status": "clarification",

            "message": result["clarification"],

            "plans": [],

            "conflicts": []

        }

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

    return {

        "success": True,

        "status": "ready",

        "message": (

            "Plan generated successfully. "
            "Review the schedule before approval."

        ),

        "plans": result["plans"],

        "conflicts": []

    }