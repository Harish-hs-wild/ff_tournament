import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    Header
)

from sqlalchemy import text

from sqlalchemy.orm import Session

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    EmailStr,
    PositiveInt,
    model_validator
)

from app.database import get_db

from app.services.auth_service import (
    get_current_user
)

from app.utils.security import verify_csrf


# ======================================================
# LOGGER
# ======================================================

logger = logging.getLogger(__name__)


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(

    prefix="/api/v1/me",

    tags=["Player Team"]

)


# ======================================================
# VERIFY PLAYER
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

            detail="Only players can manage squads."

        )


    if not user.is_active:

        raise HTTPException(

            status_code=403,

            detail="Your account is inactive."

        )


    return user


# ======================================================
# PLAYER INPUT VALIDATION
# ======================================================

class PlayerInput(BaseModel):

    model_config = ConfigDict(

        str_strip_whitespace=True,

        extra="forbid"

    )


    name: str = Field(

        min_length=1,

        max_length=100

    )


    uid: str = Field(

        min_length=1,

        max_length=30,

        pattern=r"^[0-9]+$"

    )


    email: EmailStr = Field(

        max_length=255

    )


# ======================================================
# SQUAD INPUT VALIDATION
# ======================================================

class SquadInput(BaseModel):

    model_config = ConfigDict(

        str_strip_whitespace=True,

        extra="forbid"

    )


    id: PositiveInt | None = None


    name: str = Field(

        min_length=1,

        max_length=80

    )


    players: list[PlayerInput] = Field(

        min_length=4,

        max_length=4

    )


    # Prevent duplicate Free Fire UIDs

    @model_validator(mode="after")
    def validate_players(self):

        uids = [

            player.uid

            for player in self.players

        ]


        if len(set(uids)) != 4:

            raise ValueError(

                "Each player must have a unique Free Fire UID."

            )


        return self


# ======================================================
# FETCH PLAYER SQUADS
# ======================================================

def fetch_squads(

    db: Session,

    player

):

    rows = db.execute(

        text("""

            SELECT

                t.team_id,

                t.team_name,

                tm.member_number,

                tm.player_name,

                tm.game_uid,

                tm.email,

                tm.member_role

            FROM arenaai.teams t

            LEFT JOIN arenaai.team_members tm

                ON tm.team_id = t.team_id

            WHERE t.captain_id = :captain_id

            ORDER BY

                t.team_id,

                CASE

                    WHEN tm.member_role = 'captain'

                    THEN 0

                    ELSE 1

                END,

                tm.member_number

        """),

        {

            "captain_id": player.user_id

        }

    ).mappings().all()


    squads = {}


    for row in rows:

        team_id = row.team_id


        if team_id not in squads:

            squads[team_id] = {

                "id": team_id,

                "name": row.team_name,

                "captain_name": player.full_name,

                "captain_email": player.email,

                "players": []

            }


        if row.member_number is not None:

            squads[team_id]["players"].append({

                "name": row.player_name,

                "uid": row.game_uid,

                "email": row.email,

                "role": row.member_role

            })


    return list(squads.values())


# ======================================================
# GET ALL MY SQUADS
# ======================================================

