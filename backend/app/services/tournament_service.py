from datetime import datetime, timezone
from math import ceil
from fastapi import HTTPException

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.tournament import Tournament
from app.models.round import TournamentRound
from app.models.group import TournamentGroup
from app.models.match import TournamentMatch
from app.models.slot import Slot

from app.schemas.tournament import TournamentCreate


MAX_TEAMS_PER_GROUP = 12


# ==========================================
# GENERATE GROUP NAME
# ==========================================

def generate_group_name(index: int):

    name = ""

    number = index + 1

    while number > 0:

        number, remainder = divmod(
            number - 1,
            26
        )

        name = chr(65 + remainder) + name

    return f"Group {name}"


# ==========================================
# CREATE TOURNAMENT
# ==========================================

def create_tournament(
    db: Session,
    data: TournamentCreate,
    admin: User,
    *,
    commit: bool = True
):

    now = datetime.now(timezone.utc)

    first_match = data.rounds[0].matches[0].starts_at

    if first_match <= now:

        raise ValueError(
            "First match must be in the future."
        )

    # Create tournament

    tournament = Tournament(

        organizer_id=admin.user_id,

        tournament_name=data.name,

        description=data.rules,

        event_type=data.type,

        max_teams=data.capacity,

        entry_fee=0,

        prize_pool=0,

        registration_start=now,

        registration_end=first_match,

        start_at=first_match,

        status=data.registration_status
    )

    db.add(tournament)

    db.flush()

    # Automatic slot generation

    slots = [

        Slot(
            tournament_id=tournament.tournament_id,
            slot_number=number,
            is_enabled=True
        )

        for number in range(
            1,
            data.capacity + 1
        )
    ]

    db.add_all(slots)

    total_groups = 0

    total_matches = 0

    # Create rounds

    for round_index, round_data in enumerate(
        data.rounds,
        start=1
    ):

        # Number of teams advancing to next round

        qualifying_teams = None

        if round_index < len(data.rounds):

            qualifying_teams = (
                data.rounds[round_index].teams
            )

        tournament_round = TournamentRound(

            tournament_id=tournament.tournament_id,

            round_name=round_data.name,

            round_number=round_index,

            qualifying_teams=qualifying_teams,

            status="scheduled"
        )

        db.add(tournament_round)

        db.flush()

        # Calculate groups

        team_count = round_data.teams

        group_count = ceil(
            team_count / MAX_TEAMS_PER_GROUP
        )

        base_size, remaining = divmod(
            team_count,
            group_count
        )

        groups = []

        # Create groups

        for group_index in range(group_count):

            group_capacity = base_size

            if group_index < remaining:

                group_capacity += 1

            group = TournamentGroup(

                round_id=tournament_round.round_id,

                group_name=generate_group_name(
                    group_index
                ),

                max_teams=group_capacity
            )

            groups.append(group)

        db.add_all(groups)

        db.flush()

        total_groups += len(groups)

        # Create matches for every group

        matches = []

        for group in groups:

            for match_number, match_data in enumerate(
                round_data.matches,
                start=1
            ):

                match = TournamentMatch(

                    group_id=group.group_id,

                    round_id=tournament_round.round_id,

                    match_number=match_number,

                    map_name=match_data.map,

                    scheduled_at=match_data.starts_at,

                    status="scheduled"
                )

                matches.append(match)

        db.add_all(matches)

        total_matches += len(matches)

    # Save everything together

    db.flush()

    if commit:
         db.commit()

    return {

        "success": True,

        "message": "Tournament created successfully",

        "id": tournament.tournament_id,

        "name": tournament.tournament_name,

        "total_slots": data.capacity,

        "total_rounds": len(data.rounds),

        "total_groups": total_groups,

        "total_matches": total_matches
    }


# ==========================================
# GET ALL TOURNAMENTS
# ==========================================

