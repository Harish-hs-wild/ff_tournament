from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Request,
    Response
)

from pydantic import BaseModel, PositiveInt

from sqlalchemy import text
from sqlalchemy.orm import Session

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError
)

from app.database import get_db

from app.services.auth_service import (
    get_current_user
)

from app.services.assignment_service import (
    assign_team_to_first_round
)

from app.utils.security import verify_csrf

import logging


logger = logging.getLogger(__name__)


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(
    prefix="/api/v1/player/scrims",
    tags=["Player Scrims"]
)


# ======================================================
# PLAYER AUTHORIZATION
# ======================================================

def require_player(
    user=Depends(get_current_user)
):

    if not user:

        raise HTTPException(
            status_code=401,
            detail="Please login first."
        )

    if user.role != "player":

        raise HTTPException(
            status_code=403,
            detail="Only players can book scrims."
        )

    if not user.is_active:

        raise HTTPException(
            status_code=403,
            detail="Your account is inactive."
        )

    return user.user_id


# ======================================================
# BOOKING INPUT VALIDATION
# ======================================================

class BookingInput(BaseModel):

    team_id: PositiveInt

    slot: PositiveInt


# ======================================================
# OPEN SCRIM CONDITIONS
# ======================================================

OPEN_SCRIM = """

    t.event_type = 'scrim'

    AND t.status = 'open'

    AND t.registration_start <= statement_timestamp()

    AND statement_timestamp() < t.registration_end

    AND statement_timestamp() < t.start_at

"""


# ======================================================
# GET AVAILABLE SCRIMS
# ======================================================

