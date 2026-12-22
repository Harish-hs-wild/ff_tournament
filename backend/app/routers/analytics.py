from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response
)

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.auth_service import require_admin


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["Analytics"]
)


# ======================================================
# ANALYTICS DATABASE QUERY
# ======================================================

ANALYTICS_QUERY = text("""

    WITH events AS (

        SELECT

            tournament_id AS id,
            tournament_name AS name,
            max_teams AS capacity,
            status,
            start_at

        FROM arenaai.tournaments

        WHERE organizer_id = :admin

        AND status NOT IN ('draft', 'cancelled')

        AND (

            CAST(:lo AS date) IS NULL

            OR start_at >= (

                CAST(:lo AS timestamp)

                AT TIME ZONE 'Asia/Kolkata'

            )

        )

        AND (

            CAST(:hi AS date) IS NULL

            OR start_at < (

                CAST(
                    CAST(:hi AS date) + 1
                    AS timestamp
                )

                AT TIME ZONE 'Asia/Kolkata'

            )

        )

    ),


    -- Confirmed bookings

    booked AS (

        SELECT b.*

        FROM arenaai.bookings b

        JOIN events e
            ON e.id = b.tournament_id

        WHERE b.booking_status = 'confirmed'

    ),


    -- Tournament matches

    games AS (

        SELECT

            r.tournament_id,
            m.match_id,
            m.map_name,
            m.status

        FROM events e

        JOIN arenaai.rounds r
            ON r.tournament_id = e.id

        JOIN arenaai.matches m
            ON m.round_id = r.round_id

    ),


    -- Dispute information

    issues AS (

        SELECT

            g.tournament_id,
            d.status

        FROM games g

        JOIN arenaai.match_teams mt
            ON mt.match_id = g.match_id

        JOIN arenaai.disputes d
            ON d.match_team_id = mt.match_team_id

    ),


    -- Individual tournament performance

    performance AS (

        SELECT

            e.*,

            COALESCE(b.n, 0) AS bookings,

            COALESCE(g.n, 0) AS completed_matches,

            COALESCE(i.n, 0) AS disputes

        FROM events e

        LEFT JOIN (

            SELECT

                tournament_id,
                COUNT(*) AS n

            FROM booked

            GROUP BY tournament_id

        ) b ON b.tournament_id = e.id


        LEFT JOIN (

            SELECT

                tournament_id,
                COUNT(*) AS n

            FROM games

            WHERE status = 'completed'

            GROUP BY tournament_id

        ) g ON g.tournament_id = e.id


        LEFT JOIN (

            SELECT

                tournament_id,
                COUNT(*) AS n

            FROM issues

            GROUP BY tournament_id

        ) i ON i.tournament_id = e.id

    ),


    -- Top performing squads

    leaders AS (

        SELECT

            t.team_id,

            t.team_name,

            SUM(s.total_points) AS points,

            SUM(s.total_kills) AS kills

        FROM games g

        JOIN arenaai.match_teams mt
            ON mt.match_id = g.match_id

        JOIN arenaai.match_results s
            ON s.match_team_id = mt.match_team_id

        JOIN arenaai.teams t
            ON t.team_id = mt.team_id

        WHERE g.status = 'completed'

        AND s.verification_status = 'verified'

        GROUP BY

            t.team_id,
            t.team_name

        ORDER BY

            points DESC,
            kills DESC,
            t.team_id

        LIMIT 10

    ),


    -- Daily booking trends

    trend AS (

        SELECT

            TO_CHAR(

                booked_at AT TIME ZONE 'Asia/Kolkata',

                'YYYY-MM-DD'

            ) AS day,

            COUNT(*) AS n

        FROM booked

        GROUP BY 1

    ),


    -- Most played maps

    maps AS (

        SELECT

            map_name,

            COUNT(*) AS n

        FROM games

        WHERE status = 'completed'

        GROUP BY map_name

    ),


    -- Dispute status distribution

    states AS (

        SELECT

            status,

            COUNT(*) AS n

        FROM issues

        GROUP BY status

    )


    -- Final response

    SELECT

        (

            SELECT JSONB_AGG(

                p ORDER BY p.start_at DESC, p.id DESC

            )

            FROM performance p

        ) AS tournaments,


        (

            SELECT COUNT(DISTINCT team_id)

            FROM booked

        ) AS teams,


        (

            SELECT COUNT(DISTINCT tm.game_uid)

            FROM booked b

            JOIN arenaai.team_members tm
                ON tm.team_id = b.team_id

        ) AS players,


        (

            SELECT JSONB_AGG(

                l ORDER BY points DESC, kills DESC, team_id

            )

            FROM leaders l

        ) AS leaders,


        (

            SELECT JSONB_OBJECT_AGG(day, n)

            FROM trend

        ) AS trend,


        (

            SELECT JSONB_OBJECT_AGG(map_name, n)

            FROM maps

        ) AS maps,


        (

            SELECT JSONB_OBJECT_AGG(status, n)

            FROM states

        ) AS disputes

""")


# ======================================================
# CALCULATE PERCENTAGE
# ======================================================

def calculate_percentage(value, total):

    if not total:

        return 0

    return round(
        (value / total) * 100,
        2
    )


# ======================================================
# CALCULATE ANALYTICS METRICS
# ======================================================

def summarize_analytics(row):

    data = dict(row)

    tournaments = data["tournaments"] or []

    data["tournaments"] = tournaments

    data["leaders"] = data["leaders"] or []

    data["trend"] = data["trend"] or {}

    data["maps"] = data["maps"] or {}

    data["disputes"] = data["disputes"] or {}


    # Individual tournament occupancy

    for tournament in tournaments:

        tournament["occupancy"] = calculate_percentage(

            tournament["bookings"],

            tournament["capacity"]

        )


    # Total tournaments

    total_tournaments = len(tournaments)


    # Total confirmed bookings

    confirmed_bookings = sum(

        tournament["bookings"]

        for tournament in tournaments

    )


    # Total slot capacity

    total_capacity = sum(

        tournament["capacity"]

        for tournament in tournaments

    )


    # Completed tournaments

    completed_tournaments = sum(

        tournament["status"] == "completed"

        for tournament in tournaments

    )


    # Completed matches

    completed_matches = sum(

        tournament["completed_matches"]

        for tournament in tournaments

    )


    # Overall occupancy

    occupancy_percent = calculate_percentage(

        confirmed_bookings,

        total_capacity

    )


    # Tournament completion percentage

    completion_percent = calculate_percentage(

        completed_tournaments,

        total_tournaments

    )


    # Final metrics

    data["metrics"] = {

        "total_tournaments": total_tournaments,

        "confirmed_bookings": confirmed_bookings,

        "total_capacity": total_capacity,

        "occupancy_percent": occupancy_percent,

        "completed_matches": completed_matches,

        "completed_tournaments": completed_tournaments,

        "completion_percent": completion_percent

    }

    return data


# ======================================================
# ADMIN ANALYTICS API
# ======================================================

@router.get("/analytics")
def get_admin_analytics(

    response: Response,

    from_date: date | None = Query(
        None,
        alias="from"
    ),

    to_date: date | None = Query(
        None,
        alias="to"
    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    # Validate date range

    if (
        from_date
        and to_date
        and from_date > to_date
    ):

        raise HTTPException(

            status_code=422,

            detail="From date cannot be after To date."

        )


    # Fetch analytics from PostgreSQL

    result = db.execute(

        ANALYTICS_QUERY,

        {

            "admin": admin.user_id,

            "lo": from_date,

            "hi": to_date

        }

    ).mappings().one()


    return summarize_analytics(result)