def get_tournaments(db: Session):

    query = text("""
        SELECT
            t.tournament_id AS id,
            t.tournament_name AS name,
            t.event_type AS type,
            t.description AS rules,
            t.max_teams AS capacity,
            t.status AS registration_status,
            t.start_at AS starts_at,

            (
                SELECT COUNT(*)
                FROM arenaai.rounds r
                WHERE r.tournament_id = t.tournament_id
            ) AS round_count,

            (
                SELECT COUNT(*)
                FROM arenaai.matches m
                JOIN arenaai.rounds r
                    ON r.round_id = m.round_id
                WHERE r.tournament_id = t.tournament_id
            ) AS match_count,

            (
                SELECT COUNT(*)
                FROM arenaai.bookings b
                WHERE b.tournament_id = t.tournament_id
                AND b.booking_status = 'confirmed'
            ) AS booked_count

        FROM arenaai.tournaments t

        ORDER BY t.created_at DESC
    """)

    result = db.execute(query).mappings().all()

    return [
        dict(row)
        for row in result
    ]


# ==========================================
# GET SINGLE TOURNAMENT
# ==========================================

def get_tournament_by_id(
    db: Session,
    tournament_id: int
):

    tournament = db.get(
        Tournament,
        tournament_id
    )

    if tournament is None:

        return None

    rounds = db.scalars(

        select(TournamentRound)

        .where(
            TournamentRound.tournament_id
            == tournament_id
        )

        .order_by(
            TournamentRound.round_number
        )

    ).all()

    round_list = []

    for round_data in rounds:

        results = db.execute(

            select(
                TournamentMatch,
                TournamentGroup.group_name
            )

            .join(
                TournamentGroup,
                TournamentMatch.group_id
                == TournamentGroup.group_id
            )

            .where(
                TournamentMatch.round_id
                == round_data.round_id
            )

            .order_by(
                TournamentMatch.group_id,
                TournamentMatch.match_number
            )

        ).all()

        match_list = []

        for match, group_name in results:

            match_list.append({

                "id": match.match_id,

                "number": match.match_number,

                "group_id": match.group_id,

                "group_name": group_name,

                "map": match.map_name,

                "starts_at": match.scheduled_at,

                "status": match.status
            })

        round_list.append({

            "id": round_data.round_id,

            "name": round_data.round_name,

            "round_number": round_data.round_number,

            "qualifying_teams": (
                round_data.qualifying_teams
            ),

            "matches": match_list
        })

    return {

        "id": tournament.tournament_id,

        "name": tournament.tournament_name,

        "type": tournament.event_type,

        "capacity": tournament.max_teams,

        "rules": tournament.description,

        "registration_status": tournament.status,

        "starts_at": tournament.start_at,

        "rounds": round_list
    }

# ======================================================
# GET ORGANIZER TOURNAMENTS
# ======================================================

def get_admin_tournaments(
    db: Session,
    admin_id: int
):

    rows = db.execute(

        text("""

            SELECT

                tournament_id AS id,

                tournament_name AS name,

                status,

                max_teams AS capacity,

                start_at

            FROM arenaai.tournaments

            WHERE organizer_id = :admin_id

            ORDER BY created_at DESC, tournament_id DESC

        """),

        {
            "admin_id": admin_id
        }

    ).mappings().all()

    return [dict(row) for row in rows]


# ======================================================
# GET ROUNDS, GROUPS, MATCHES AND SQUADS
# ======================================================