@router.get("/squads")
def get_my_squads(

    response: Response,

    player=Depends(require_player),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    return fetch_squads(

        db=db,

        player=player

    )


# ======================================================
# GET DEFAULT TEAM
# COMPATIBILITY WITH EXISTING BOOKING PAGE
# ======================================================

@router.get("/team")
def get_my_team(

    response: Response,

    player=Depends(require_player),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    squads = fetch_squads(

        db=db,

        player=player

    )


    if not squads:

        return None


    return squads[0]


# ======================================================
# CREATE OR UPDATE SQUAD
# ======================================================

@router.put("/squads")
def save_squad(

    request: Request,

    data: SquadInput,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    player=Depends(require_player),

    db: Session = Depends(get_db)

):

    # Verify security token

    verify_csrf(

        request,

        csrf_token

    )


    # Player 1 is the logged-in captain

    captain_email = str(player.email).strip().lower()


    if (

        str(data.players[0].email).lower()

        != captain_email

    ):

        raise HTTPException(

            status_code=422,

            detail="Player 1 must use the captain's email."

        )


    try:

        # ==============================================
        # CREATE NEW SQUAD
        # ==============================================

        if data.id is None:

            team_id = db.scalar(

                text("""

                    INSERT INTO arenaai.teams (

                        team_name,

                        captain_id

                    )

                    VALUES (

                        :team_name,

                        :captain_id

                    )

                    RETURNING team_id

                """),

                {

                    "team_name": data.name,

                    "captain_id": player.user_id

                }

            )


        # ==============================================
        # UPDATE EXISTING SQUAD
        # ==============================================

        else:

            team_id = db.scalar(

                text("""

                    UPDATE arenaai.teams

                    SET team_name = :team_name

                    WHERE team_id = :team_id

                    AND captain_id = :captain_id

                    RETURNING team_id

                """),

                {

                    "team_name": data.name,

                    "team_id": data.id,

                    "captain_id": player.user_id

                }

            )


            # Prevent editing another player's squad

            if team_id is None:

                raise HTTPException(

                    status_code=404,

                    detail="Squad not found or access denied."

                )


        # ==============================================
        # PRESERVE EXISTING LINKED PLAYER ACCOUNTS
        # ==============================================

        existing_members = db.execute(

            text("""

                SELECT

                    game_uid,

                    user_id,

                    email

                FROM arenaai.team_members

                WHERE team_id = :team_id

                FOR UPDATE

            """),

            {

                "team_id": team_id

            }

        ).mappings().all()


        linked_accounts = {

            (

                row.game_uid,

                row.email.lower()

            ): row.user_id

            for row in existing_members

            if row.user_id is not None

            and row.user_id != player.user_id

        }


        # ==============================================
        # REPLACE EXISTING ROSTER
        # ==============================================

        db.execute(

            text("""

                DELETE FROM arenaai.team_members

                WHERE team_id = :team_id

            """),

            {

                "team_id": team_id

            }

        )


        # ==============================================
        # PREPARE FOUR PLAYERS
        # ==============================================

        members = []


        for index, member in enumerate(

            data.players,

            start=1

        ):

            is_captain = index == 1

            email = str(member.email).lower()


            if is_captain:

                member_user_id = player.user_id

            else:

                member_user_id = linked_accounts.get(

                    (member.uid, email)

                )


            members.append({

                "team_id": team_id,

                "user_id": member_user_id,

                "member_number": index,

                "player_name": member.name,

                "game_uid": member.uid,

                "email": email,

                "member_role": (

                    "captain"

                    if is_captain

                    else "player"

                )

            })


        # ==============================================
        # INSERT FOUR PLAYERS
        # ==============================================

        db.execute(

            text("""

                INSERT INTO arenaai.team_members (

                    team_id,

                    user_id,

                    member_number,

                    player_name,

                    game_uid,

                    email,

                    member_role

                )

                VALUES (

                    :team_id,

                    :user_id,

                    :member_number,

                    :player_name,

                    :game_uid,

                    :email,

                    :member_role

                )

            """),

            members

        )


        # ==============================================
        # COMMIT TRANSACTION
        # ==============================================

        db.commit()


        # ==============================================
        # RETURN SAVED SQUAD
        # ==============================================

        return {

            "success": True,

            "message": "Squad saved successfully.",

            "id": team_id,

            "name": data.name,

            "captain_name": player.full_name,

            "captain_email": player.email,

            "players": [

                {

                    "name": member["player_name"],

                    "uid": member["game_uid"],

                    "email": member["email"],

                    "role": member["member_role"]

                }

                for member in members

            ]

        }


    except HTTPException:

        db.rollback()

        raise


    except IntegrityError as exc:

        db.rollback()


        logger.error(

            "Squad integrity error: %s",

            type(exc).__name__

        )


        raise HTTPException(

            status_code=409,

            detail="Unable to save squad. Check player details."

        ) from exc


    except SQLAlchemyError as exc:

        db.rollback()


        logger.error(

            "Squad database error: %s",

            type(exc).__name__

        )


        raise HTTPException(

            status_code=500,

            detail="Unable to save squad. Please try again."

        ) from exc
# ======================================================
# GET MY BOOKINGS
# ======================================================

# My bookings. The dashboard also includes teams linked to the current user.
# Keep historical access limited to the booker once a booking is cancelled.
_HISTORY = """
    SELECT b.booking_id AS id, b.tournament_id, t.tournament_name,
           t.start_at AS starts_at, s.slot_number AS slot, tm.team_name,
           b.booking_status AS status, t.status AS tournament_status,
           b.booked_at, b.cancelled_at,
           (b.booked_by = :uid AND b.booking_status='confirmed'
            AND t.status='open' AND clock_timestamp() < t.registration_end
            AND clock_timestamp() < t.start_at AND NOT EXISTS (
              SELECT 1 FROM arenaai.round_teams rt
              JOIN arenaai.match_teams mt USING(round_id, group_id, team_id)
              JOIN arenaai.matches m ON m.match_id=mt.match_id
              LEFT JOIN arenaai.room_credentials rc ON rc.match_id=m.match_id
              WHERE rt.booking_id=b.booking_id AND (
                  rc.is_published OR m.status IN ('ongoing','completed')
                  OR mt.attendance_status <> 'expected'
                  OR EXISTS (SELECT 1 FROM arenaai.match_results mr
                             WHERE mr.match_team_id=mt.match_team_id)
                  OR EXISTS (SELECT 1 FROM arenaai.disputes d
                             WHERE d.match_team_id=mt.match_team_id)
              )
            )) AS can_cancel,
           COALESCE((
             SELECT jsonb_agg(jsonb_build_object(
                'round', r.round_name, 'group', g.group_name,
                'number', m.match_number, 'map', m.map_name,
                'starts_at', m.scheduled_at, 'status', m.status
             ) ORDER BY m.scheduled_at, m.match_id)
             FROM arenaai.round_teams rt
             JOIN arenaai.rounds r ON r.round_id=rt.round_id
             JOIN arenaai.groups g ON g.group_id=rt.group_id
             JOIN arenaai.match_teams mt ON mt.round_id=rt.round_id
               AND mt.team_id=rt.team_id AND mt.group_id=rt.group_id
             JOIN arenaai.matches m ON m.match_id=mt.match_id
             WHERE rt.booking_id=b.booking_id AND b.booking_status='confirmed'
           ), '[]'::jsonb) AS matches
    FROM arenaai.bookings b
    JOIN arenaai.tournaments t ON t.tournament_id=b.tournament_id
    JOIN arenaai.teams tm ON tm.team_id=b.team_id
    JOIN arenaai.slots s ON s.slot_id=b.slot_id AND s.tournament_id=b.tournament_id
    WHERE (b.booked_by=:uid OR (
       b.booking_status='confirmed' AND t.status IN ('open','closed','ongoing')
       AND (tm.captain_id=:uid OR EXISTS (
          SELECT 1 FROM arenaai.team_members p
          WHERE p.team_id=b.team_id AND p.user_id=:uid
       ))
    ))
"""

@router.get("/bookings")
def get_my_bookings(response: Response, player=Depends(require_player),
                    db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(text(_HISTORY + " ORDER BY b.booked_at DESC, b.booking_id DESC"),
                      {"uid": player.user_id}).mappings()
    return [dict(row) for row in rows]


@router.delete("/bookings/{booking_id}")
def cancel_my_booking(booking_id: PositiveInt, request: Request,
                      csrf_token: str = Header(..., alias="X-CSRF-Token"),
                      player=Depends(require_player), db: Session = Depends(get_db)):
    verify_csrf(request, csrf_token)
    args = {"uid": player.user_id, "bid": booking_id}
    try:
        # Serialize booking changes with tournament and slot updates.
        owned = db.scalar(text("""
            SELECT b.booking_id FROM arenaai.bookings b
            JOIN arenaai.tournaments t ON t.tournament_id=b.tournament_id
            JOIN arenaai.slots s ON s.slot_id=b.slot_id
            WHERE b.booking_id=:bid AND b.booked_by=:uid
            FOR UPDATE OF t,s,b
        """), args)
        if owned is None:
            raise HTTPException(404, "Booking not found.")

        db.execute(text("""
            SELECT m.match_id FROM arenaai.round_teams rt
            JOIN arenaai.match_teams mt USING(round_id,group_id,team_id)
            JOIN arenaai.matches m ON m.match_id=mt.match_id
            WHERE rt.booking_id=:bid ORDER BY m.match_id
            FOR UPDATE OF m,mt,rt
        """), args).all()
        row = db.execute(text(_HISTORY + " AND b.booking_id=:bid"), args).mappings().one()
        if not row["can_cancel"]:
            raise HTTPException(409, "Cancellation is unavailable. Refresh your bookings or contact the organizer.")

        # Release the lobby seats first. Retain the original booking for history.
        db.execute(text("""
            DELETE FROM arenaai.match_teams mt USING arenaai.round_teams rt
            WHERE rt.booking_id=:bid AND mt.round_id=rt.round_id
              AND mt.group_id=rt.group_id AND mt.team_id=rt.team_id
        """), args)
        db.execute(text("DELETE FROM arenaai.round_teams WHERE booking_id=:bid"), args)
        changed = db.scalar(text("""
            UPDATE arenaai.bookings b
            SET booking_status='cancelled', cancelled_at=clock_timestamp()
            FROM arenaai.tournaments t
            WHERE t.tournament_id=b.tournament_id AND b.booking_id=:bid
              AND b.booked_by=:uid AND b.booking_status='confirmed'
              AND t.status='open' AND clock_timestamp()<t.registration_end
              AND clock_timestamp()<t.start_at
            RETURNING b.booking_id
        """), args)
        if changed is None:
            raise HTTPException(409, "The cancellation window has closed.")
        db.commit()
        return {"success": True, "id": changed, "message": "Booking cancelled."}
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Linked records prevent cancellation. Contact the organizer.") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Booking cancellation failed: %s", type(exc).__name__)
        raise HTTPException(500, "Could not cancel booking. Refresh to check the status.") from exc



@router.get("/dashboard")
def player_dashboard(

    response: Response,

    player=Depends(require_player),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    try:

        result = db.execute(

            text("""

                WITH active AS (

                    SELECT

                        b.booking_id,

                        b.tournament_id,

                        b.team_id,

                        t.tournament_name,

                        t.start_at,

                        s.slot_number AS slot,

                        tm.team_name,

                        b.booking_status AS status

                    FROM arenaai.bookings b

                    JOIN arenaai.tournaments t
                        ON t.tournament_id = b.tournament_id

                    JOIN arenaai.slots s
                        ON s.slot_id = b.slot_id

                    JOIN arenaai.teams tm
                        ON tm.team_id = b.team_id

                    WHERE b.booking_status = 'confirmed'

                    AND t.status IN (
                        'open',
                        'closed',
                        'ongoing'
                    )

                    AND (

                        tm.captain_id = :uid

                        OR EXISTS (

                            SELECT 1

                            FROM arenaai.team_members p

                            WHERE p.team_id = b.team_id

                            AND p.user_id = :uid

                        )

                    )

                ),

                upcoming AS (

                    SELECT DISTINCT

                        m.match_id AS id,

                        a.tournament_id,

                        a.tournament_name,

                        r.round_name,

                        g.group_name,

                        mt.lobby_slot,

                        m.match_number AS number,

                        m.scheduled_at AS starts_at,

                        m.map_name AS map,

                        CASE

                            WHEN c.is_published = TRUE

                            THEN 'published'

                            ELSE 'pending'

                        END AS room_status

                    FROM active a

                    JOIN arenaai.round_teams rt

                        ON rt.booking_id = a.booking_id

                    JOIN arenaai.rounds r

                        ON r.round_id = rt.round_id

                    JOIN arenaai.groups g

                        ON g.group_id = rt.group_id

                        AND g.round_id = rt.round_id

                    JOIN arenaai.match_teams mt

                        ON mt.team_id = rt.team_id

                        AND mt.round_id = rt.round_id

                        AND mt.group_id = rt.group_id

                    JOIN arenaai.matches m

                        ON m.match_id = mt.match_id

                    LEFT JOIN arenaai.room_credentials c

                        ON c.match_id = m.match_id

                    WHERE rt.qualification_status = 'qualified'

                    AND mt.attendance_status IN (
                        'expected',
                        'present'
                    )

                    AND r.status IN (
                        'scheduled',
                        'ongoing'
                    )

                    AND m.status = 'scheduled'

                    AND m.scheduled_at >= NOW()

                )

                SELECT

                    COALESCE(

                        (

                            SELECT jsonb_agg(

                                a ORDER BY

                                a.start_at,

                                a.booking_id

                            )

                            FROM active a

                        ),

                        '[]'

                    ) AS active_bookings,


                    COALESCE(

                        (

                            SELECT jsonb_agg(

                                u ORDER BY

                                u.starts_at,

                                u.id

                            )

                            FROM upcoming u

                        ),

                        '[]'

                    ) AS upcoming_matches,


                    (

                        SELECT COUNT(*)

                        FROM arenaai.disputes

                        WHERE raised_by = :uid

                        AND status IN (
                            'open',
                            'under_review'
                        )

                    ) AS open_disputes

            """),

            {
                "uid": player.user_id
            }

        ).mappings().one()


        # ==============================================
        # ACTIVE BOOKINGS
        # ==============================================

        active_bookings = result["active_bookings"]


        # ==============================================
        # UPCOMING MATCHES
        # ==============================================

        upcoming_matches = result["upcoming_matches"]


        # ==============================================
        # OPEN DISPUTES
        # ==============================================

        open_disputes = result["open_disputes"]


        # ==============================================
        # DASHBOARD STATISTICS
        # ==============================================

        metrics = {

            "active_bookings": len(active_bookings),

            "upcoming_matches": len(upcoming_matches),

            "open_disputes": open_disputes

        }


        # ==============================================
        # RETURN DASHBOARD DATA
        # ==============================================

        return {

            "metrics": metrics,

            "upcoming_matches": upcoming_matches,

            "active_bookings": active_bookings

        }


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(

            "Player dashboard database error: %s",

            type(exc).__name__

        )

        raise HTTPException(

            status_code=500,

            detail="Unable to load player dashboard."

        ) from exc
