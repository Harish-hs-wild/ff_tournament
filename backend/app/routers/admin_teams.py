from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response
)

from sqlalchemy import text

from sqlalchemy.orm import Session

from pydantic import PositiveInt

from app.database import get_db

from app.services.auth_service import require_admin


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(

    prefix="/api/v1/teams",

    tags=["Admin Teams"]

)


# ======================================================
# COMMON TEAM QUERY
# ======================================================

TEAM_QUERY = """

    SELECT

        t.team_id AS id,

        t.team_name AS name,

        u.full_name AS captain_name,

        u.email AS captain_email,

        COUNT(m.member_id) AS player_count,

        CASE

            WHEN NOT u.is_active
                THEN 'Captain inactive'

            WHEN COUNT(m.member_id) = 4
                THEN 'Complete'

            ELSE 'Incomplete'

        END AS status

    FROM arenaai.teams t

    JOIN arenaai.users u

        ON u.user_id = t.captain_id

    LEFT JOIN arenaai.team_members m

        ON m.team_id = t.team_id

    WHERE EXISTS (

        SELECT 1

        FROM arenaai.bookings b

        JOIN arenaai.tournaments e

            ON e.tournament_id = b.tournament_id

        WHERE b.team_id = t.team_id

        AND b.booking_status = 'confirmed'

        AND e.organizer_id = :admin_id

    )

"""


# ======================================================
# GET ALL REGISTERED TEAMS
# ======================================================

@router.get("")
def get_registered_teams(

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    query = text(

        TEAM_QUERY + """

            GROUP BY

                t.team_id,

                u.user_id

            ORDER BY

                LOWER(t.team_name),

                t.team_id

        """

    )

    teams = db.execute(

        query,

        {

            "admin_id": admin.user_id

        }

    ).mappings().all()

    return [

        dict(team)

        for team in teams

    ]


# ======================================================
# GET INDIVIDUAL TEAM DETAILS
# ======================================================

@router.get("/{team_id}")
def get_team_details(

    team_id: PositiveInt,

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    # ==================================================
    # FETCH TEAM INFORMATION
    # ==================================================

    team = db.execute(

        text(

            TEAM_QUERY + """

                AND t.team_id = :team_id

                GROUP BY

                    t.team_id,

                    u.user_id

            """

        ),

        {

            "team_id": team_id,

            "admin_id": admin.user_id

        }

    ).mappings().first()


    # ==================================================
    # CHECK TEAM ACCESS
    # ==================================================

    if team is None:

        raise HTTPException(

            status_code=404,

            detail="Team not found."

        )


    # ==================================================
    # FETCH TEAM MEMBERS
    # ==================================================

    players = db.execute(

        text("""

            SELECT

                member_number AS number,

                player_name AS name,

                game_uid AS uid,

                email,

                member_role AS role

            FROM arenaai.team_members

            WHERE team_id = :team_id

            ORDER BY member_number

        """),

        {

            "team_id": team_id

        }

    ).mappings().all()


    # ==================================================
    # RETURN TEAM DETAILS
    # ==================================================

    return {

        "id": team["id"],

        "name": team["name"],

        "captain_name": team["captain_name"],

        "captain_email": team["captain_email"],

        "player_count": team["player_count"],

        "status": team["status"],

        "players": [

            dict(player)

            for player in players

        ]

    }