def get_admin_rounds(

    db: Session,

    tournament_id: int,

    admin_id: int

):

    parameters = {

        "tid": tournament_id,

        "admin_id": admin_id

    }


    # ==============================================
    # VERIFY TOURNAMENT OWNERSHIP
    # ==============================================

    tournament = db.execute(

        text("""

            SELECT

                tournament_id AS id,

                tournament_name AS name,

                max_teams AS capacity,

                status

            FROM arenaai.tournaments

            WHERE tournament_id = :tid

            AND organizer_id = :admin_id

        """),

        parameters

    ).mappings().first()


    if tournament is None:

        return None


    # ==============================================
    # FETCH ROUNDS, GROUPS AND MATCHES
    # ==============================================

    schedule = db.execute(

        text("""

            SELECT

                r.round_id,

                r.round_number,

                r.round_name,

                r.status AS round_status,

                r.qualifying_teams,

                g.group_id,

                g.group_name,

                g.max_teams,

                m.match_id,

                m.match_number,

                m.scheduled_at,

                m.map_name,

                m.status,

                COALESCE(
                    c.is_published,
                    FALSE
                ) AS published

            FROM arenaai.rounds r

            LEFT JOIN arenaai.groups g

                ON g.round_id = r.round_id

            LEFT JOIN arenaai.matches m

                ON m.group_id = g.group_id

            LEFT JOIN arenaai.room_credentials c

                ON c.match_id = m.match_id

            WHERE r.tournament_id = :tid

            ORDER BY

                r.round_number,

                g.group_id,

                m.match_number

        """),

        parameters

    ).mappings().all()


    # ==============================================
    # FETCH ASSIGNED SQUADS AND LOBBY SLOTS
    # ==============================================

    squads = db.execute(

        text("""

            SELECT

                rt.group_id,

                t.team_name,

                u.full_name AS captain,

                s.slot_number,

                rt.qualification_status,

                COALESCE(

                    jsonb_object_agg(

                        mt.match_id,

                        mt.lobby_slot

                    ) FILTER (

                        WHERE mt.match_id IS NOT NULL

                    ),

                    '{}'

                ) AS seats

            FROM arenaai.round_teams rt

            JOIN arenaai.bookings b

                ON b.booking_id = rt.booking_id

            JOIN arenaai.slots s

                ON s.slot_id = b.slot_id

            JOIN arenaai.teams t

                ON t.team_id = rt.team_id

            JOIN arenaai.users u

                ON u.user_id = t.captain_id

            LEFT JOIN arenaai.match_teams mt

                ON mt.group_id = rt.group_id

                AND mt.team_id = rt.team_id

                AND mt.round_id = rt.round_id

            WHERE rt.tournament_id = :tid

            AND b.booking_status = 'confirmed'

            GROUP BY

                rt.round_team_id,

                t.team_name,

                u.full_name,

                s.slot_number

            ORDER BY s.slot_number

        """),

        parameters

    ).mappings().all()


    # ==============================================
    # ORGANIZE SQUADS BY GROUP
    # ==============================================

    squad_groups = {}


    for squad in squads:

        group_id = squad["group_id"]


        if group_id not in squad_groups:

            squad_groups[group_id] = []


        squad_groups[group_id].append({

            "team_name": squad["team_name"],

            "captain": squad["captain"],

            "tournament_slot": squad["slot_number"],

            "qualification_status":
                squad["qualification_status"],

            "seats": squad["seats"]

        })


    # ==============================================
    # ORGANIZE ROUNDS AND GROUPS
    # ==============================================

    rounds = {}

    groups = {}


    for row in schedule:

        round_id = row["round_id"]

        group_id = row["group_id"]


        # Create round

        if round_id not in rounds:

            rounds[round_id] = {

                "id": round_id,

                "name": row["round_name"],

                "number": row["round_number"],

                "status": row["round_status"],

                "qualifying_teams":
                    row["qualifying_teams"],

                "groups": []

            }


        if group_id is None:

            continue


        # Create group

        if group_id not in groups:

            assigned_squads = squad_groups.get(
                group_id,
                []
            )


            groups[group_id] = {

                "id": group_id,

                "name": row["group_name"],

                "capacity": row["max_teams"],

                "assigned": len(assigned_squads),

                "squads": assigned_squads,

                "matches": []

            }


            rounds[round_id]["groups"].append(

                groups[group_id]

            )


        # Add individual matches

        if row["match_id"] is not None:

            groups[group_id]["matches"].append({

                "id": row["match_id"],

                "number": row["match_number"],

                "map": row["map_name"],

                "starts_at": row["scheduled_at"],

                "status": row["status"],

                "room_status": (

                    "published"

                    if row["published"]

                    else "pending"

                )

            })


    # ==============================================
    # RETURN COMPLETE TOURNAMENT STRUCTURE
    # ==============================================

    return {

        "id": tournament["id"],

        "name": tournament["name"],

        "capacity": tournament["capacity"],

        "status": tournament["status"],

        "total_rounds": len(rounds),

        "total_groups": len(groups),

        "total_matches": sum(

            len(group["matches"])

            for group in groups.values()

        ),

        "rounds": list(rounds.values())

    }


