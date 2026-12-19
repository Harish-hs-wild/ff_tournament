from fastapi import (
    APIRouter,
    Request,
    Response,
    Depends,
    HTTPException,
    Header
)

from fastapi.templating import Jinja2Templates

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

from app.config import FRONTEND_DIR

from app.services.auth_service import require_admin

from app.utils.security import (
    get_csrf_token,
    verify_csrf
)


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(

    tags=["Admin Dashboard"]

)


templates = Jinja2Templates(

    directory=str(FRONTEND_DIR)

)


# ======================================================
# FETCH DASHBOARD DATA
# ======================================================

def get_dashboard_data(db: Session):

    # ==================================================
    # TOURNAMENT AND SLOT STATISTICS
    # ==================================================

    tournaments = db.execute(

        text("""

            SELECT

                t.tournament_id,

                t.tournament_name,

                t.status,

                t.max_teams AS capacity,

                TO_CHAR(

                    t.start_at AT TIME ZONE 'Asia/Kolkata',

                    'DD Mon YYYY, HH12:MI AM'

                ) AS schedule_ist,


                (
                    t.start_at >= NOW()

                    AND t.status IN ('open', 'closed')

                ) AS upcoming,


                COUNT(b.booking_id) AS booked,


                COUNT(s.slot_id) FILTER (

                    WHERE s.is_enabled = TRUE

                    AND b.booking_id IS NULL

                    AND t.status = 'open'

                    AND NOW() >= t.registration_start

                    AND NOW() < t.registration_end

                    AND NOW() < t.start_at

                ) AS available


            FROM arenaai.tournaments t


            LEFT JOIN arenaai.slots s

                ON s.tournament_id = t.tournament_id


            LEFT JOIN arenaai.bookings b

                ON b.slot_id = s.slot_id

                AND b.tournament_id = t.tournament_id

                AND b.booking_status = 'confirmed'


            GROUP BY t.tournament_id


            ORDER BY

                t.start_at,

                t.tournament_id

        """)

    ).mappings().all()


    # ==================================================
    # TOTAL TOURNAMENTS
    # ==================================================

    total_tournaments = len(tournaments)


    # ==================================================
    # TOTAL CONFIRMED BOOKINGS
    # ==================================================

    confirmed_bookings = sum(

        tournament["booked"]

        for tournament in tournaments

    )


    # ==================================================
    # TOTAL SLOT CAPACITY
    # ==================================================

    total_capacity = sum(

        tournament["capacity"]

        for tournament in tournaments

    )


    # ==================================================
    # SLOT OCCUPANCY PERCENTAGE
    # ==================================================

    if total_capacity > 0:

        occupancy_percent = round(

            (confirmed_bookings / total_capacity) * 100,

            2

        )

    else:

        occupancy_percent = 0


    # ==================================================
    # COMPLETED MATCHES
    # ==================================================

    completed_matches = db.scalar(

        text("""

            SELECT COUNT(*)

            FROM arenaai.matches

            WHERE status = 'completed'

        """)

    ) or 0


    # ==================================================
    # DASHBOARD STATISTICS
    # ==================================================

    dashboard_stats = {

        "total_tournaments": total_tournaments,

        "confirmed_bookings": confirmed_bookings,

        "occupancy_percent": occupancy_percent,

        "completed_matches": completed_matches

    }


    # ==================================================
    # UPCOMING TOURNAMENTS
    # ==================================================

    upcoming_tournaments = [

        {

            "tournament_id":

                tournament["tournament_id"],

            "tournament_name":

                tournament["tournament_name"],

            "schedule_ist":

                tournament["schedule_ist"],

            "confirmed_bookings":

                tournament["booked"],

            "max_teams":

                tournament["capacity"],

            "status":

                tournament["status"].capitalize()

        }

        for tournament in tournaments

        if tournament["upcoming"]

    ]


    # ==================================================
    # SLOT OVERVIEW
    # ==================================================

    slot_overview = [

        {

            "tournament_id":

                tournament["tournament_id"],

            "tournament_name":

                tournament["tournament_name"],

            "capacity":

                tournament["capacity"],

            "booked":

                tournament["booked"],

            "available":

                tournament["available"]

        }

        for tournament in tournaments

    ]


    # ==================================================
    # RETURN DASHBOARD DATA
    # ==================================================

    return {

        "dashboard_stats": dashboard_stats,

        "upcoming_tournaments": upcoming_tournaments,

        "slot_overview": slot_overview

    }


# ======================================================
# ADMIN DASHBOARD HTML PAGE
# ======================================================

