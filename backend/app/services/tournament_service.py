from datetime import datetime, timezone
from math import ceil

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
    admin: User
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