# ======================================================
# ADD NEW ROUND TO EXISTING TOURNAMENT
# ======================================================

def add_tournament_round(

    db: Session,

    tournament_id: int,

    data,

    admin_id: int

):

    # ==============================================
    # VERIFY AND LOCK TOURNAMENT
    # ==============================================

    tournament = db.execute(

        text("""

            SELECT

                tournament_id,

                max_teams,

                status

            FROM arenaai.tournaments

            WHERE tournament_id = :tid

            AND organizer_id = :admin_id

            FOR UPDATE

        """),

        {

            "tid": tournament_id,

            "admin_id": admin_id

        }

    ).mappings().first()


    if tournament is None:

        return None


    if tournament["status"] in (

        "completed",

        "cancelled"

    ):

        raise ValueError(
            "Cannot add rounds to this tournament."
        )


    # ==============================================
    # GET PREVIOUS ROUND INFORMATION
    # ==============================================

    previous = db.execute(

        text("""

            SELECT

                r.round_id,

                r.round_number,

                r.status,

                (

                    SELECT SUM(g.max_teams)

                    FROM arenaai.groups g

                    WHERE g.round_id = r.round_id

                ) AS capacity,

                (

                    SELECT MAX(m.scheduled_at)

                    FROM arenaai.matches m

                    JOIN arenaai.rounds x

                        ON x.round_id = m.round_id

                    WHERE x.tournament_id = r.tournament_id

                    AND m.status <> 'cancelled'

                ) AS last_start

            FROM arenaai.rounds r

            WHERE r.tournament_id = :tid

            ORDER BY r.round_number DESC

            LIMIT 1

            FOR UPDATE

        """),

        {
            "tid": tournament_id
        }

    ).mappings().first()


    if previous is None:

        raise ValueError(
            "The tournament must have an initial round."
        )


    if previous["status"] == "cancelled":

        raise ValueError(
            "The previous round is cancelled."
        )


    if not previous["capacity"]:

        raise ValueError(
            "Previous round groups are missing."
        )


    if data.teams > previous["capacity"]:

        raise ValueError(
            "Team count cannot exceed previous round capacity."
        )


    # ==============================================
    # VALIDATE MATCH TIMINGS
    # ==============================================

    last_time = datetime.now(timezone.utc)


    if previous["last_start"] is not None:

        last_time = max(

            last_time,

            previous["last_start"]

        )


    for match in data.matches:

        if match.starts_at <= last_time:

            raise ValueError(

                "Schedule matches in chronological order "
                "after the previous round."

            )

        last_time = match.starts_at


    # ==============================================
    # UPDATE PREVIOUS ROUND QUALIFICATION COUNT
    # ==============================================

    db.execute(

        text("""

            UPDATE arenaai.rounds

            SET qualifying_teams = :teams

            WHERE round_id = :round_id

        """),

        {

            "teams": data.teams,

            "round_id": previous["round_id"]

        }

    )


    # ==============================================
    # CREATE NEW ROUND
    # ==============================================

    new_round = TournamentRound(

        tournament_id=tournament_id,

        round_name=data.name,

        round_number=previous["round_number"] + 1,

        qualifying_teams=None,

        status="scheduled"

    )


    db.add(new_round)

    db.flush()


    # ==============================================
    # AUTOMATIC GROUP GENERATION
    # ==============================================

    group_count = ceil(

        data.teams / MAX_TEAMS_PER_GROUP

    )


    base_size, remaining = divmod(

        data.teams,

        group_count

    )


    groups = []


    for index in range(group_count):

        capacity = base_size + int(
            index < remaining
        )


        group = TournamentGroup(

            round_id=new_round.round_id,

            group_name=generate_group_name(index),

            max_teams=capacity

        )


        groups.append(group)


    db.add_all(groups)

    db.flush()


    # ==============================================
    # GENERATE MATCHES FOR EVERY GROUP
    # ==============================================

    matches = []


    for group in groups:

        for number, match in enumerate(

            data.matches,

            start=1

        ):

            matches.append(

                TournamentMatch(

                    group_id=group.group_id,

                    round_id=new_round.round_id,

                    match_number=number,

                    map_name=match.map,

                    scheduled_at=match.starts_at,

                    status="scheduled"

                )

            )


    db.add_all(matches)


    # ==============================================
    # SAVE EVERYTHING TOGETHER
    # ==============================================

    db.commit()


    return {

        "success": True,

        "message": "Round created successfully.",

        "round_id": new_round.round_id,

        "round_number": new_round.round_number,

        "total_groups": len(groups),

        "total_matches": len(matches)

    }