@router.get("/admin-dashboard.html")
def admin_dashboard(

    request: Request,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    data = get_dashboard_data(db)


    return templates.TemplateResponse(

        request=request,

        name="admin-dashboard.html",

        context={

            "user": admin,

            "csrf_token": get_csrf_token(request),

            "dashboard_stats":

                data["dashboard_stats"],

            "upcoming_tournaments":

                data["upcoming_tournaments"],

            "slot_overview":

                data["slot_overview"]

        },

        headers={

            "Cache-Control": "no-store"

        }

    )


# ======================================================
# ADMIN DASHBOARD JSON API
# ======================================================

@router.get("/api/v1/admin/dashboard")
def admin_dashboard_api(

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    return get_dashboard_data(db)


# ======================================================
# FETCH TOURNAMENT SLOT DETAILS
# ======================================================

def fetch_tournament_slots(

    db: Session,

    tournament_id: int,

    admin_id: int

):

    # Verify tournament ownership

    tournament = db.execute(

        text("""

            SELECT

                tournament_id,

                tournament_name,

                max_teams,

                status,

                event_type,

                start_at

            FROM arenaai.tournaments

            WHERE tournament_id = :tournament_id

            AND organizer_id = :admin_id

        """),

        {

            "tournament_id": tournament_id,

            "admin_id": admin_id

        }

    ).mappings().first()


    if tournament is None:

        raise HTTPException(

            status_code=404,

            detail="Tournament not found or access denied."

        )


    # ==================================================
    # FETCH ALL SLOTS
    # ==================================================

    result = db.execute(

        text("""

            SELECT

                s.slot_id,

                s.slot_number AS number,

                s.is_enabled,

                b.booking_id AS id,

                b.team_id,

                b.booked_at,

                tm.team_name,

                u.full_name AS captain_name,

                u.email AS captain_email,


                CASE

                    WHEN b.booking_id IS NOT NULL

                        THEN 'booked'

                    WHEN s.is_enabled = FALSE

                        THEN 'blocked'

                    ELSE 'available'

                END AS status,


                (

                    b.booking_id IS NOT NULL

                    AND t.status = 'open'

                    AND t.entry_fee = 0

                    AND NOW() < t.registration_end

                    AND NOW() < t.start_at

                    AND NOT EXISTS (

                        SELECT 1

                        FROM arenaai.round_teams rt

                        WHERE rt.booking_id = b.booking_id

                    )

                ) AS can_cancel


            FROM arenaai.slots s


            JOIN arenaai.tournaments t

                ON t.tournament_id = s.tournament_id


            LEFT JOIN arenaai.bookings b

                ON b.slot_id = s.slot_id

                AND b.tournament_id = s.tournament_id

                AND b.booking_status = 'confirmed'


            LEFT JOIN arenaai.teams tm

                ON tm.team_id = b.team_id


            LEFT JOIN arenaai.users u

                ON u.user_id = tm.captain_id


            WHERE s.tournament_id = :tournament_id

            AND t.organizer_id = :admin_id


            ORDER BY s.slot_number ASC

        """),

        {

            "tournament_id": tournament_id,

            "admin_id": admin_id

        }

    ).mappings().all()


    return [

        dict(slot)

        for slot in result

    ]


# ======================================================
# GET TOURNAMENT SLOTS
# ORIGINAL APP.JS ENDPOINT
# ======================================================

@router.get("/api/v1/tournaments/{tournament_id}/slots")
def get_tournament_slots(

    tournament_id: int,

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    return fetch_tournament_slots(

        db=db,

        tournament_id=tournament_id,

        admin_id=admin.user_id

    )


# ======================================================
# GET CONFIRMED REGISTRATIONS
# ORIGINAL APP.JS ENDPOINT
# ======================================================

@router.get("/api/v1/tournaments/{tournament_id}/bookings")
def get_tournament_bookings(

    tournament_id: int,

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    slots = fetch_tournament_slots(

        db=db,

        tournament_id=tournament_id,

        admin_id=admin.user_id

    )


    bookings = []


    for slot in slots:

        if slot["id"] is not None:

            bookings.append({

                "id": slot["id"],

                "slot": slot["number"],

                "team_id": slot["team_id"],

                "team_name": slot["team_name"],

                "captain_name": slot["captain_name"],

                "captain_email": slot["captain_email"],

                "booked_at": slot["booked_at"],

                "status": "confirmed",

                "can_cancel": slot["can_cancel"]

            })


    return bookings


# ======================================================
# ADMIN SLOT MANAGEMENT
# COMBINED API ENDPOINT
# ======================================================

@router.get("/api/v1/admin/slots")
def get_admin_slots(

    response: Response,

    event_id: int | None = None,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    # ==================================================
    # FETCH ADMIN TOURNAMENTS
    # ==================================================

    tournaments = db.execute(

        text("""

            SELECT

                tournament_id AS id,

                tournament_name AS name,

                event_type,

                status,

                max_teams,

                start_at

            FROM arenaai.tournaments

            WHERE organizer_id = :admin_id

            ORDER BY

                start_at DESC,

                tournament_id DESC

        """),

        {

            "admin_id": admin.user_id

        }

    ).mappings().all()


    events = [

        dict(tournament)

        for tournament in tournaments

    ]


    # ==================================================
    # NO TOURNAMENTS AVAILABLE
    # ==================================================

    if not events:

        return {

            "events": [],

            "selected": None,

            "slots": [],

            "statistics": {

                "total": 0,

                "booked": 0,

                "vacant": 0,

                "disabled": 0,

                "occupancy": 0

            }

        }


    # ==================================================
    # SELECT DEFAULT TOURNAMENT
    # ==================================================

    if event_id is None:

        event_id = events[0]["id"]


    # ==================================================
    # FETCH ALL SLOT DETAILS
    # ==================================================

    slots = fetch_tournament_slots(

        db=db,

        tournament_id=event_id,

        admin_id=admin.user_id

    )


    # ==================================================
    # TOTAL SLOTS
    # ==================================================

    total_slots = len(slots)


    # ==================================================
    # BOOKED SLOTS
    # ==================================================

    booked_slots = sum(

        1

        for slot in slots

        if slot["status"] == "booked"

    )


    # ==================================================
    # VACANT SLOTS
    # ==================================================

    vacant_slots = sum(

        1

        for slot in slots

        if slot["status"] == "available"

    )


    # ==================================================
    # DISABLED SLOTS
    # ==================================================

    disabled_slots = sum(

        1

        for slot in slots

        if slot["status"] == "blocked"

    )


    # ==================================================
    # OCCUPANCY PERCENTAGE
    # ==================================================

    if total_slots > 0:

        occupancy = round(

            (booked_slots / total_slots) * 100,

            2

        )

    else:

        occupancy = 0


    # ==================================================
    # RETURN RESPONSE
    # ==================================================

    return {

        "events": events,

        "selected": event_id,

        "slots": slots,

        "statistics": {

            "total": total_slots,

            "booked": booked_slots,

            "vacant": vacant_slots,

            "disabled": disabled_slots,

            "occupancy": occupancy

        }

    }


# ======================================================
# CANCEL BOOKING
# SUPPORT BOTH FRONTEND ENDPOINTS
# ======================================================

@router.delete("/api/v1/bookings/{booking_id}")
@router.delete("/api/v1/admin/bookings/{booking_id}")
def cancel_admin_booking(

    booking_id: int,

    request: Request,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    # Verify CSRF token

    verify_csrf(

        request,

        csrf_token

    )


    parameters = {

        "admin_id": admin.user_id,

        "booking_id": booking_id

    }


    try:

        # ==============================================
        # VERIFY AND LOCK BOOKING
        # ==============================================

        tournament_id = db.scalar(

            text("""

                SELECT

                    t.tournament_id

                FROM arenaai.tournaments t

                JOIN arenaai.bookings b

                    ON b.tournament_id = t.tournament_id

                WHERE b.booking_id = :booking_id

                AND t.organizer_id = :admin_id

                FOR UPDATE OF t, b

            """),

            parameters

        )


        if tournament_id is None:

            raise HTTPException(

                status_code=404,

                detail="Booking not found."

            )


        # ==============================================
        # CANCEL BOOKING
        # ==============================================

        cancelled_id = db.scalar(

            text("""

                UPDATE arenaai.bookings b

                SET

                    booking_status = 'cancelled',

                    cancelled_at = clock_timestamp()


                FROM arenaai.tournaments t


                WHERE b.booking_id = :booking_id

                AND b.tournament_id = t.tournament_id

                AND t.organizer_id = :admin_id

                AND b.booking_status = 'confirmed'

                AND t.status = 'open'

                AND t.entry_fee = 0

                AND clock_timestamp() < t.registration_end

                AND clock_timestamp() < t.start_at


                AND NOT EXISTS (

                    SELECT 1

                    FROM arenaai.round_teams rt

                    WHERE rt.booking_id = b.booking_id

                )


                RETURNING b.booking_id

            """),

            parameters

        )


        if cancelled_id is None:

            raise HTTPException(

                status_code=409,

                detail=(

                    "Booking cannot be cancelled. "

                    "Registration may be closed or "

                    "the squad may already be assigned."

                )

            )


        # ==============================================
        # SAVE DATABASE CHANGES
        # ==============================================

        db.commit()


        return {

            "success": True,

            "message": "Booking cancelled successfully.",

            "booking_id": cancelled_id

        }


    except Exception:

        db.rollback()

        raise