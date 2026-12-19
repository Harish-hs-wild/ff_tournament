from fastapi import HTTPException

from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError


# ======================================================
# AUTOMATIC GROUP AND MATCH ASSIGNMENT
# ======================================================

def assign_team_to_first_round(
    db: Session,
    booking_id: int
):

    try:

        # ==============================================
        # GET CONFIRMED BOOKING AND FIRST ROUND
        # ==============================================

        booking = db.execute(

            text("""

                SELECT
                    b.team_id,
                    b.tournament_id,
                    s.slot_number,
                    t.max_teams,
                    r.round_id

                FROM arenaai.bookings b

                JOIN arenaai.slots s
                    ON s.slot_id = b.slot_id

                JOIN arenaai.tournaments t
                    ON t.tournament_id = b.tournament_id

                JOIN arenaai.rounds r
                    ON r.tournament_id = t.tournament_id

                WHERE b.booking_id = :bid

                    AND b.booking_status = 'confirmed'

                    AND r.round_number = 1

                    AND r.status = 'scheduled'

                    AND t.status = 'open'

                    AND s.is_enabled

                    AND statement_timestamp() < t.start_at

                FOR UPDATE OF b, r

            """),

            {
                "bid": booking_id
            }

        ).mappings().first()


        if not booking:

            raise HTTPException(
                status_code=409,
                detail="Booking or scheduled first round unavailable."
            )


        team_id = booking["team_id"]

        tournament_id = booking["tournament_id"]

        slot_number = booking["slot_number"]

        round_id = booking["round_id"]


        # ==============================================
        # FETCH ALL GROUPS
        # ==============================================

        groups = db.execute(

            text("""

                SELECT
                    group_id,
                    group_name,
                    max_teams

                FROM arenaai.groups

                WHERE round_id = :rid

                ORDER BY group_id

                FOR UPDATE

            """),

            {
                "rid": round_id
            }

        ).mappings().all()


        if not groups:

            raise HTTPException(
                status_code=409,
                detail="No groups configured for this round."
            )


        # ==============================================
        # VALIDATE GROUP CAPACITY
        # ==============================================

        total_capacity = sum(

            group["max_teams"]

            for group in groups

        )


        if total_capacity != booking["max_teams"]:

            raise HTTPException(
                status_code=409,
                detail="Group capacity does not match tournament capacity."
            )


        # ==============================================
        # AUTOMATIC GROUP CALCULATION
        # ==============================================

        selected_group = None

        lobby_slot = None

        previous_capacity = 0


        for group in groups:

            current_capacity = (

                previous_capacity
                + group["max_teams"]

            )


            if previous_capacity < slot_number <= current_capacity:

                selected_group = group

                lobby_slot = slot_number - previous_capacity

                break


            previous_capacity = current_capacity


        if selected_group is None:

            raise HTTPException(
                status_code=409,
                detail="Unable to assign a group for this slot."
            )


        group_id = selected_group["group_id"]

        group_name = selected_group["group_name"]


        # ==============================================
        # FETCH GROUP MATCHES
        # ==============================================

        matches = db.execute(

            text("""

                SELECT
                    match_id,
                    status,

                    scheduled_at > statement_timestamp()
                        AS future

                FROM arenaai.matches

                WHERE group_id = :gid

                    AND status <> 'cancelled'

                ORDER BY match_number

                FOR UPDATE

            """),

            {
                "gid": group_id
            }

        ).mappings().all()


        if not matches:

            raise HTTPException(
                status_code=409,
                detail="No matches configured for this group."
            )


        # Prevent assignment to started matches

        if any(

            match["status"] != "scheduled"
            or not match["future"]

            for match in matches

        ):

            raise HTTPException(
                status_code=409,
                detail="Group matches have already started or finished."
            )


        # ==============================================
        # ASSIGN TEAM TO ROUND AND GROUP
        # ==============================================

        db.execute(

            text("""

                INSERT INTO arenaai.round_teams (

                    round_id,
                    tournament_id,
                    group_id,
                    team_id,
                    booking_id

                )

                VALUES (

                    :rid,
                    :tid,
                    :gid,
                    :team,
                    :bid

                )

            """),

            {
                "rid": round_id,
                "tid": tournament_id,
                "gid": group_id,
                "team": team_id,
                "bid": booking_id
            }

        )


        # ==============================================
        # ASSIGN TEAM TO ALL GROUP MATCHES
        # ==============================================

        match_assignments = [

            {
                "mid": match["match_id"],
                "rid": round_id,
                "gid": group_id,
                "team": team_id,
                "seat": lobby_slot
            }

            for match in matches

        ]


        db.execute(

            text("""

                INSERT INTO arenaai.match_teams (

                    match_id,
                    round_id,
                    group_id,
                    team_id,
                    lobby_slot

                )

                VALUES (

                    :mid,
                    :rid,
                    :gid,
                    :team,
                    :seat

                )

            """),

            match_assignments

        )


        # ==============================================
        # RETURN ASSIGNMENT DETAILS
        # ==============================================

        return {

            "round_id": round_id,

            "group_id": group_id,

            "group_name": group_name,

            "lobby_slot": lobby_slot,

            "total_matches": len(matches)

        }


    except IntegrityError as exc:

        raise HTTPException(

            status_code=409,

            detail="Team or lobby slot already assigned."

        ) from exc