# ======================================================
# TOURNAMENT MANAGEMENT ELIGIBILITY
# ======================================================

TOURNAMENT_ACTION_QUERY = """
    SELECT t.tournament_id AS id,
           t.tournament_name AS name,
           t.status,
           eligibility.reason IS NULL AS can_delete,
           eligibility.reason AS delete_reason,
           t.status IN ('draft', 'open', 'closed', 'ongoing') AS can_cancel
    FROM arenaai.tournaments t
    CROSS JOIN LATERAL (
        SELECT CASE
            WHEN t.status = 'cancelled' THEN NULL
            WHEN t.status = 'completed'
                THEN 'Completed tournaments are protected.'
            WHEN t.status NOT IN ('draft', 'open', 'closed', 'cancelled')
                THEN 'This tournament cannot be deleted in its current status.'
            WHEN EXISTS (
                SELECT 1 FROM arenaai.bookings b
                WHERE b.tournament_id = t.tournament_id
            ) THEN 'Booking history exists. Cancel the tournament before permanent deletion.'
            WHEN EXISTS (
                SELECT 1 FROM arenaai.rounds r
                JOIN arenaai.matches m ON m.round_id = r.round_id
                JOIN arenaai.match_results s ON s.match_id = m.match_id
                WHERE r.tournament_id = t.tournament_id
            ) THEN 'Match results exist for this tournament.'
            WHEN EXISTS (
                SELECT 1 FROM arenaai.rounds r
                LEFT JOIN arenaai.matches m ON m.round_id = r.round_id
                WHERE r.tournament_id = t.tournament_id
                  AND (r.status IN ('ongoing','completed')
                       OR m.status IN ('ongoing','completed'))
            ) THEN 'A round or match is ongoing or completed.'
            WHEN EXISTS (
                SELECT 1 FROM arenaai.rounds r
                JOIN arenaai.matches m ON m.round_id = r.round_id
                JOIN arenaai.notifications n ON n.match_id = m.match_id
                WHERE r.tournament_id = t.tournament_id
            ) THEN 'Match notification records exist for this tournament.'
            WHEN EXISTS (
                SELECT 1 FROM arenaai.ai_agent_logs l
                WHERE l.tournament_id = t.tournament_id
            ) THEN 'This tournament has protected audit records.'
            ELSE NULL
        END AS reason
    ) AS eligibility
    WHERE t.organizer_id = :admin_id
"""


# ======================================================
# GET AVAILABLE TOURNAMENT ACTIONS
# ======================================================

def get_tournament_actions(

    db: Session,

    admin_id: int

):

    rows = db.execute(

        text(

            TOURNAMENT_ACTION_QUERY + """

            ORDER BY t.tournament_id DESC

            """

        ),

        {
            "admin_id": admin_id
        }

    ).mappings().all()

    return [

        dict(row)

        for row in rows

    ]


# ======================================================
# LOCK AND VERIFY TOURNAMENT OWNERSHIP
# ======================================================

def lock_tournament(

    db: Session,

    tournament_id: int,

    admin_id: int

):

    tournament = db.execute(

        text("""

            SELECT

                tournament_id,

                tournament_name,

                status

            FROM arenaai.tournaments

            WHERE tournament_id = :id

            AND organizer_id = :admin_id

            FOR UPDATE

        """),

        {

            "id": tournament_id,

            "admin_id": admin_id

        }

    ).mappings().first()


    if tournament is None:

        raise HTTPException(

            status_code=404,

            detail="Tournament not found."

        )

    return tournament