@router.get("")
def get_available_scrims(

    response: Response,

    player_id: int = Depends(require_player),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    # ==================================================
    # GET PLAYER'S SQUADS
    # ==================================================

    teams = db.execute(

        text("""

            SELECT

                team_id AS id,

                team_name AS name

            FROM arenaai.teams

            WHERE captain_id = :player_id

            ORDER BY team_id

        """),

        {
            "player_id": player_id
        }

    ).mappings().all()


    # ==================================================
    # GET SCRIMS AND SLOT AVAILABILITY
    # ==================================================

    rows = db.execute(

        text(f"""

            SELECT

                t.tournament_id AS id,

                t.tournament_name AS name,

                t.start_at,

                t.registration_end,

                t.entry_fee,

                t.description,

                s.slot_number AS number,

                s.is_enabled,

                b.booking_id IS NOT NULL AS booked,

                mine.team_id AS my_team

            FROM arenaai.tournaments t

            JOIN arenaai.slots s

                ON s.tournament_id = t.tournament_id

            LEFT JOIN arenaai.bookings b

                ON b.slot_id = s.slot_id

                AND b.tournament_id = t.tournament_id

                AND b.booking_status = 'confirmed'

            LEFT JOIN arenaai.teams mine

                ON mine.team_id = b.team_id

                AND mine.captain_id = :player_id

            WHERE {OPEN_SCRIM}

            ORDER BY

                t.start_at,

                t.tournament_id,

                s.slot_number

        """),

        {
            "player_id": player_id
        }

    ).mappings()


    # ==================================================
    # GROUP SLOTS UNDER EACH SCRIM
    # ==================================================

    events = {}


    for row in rows:

        tournament_id = row.id


        if tournament_id not in events:

            events[tournament_id] = {

                "id": tournament_id,

                "name": row.name,

                "starts": row.start_at,

                "closes": row.registration_end,

                "fee": row.entry_fee,

                "rules": row.description,

                "slots": []

            }


        # Determine slot status

        if row.booked:

            slot_status = "Booked"

        elif not row.is_enabled:

            slot_status = "Disabled"

        else:

            slot_status = "Available"


        # Add slot information

        events[tournament_id]["slots"].append({

            "number": row.number,

            "mine": row.my_team,

            "available": (
                row.is_enabled and not row.booked
            ),

            "status": slot_status

        })


    return {

        "teams": [
            dict(team) for team in teams
        ],

        "events": list(events.values())

    }


# ======================================================
# BOOK A SCRIM SLOT
# ======================================================

@router.post(
    "/{event_id}/bookings",
    status_code=201
)
def book_scrim_slot(

    event_id: PositiveInt,

    data: BookingInput,

    request: Request,

    csrf_token: str = Header(
        ...,
        alias="X-CSRF-Token"
    ),

    player_id: int = Depends(require_player),

    db: Session = Depends(get_db)

):

    # ==================================================
    # VERIFY CSRF TOKEN
    # ==================================================

    verify_csrf(
        request,
        csrf_token
    )


    parameters = {

        "player_id": player_id,

        "team_id": data.team_id,

        "event_id": event_id,

        "slot_number": data.slot

    }


    try:

        # ==============================================
        # VALIDATE AND LOCK TOURNAMENT
        # ==============================================

        tournament_id = db.scalar(

            text(f"""

                SELECT t.tournament_id

                FROM arenaai.tournaments t

                WHERE t.tournament_id = :event_id

                AND {OPEN_SCRIM}

                FOR UPDATE

            """),

            parameters

        )


        if tournament_id is None:

            raise HTTPException(
                status_code=409,
                detail="Tournament unavailable or registration closed."
            )


        # ==============================================
        # VERIFY SQUAD OWNERSHIP
        # ==============================================

        team = db.scalar(

            text("""

                SELECT team_id

                FROM arenaai.teams

                WHERE team_id = :team_id

                AND captain_id = :player_id

                FOR SHARE

            """),

            parameters

        )


        if team is None:

            raise HTTPException(
                status_code=403,
                detail="You must be the squad captain."
            )


        # ==============================================
        # CHECK EXISTING TEAM BOOKING
        # ==============================================

        existing_booking = db.scalar(

            text("""

                SELECT booking_id

                FROM arenaai.bookings

                WHERE tournament_id = :event_id

                AND team_id = :team_id

                AND booking_status = 'confirmed'

            """),

            parameters

        )


        if existing_booking is not None:

            raise HTTPException(
                status_code=409,
                detail="Your squad has already booked a slot."
            )


        # ==============================================
        # ATOMIC SLOT BOOKING
        # ==============================================

        booking_id = db.scalar(

            text(f"""

                INSERT INTO arenaai.bookings (

                    tournament_id,

                    slot_id,

                    team_id,

                    booked_by

                )

                SELECT

                    t.tournament_id,

                    s.slot_id,

                    :team_id,

                    :player_id

                FROM arenaai.tournaments t

                JOIN arenaai.slots s

                    ON s.tournament_id = t.tournament_id

                WHERE t.tournament_id = :event_id

                AND s.slot_number = :slot_number

                AND s.is_enabled = TRUE

                AND {OPEN_SCRIM}

                FOR SHARE OF s

                ON CONFLICT DO NOTHING

                RETURNING booking_id

            """),

            parameters

        )


        # ==============================================
        # HANDLE UNAVAILABLE SLOT
        # ==============================================

        if booking_id is None:

            raise HTTPException(

                status_code=409,

                detail=(
                    "Slot unavailable, registration closed "
                    "or your squad has already booked a slot."
                )

            )


        # ==============================================
        # AUTOMATIC GROUP AND MATCH ASSIGNMENT
        # ==============================================

        assignment = assign_team_to_first_round(

            db=db,

            booking_id=booking_id

        )


        # ==============================================
        # SAVE BOOKING AND ASSIGNMENTS TOGETHER
        # ==============================================

        db.commit()


        # ==============================================
        # RETURN SUCCESS RESPONSE
        # ==============================================

        return {

            "success": True,

            "message": (
                "Slot booked and matches assigned successfully."
            ),

            "id": booking_id,

            "tournament_id": event_id,

            "team_id": data.team_id,

            "slot": data.slot,

            "assignment": {

                "round_id": assignment["round_id"],

                "group_id": assignment["group_id"],

                "group_name": assignment["group_name"],

                "lobby_slot": assignment["lobby_slot"],

                "total_matches": assignment["total_matches"]

            }

        }


    # ==================================================
    # HANDLE VALIDATION AND ASSIGNMENT ERRORS
    # ==================================================

    except HTTPException:

        db.rollback()

        raise


    # ==================================================
    # HANDLE DATABASE CONSTRAINT ERRORS
    # ==================================================

    except IntegrityError as exc:

        db.rollback()

        logger.error(
            "Booking integrity error: %s",
            type(exc).__name__
        )

        raise HTTPException(

            status_code=409,

            detail=(
                "Slot already booked or "
                "team already assigned."
            )

        ) from exc


    # ==================================================
    # HANDLE DATABASE ERRORS
    # ==================================================

    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(
            "Scrim booking database error: %s",
            type(exc).__name__
        )

        raise HTTPException(

            status_code=500,

            detail="Unable to complete booking. Please try again."

        ) from exc


    # ==================================================
    # HANDLE UNEXPECTED ERRORS
    # ==================================================

    except Exception as exc:

        db.rollback()

        logger.error(
            "Unexpected booking error: %s",
            type(exc).__name__
        )

        raise HTTPException(

            status_code=500,

            detail="An unexpected error occurred."

        ) from exc