# ======================================================
# COMMON ROUND AND MATCH QUERIES
# ======================================================

TOURNAMENT_ROUND_IDS = """

    SELECT round_id

    FROM arenaai.rounds

    WHERE tournament_id = :id

"""


TOURNAMENT_MATCH_IDS = f"""

    SELECT match_id

    FROM arenaai.matches

    WHERE round_id IN (

        {TOURNAMENT_ROUND_IDS}

    )

"""


# ======================================================
# PERMANENTLY DELETE TOURNAMENT
# ======================================================

def delete_tournament(

    db: Session,

    tournament_id: int,

    admin_id: int

):

    parameters = {

        "id": tournament_id,

        "admin_id": admin_id

    }


    # Lock tournament before checking eligibility

    tournament = lock_tournament(

        db=db,

        tournament_id=tournament_id,

        admin_id=admin_id

    )


    # Check eligibility again inside the transaction

    eligibility = db.execute(

        text(

            TOURNAMENT_ACTION_QUERY + """

            AND t.tournament_id = :id

            """

        ),

        parameters

    ).mappings().first()


    if not eligibility or not eligibility["can_delete"]:

        raise HTTPException(

            status_code=409,

            detail=(eligibility["delete_reason"] if eligibility
                    else "Tournament unavailable.")

        )


    # Cancelled tournaments may be purged, including all dependent history.
    # The organizer and status were checked under a row lock above.
    # Keep these statements in the router's single transaction.
    if tournament["status"] == "cancelled":
        assignment_ids = f"""
            SELECT match_team_id FROM arenaai.match_teams
            WHERE match_id IN ({TOURNAMENT_MATCH_IDS})
        """
        for statement in (
            f"DELETE FROM arenaai.disputes WHERE match_team_id IN ({assignment_ids})",
            f"DELETE FROM arenaai.match_results WHERE match_team_id IN ({assignment_ids})",
            f"DELETE FROM arenaai.notifications WHERE match_id IN ({TOURNAMENT_MATCH_IDS})",
            f"DELETE FROM arenaai.match_teams WHERE match_id IN ({TOURNAMENT_MATCH_IDS})",
            "DELETE FROM arenaai.round_teams WHERE tournament_id = :id",
            "DELETE FROM arenaai.bookings WHERE tournament_id = :id",
            "DELETE FROM arenaai.ai_agent_logs WHERE tournament_id = :id",
        ):
            db.execute(text(statement), parameters)

    # ==================================================
    # DELETE ROOM CREDENTIALS
    # ==================================================

    db.execute(

        text(f"""

            DELETE FROM arenaai.room_credentials

            WHERE match_id IN (

                {TOURNAMENT_MATCH_IDS}

            )

        """),

        parameters

    )


    # ==================================================
    # DELETE MATCHES
    # ==================================================

    db.execute(

        text(f"""

            DELETE FROM arenaai.matches

            WHERE round_id IN (

                {TOURNAMENT_ROUND_IDS}

            )

        """),

        parameters

    )


    # ==================================================
    # DELETE GROUPS
    # ==================================================

    db.execute(

        text(f"""

            DELETE FROM arenaai.groups

            WHERE round_id IN (

                {TOURNAMENT_ROUND_IDS}

            )

        """),

        parameters

    )


    # ==================================================
    # DELETE ROUNDS
    # ==================================================

    db.execute(

        text("""

            DELETE FROM arenaai.rounds

            WHERE tournament_id = :id

        """),

        parameters

    )


    # ==================================================
    # DELETE SLOTS
    # ==================================================

    db.execute(

        text("""

            DELETE FROM arenaai.slots

            WHERE tournament_id = :id

        """),

        parameters

    )


    # ==================================================
    # DELETE TOURNAMENT RULES
    # ==================================================

    db.execute(

        text("""

            DELETE FROM arenaai.tournament_rules

            WHERE tournament_id = :id

        """),

        parameters

    )


    # ==================================================
    # DELETE TOURNAMENT
    # ==================================================

    deleted_id = db.scalar(

        text("""

            DELETE FROM arenaai.tournaments

            WHERE tournament_id = :id

            AND organizer_id = :admin_id

            RETURNING tournament_id

        """),

        parameters

    )


    if deleted_id is None:

        raise HTTPException(

            status_code=409,

            detail="Unable to delete tournament."

        )


    return {

        "success": True,

        "id": deleted_id,

        "name": tournament["tournament_name"],

        "message": "Tournament deleted successfully."

    }


# ======================================================
# CANCEL TOURNAMENT
# ======================================================

def cancel_tournament(

    db: Session,

    tournament_id: int,

    admin_id: int

):

    parameters = {

        "id": tournament_id,

        "admin_id": admin_id

    }


    # ==================================================
    # VERIFY OWNERSHIP AND LOCK TOURNAMENT
    # ==================================================

    tournament = lock_tournament(

        db=db,

        tournament_id=tournament_id,

        admin_id=admin_id

    )


    if tournament["status"] == "completed":

        raise HTTPException(

            status_code=409,

            detail="Completed tournaments cannot be cancelled."

        )


    if tournament["status"] == "cancelled":

        raise HTTPException(

            status_code=409,

            detail="Tournament is already cancelled."

        )


    if tournament["status"] not in (

        "draft",

        "open",

        "closed",

        "ongoing"

    ):

        raise HTTPException(

            status_code=409,

            detail="Tournament cannot be cancelled."

        )


    # ==================================================
    # STOP PENDING NOTIFICATIONS
    # ==================================================

    db.execute(

        text(f"""

            UPDATE arenaai.notifications

            SET delivery_status = 'cancelled'

            WHERE match_id IN (

                {TOURNAMENT_MATCH_IDS}

            )

            AND delivery_status IN (

                'queued',

                'failed'

            )

            AND notification_type IN (

                'room_credentials',

                'match_reminder',

                'booking_confirmation',

                'schedule_change'

            )

        """),

        parameters

    )


    # ==================================================
    # UNPUBLISH ROOM CREDENTIALS
    # ==================================================

    db.execute(

        text(f"""

            UPDATE arenaai.room_credentials

            SET

                is_published = FALSE,

                published_at = NULL

            WHERE match_id IN (

                {TOURNAMENT_MATCH_IDS}

            )

            AND is_published = TRUE

        """),

        parameters

    )


    # ==================================================
    # CANCEL UNFINISHED MATCHES
    # ==================================================

    cancelled_matches = db.execute(

        text(f"""

            UPDATE arenaai.matches

            SET status = 'cancelled'

            WHERE round_id IN (

                {TOURNAMENT_ROUND_IDS}

            )

            AND status IN (

                'scheduled',

                'ongoing'

            )

        """),

        parameters

    )


    # ==================================================
    # CANCEL UNFINISHED ROUNDS
    # ==================================================

    db.execute(

        text("""

            UPDATE arenaai.rounds

            SET status = 'cancelled'

            WHERE tournament_id = :id

            AND status IN (

                'scheduled',

                'ongoing'

            )

        """),

        parameters

    )


    # ==================================================
    # CANCEL CONFIRMED BOOKINGS
    # ==================================================

    cancelled_bookings = db.execute(

        text("""

            UPDATE arenaai.bookings

            SET

                booking_status = 'cancelled',

                cancelled_at = clock_timestamp()

            WHERE tournament_id = :id

            AND booking_status = 'confirmed'

        """),

        parameters

    )


    # ==================================================
    # CANCEL TOURNAMENT
    # ==================================================

    db.execute(

        text("""

            UPDATE arenaai.tournaments

            SET status = 'cancelled'

            WHERE tournament_id = :id

            AND organizer_id = :admin_id

        """),

        parameters

    )


    return {

        "success": True,

        "id": tournament_id,

        "name": tournament["tournament_name"],

        "status": "cancelled",

        "cancelled_bookings": cancelled_bookings.rowcount,

        "cancelled_matches": cancelled_matches.rowcount,

        "message": "Tournament cancelled successfully."

    }