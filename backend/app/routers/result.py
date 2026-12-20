import logging

from datetime import datetime, timezone

from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Request,
    Response
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt
)

from sqlalchemy import text

from sqlalchemy.orm import Session

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError
)

from app.database import get_db

from app.services.auth_service import (
    require_admin,
    get_current_user
)

from app.utils.security import verify_csrf


# ======================================================
# LOGGER CONFIGURATION
# ======================================================

logger = logging.getLogger(__name__)


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(

    prefix="/api/v1",

    tags=["Match Results & Qualification"]

)


# ======================================================
# SCORING CONFIGURATION
# ======================================================

PLACEMENT_POINTS = {

    1: 12,
    2: 9,
    3: 8,
    4: 7,
    5: 6,
    6: 5,
    7: 4,
    8: 3,
    9: 2,
    10: 1,
    11: 0,
    12: 0

}


POINTS_PER_KILL = 1


# ======================================================
# TEAM RESULT INPUT VALIDATION
# ======================================================

class TeamResult(BaseModel):

    model_config = ConfigDict(

        extra="forbid",

        strict=True

    )


    match_team_id: PositiveInt


    attendance: Literal[

        "present",

        "absent",

        "disqualified"

    ]


    placement: PositiveInt | None = None


    kills: int = Field(

        ge=0,

        le=1000

    )


    penalty: int = Field(

        ge=0,

        le=10000

    )


# ======================================================
# MATCH RESULT INPUT VALIDATION
# ======================================================

class MatchResultInput(BaseModel):

    model_config = ConfigDict(

        extra="forbid"

    )


    results: list[TeamResult] = Field(

        min_length=1,

        max_length=100

    )


# ======================================================
# QUALIFICATION INPUT VALIDATION
# ======================================================

class QualificationInput(BaseModel):

    model_config = ConfigDict(

        extra="forbid"

    )


    selected_team_ids: list[PositiveInt] = Field(

        default_factory=list,

        max_length=1000

    )


# ======================================================
# CALCULATE TEAM POINTS
# ======================================================

def calculate_points(

    placement: int | None,

    kills: int,

    penalty: int,

    attendance: str

):

    if attendance != "present":

        return {

            "placement_points": 0,

            "kill_points": 0,

            "total_points": 0

        }


    placement_points = PLACEMENT_POINTS.get(

        placement,

        0

    )


    kill_points = kills * POINTS_PER_KILL


    total_points = (

        placement_points

        + kill_points

        - penalty

    )


    return {

        "placement_points": placement_points,

        "kill_points": kill_points,

        "total_points": total_points

    }


# ======================================================
# VERIFY ADMIN MATCH OWNERSHIP
# ======================================================

def get_admin_match(

    db: Session,

    match_id: int,

    admin_id: int,

    lock: bool = False

):

    query = """

        SELECT

            m.match_id,

            m.match_number,

            m.map_name,

            m.scheduled_at,

            m.status,

            g.group_id,

            g.group_name,

            g.max_teams,

            r.round_id,

            r.round_number,

            r.round_name,

            r.qualifying_teams,

            r.status AS round_status,

            t.tournament_id,

            t.tournament_name,

            t.status AS tournament_status

        FROM arenaai.matches m

        JOIN arenaai.groups g

            ON g.group_id = m.group_id

            AND g.round_id = m.round_id

        JOIN arenaai.rounds r

            ON r.round_id = m.round_id

        JOIN arenaai.tournaments t

            ON t.tournament_id = r.tournament_id

        WHERE m.match_id = :match_id

        AND t.organizer_id = :admin_id

    """


    if lock:

        query += " FOR UPDATE OF t, r, m"


    match = db.execute(

        text(query),

        {

            "match_id": match_id,

            "admin_id": admin_id

        }

    ).mappings().first()


    if match is None:

        raise HTTPException(

            status_code=404,

            detail="Match not found or access denied."

        )


    return dict(match)


# ======================================================
# FETCH ASSIGNED MATCH SQUADS
# ======================================================

def get_match_squads(

    db: Session,

    match_id: int,

    lock: bool = False

):

    query = """

        SELECT

            mt.match_team_id AS id,

            mt.team_id,

            mt.lobby_slot AS slot,

            s.team_name,

            mt.attendance_status AS attendance,

            rt.qualification_status,

            x.placement,

            x.total_kills AS kills,

            x.placement_points,

            x.kill_points,

            x.penalty_points AS penalty,

            x.total_points AS total,

            x.verification_status

        FROM arenaai.match_teams mt

        JOIN arenaai.teams s

            ON s.team_id = mt.team_id

        JOIN arenaai.round_teams rt

            ON rt.group_id = mt.group_id

            AND rt.team_id = mt.team_id

            AND rt.round_id = mt.round_id

        JOIN arenaai.bookings b

            ON b.booking_id = rt.booking_id

        LEFT JOIN arenaai.match_results x

            ON x.match_team_id = mt.match_team_id

        WHERE mt.match_id = :match_id

        AND b.booking_status = 'confirmed'

        AND rt.qualification_status <> 'withdrawn'

        ORDER BY mt.lobby_slot

    """


    if lock:

        query += " FOR UPDATE OF mt, b, rt"


    squads = db.execute(

        text(query),

        {
            "match_id": match_id
        }

    ).mappings().all()


    return [

        dict(squad)

        for squad in squads

    ]


# ======================================================
# AUTOMATIC ROUND QUALIFICATION SERVICE
# ======================================================

def process_round_qualification(

    db: Session,

    match_id: int,

    admin_id: int,

    selected_team_ids: list[int] | None = None

):

    if selected_team_ids is None:

        selected_team_ids = []


    # Execute PostgreSQL qualification function

    qualification = db.scalar(

        text("""

            SELECT arenaai.advance_round(

                :match_id,

                :admin_id,

                CAST(:selected AS BIGINT[])

            )

        """),

        {

            "match_id": match_id,

            "admin_id": admin_id,

            "selected": selected_team_ids

        }

    )


    if qualification is None:

        raise HTTPException(

            status_code=500,

            detail="Unable to calculate qualification."

        )


    # ==============================================
    # FETCH TIED SQUAD DETAILS
    # ==============================================

    if qualification["state"] == "tie":

        tied_squads = db.execute(

            text("""

                SELECT

                    team_id,

                    team_name

                FROM arenaai.teams

                WHERE team_id = ANY(

                    CAST(:team_ids AS BIGINT[])

                )

                ORDER BY team_name

            """),

            {

                "team_ids":

                    qualification["team_ids"]

            }

        ).mappings().all()


        qualification["squads"] = [

            dict(row)

            for row in tied_squads

        ]


    return qualification


# ======================================================
# GET MATCH RESULTS
# ======================================================

@router.get("/matches/{match_id}/results")
def get_results(

    match_id: PositiveInt,

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    try:

        # ==========================================
        # VERIFY ADMIN
        # ==========================================

        match = get_admin_match(

            db=db,

            match_id=match_id,

            admin_id=admin.user_id

        )


        # ==========================================
        # GET ASSIGNED SQUADS
        # ==========================================

        squads = get_match_squads(

            db=db,

            match_id=match_id

        )


        # ==========================================
        # CHECK PUBLICATION STATUS
        # ==========================================

        published = any(

            squad["verification_status"] == "verified"

            for squad in squads

        )


        # ==========================================
        # RETURN MATCH DETAILS
        # ==========================================

        return {

            "match": match,

            "squads": squads,

            "published": published,

            "scoring": {

                "placement_points":

                    PLACEMENT_POINTS,

                "points_per_kill":

                    POINTS_PER_KILL

            }

        }


    except SQLAlchemyError as exc:

        db.rollback()


        logger.error(

            "Result retrieval error: %s",

            type(exc).__name__

        )


        raise HTTPException(

            status_code=500,

            detail="Unable to load match results."

        ) from exc


# ======================================================
# PUBLISH VERIFIED RESULTS
# ======================================================

@router.put("/matches/{match_id}/results")
def publish_results(

    match_id: PositiveInt,

    request: Request,

    data: MatchResultInput,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    # ==============================================
    # VERIFY CSRF TOKEN
    # ==============================================

    verify_csrf(

        request,

        csrf_token

    )


    try:

        # ==========================================
        # VERIFY AND LOCK MATCH
        # ==========================================

        match = get_admin_match(

            db=db,

            match_id=match_id,

            admin_id=admin.user_id,

            lock=True

        )


        # ==========================================
        # CHECK COMPLETED MATCH
        # ==========================================

        if match["status"] == "completed":

            raise HTTPException(

                status_code=409,

                detail="Results already published."

            )


        # ==========================================
        # VALIDATE MATCH STATUS
        # ==========================================

        if (

            match["status"] == "cancelled"

            or match["round_status"] in (

                "cancelled",

                "completed"

            )

            or match["tournament_status"] not in (

                "open",

                "closed",

                "ongoing"

            )

        ):

            raise HTTPException(

                status_code=409,

                detail="Results cannot be published for this match."

            )


        # ==========================================
        # PREVENT FUTURE MATCH RESULTS
        # ==========================================

        if match["scheduled_at"] > datetime.now(
            timezone.utc
        ):

            raise HTTPException(

                status_code=409,

                detail="The scheduled match has not started yet."

            )


        # ==========================================
        # FETCH AND LOCK ASSIGNED SQUADS
        # ==========================================

        squads = get_match_squads(

            db=db,

            match_id=match_id,

            lock=True

        )


        if not squads:

            raise HTTPException(

                status_code=409,

                detail="No squads assigned to this match."

            )


        # ==========================================
        # PREVENT DUPLICATE PUBLICATION
        # ==========================================

        if any(

            squad["verification_status"] == "verified"

            for squad in squads

        ):

            raise HTTPException(

                status_code=409,

                detail="Verified results already exist."

            )


        # ==========================================
        # VALIDATE SUBMITTED TEAM IDS
        # ==========================================

        assigned_ids = {

            squad["id"]

            for squad in squads

        }


        submitted_ids = [

            result.match_team_id

            for result in data.results

        ]


        if (

            len(submitted_ids) != len(set(submitted_ids))

            or set(submitted_ids) != assigned_ids

        ):

            raise HTTPException(

                status_code=422,

                detail=(

                    "Submit exactly one result "

                    "for every assigned squad."

                )

            )


        # ==========================================
        # PREPARE SCORE CALCULATIONS
        # ==========================================

        placements = []

        prepared_results = []


        for result in data.results:

            # Present squad

            if result.attendance == "present":

                if result.placement is None:

                    raise HTTPException(

                        status_code=422,

                        detail=(

                            "Enter placement for "

                            "every present squad."

                        )

                    )


                if result.placement > match["max_teams"]:

                    raise HTTPException(

                        status_code=422,

                        detail="Placement exceeds group capacity."

                    )


                placements.append(

                    result.placement

                )


            # Absent or disqualified squad

            else:

                if (

                    result.placement is not None

                    or result.kills != 0

                    or result.penalty != 0

                ):

                    raise HTTPException(

                        status_code=422,

                        detail=(

                            "Absent or disqualified squads "

                            "must have zero scores."

                        )

                    )


            # Calculate placement and kill points

            points = calculate_points(

                placement=result.placement,

                kills=result.kills,

                penalty=result.penalty,

                attendance=result.attendance

            )


            prepared_results.append({

                "match_id": match_id,

                "match_team_id":

                    result.match_team_id,

                "attendance":

                    result.attendance,

                "placement":

                    result.placement,

                "kills":

                    result.kills,

                "placement_points":

                    points["placement_points"],

                "kill_points":

                    points["kill_points"],

                "penalty":

                    result.penalty,

                "admin_id":

                    admin.user_id

            })


        # ==========================================
        # VALIDATE PLACEMENT SEQUENCE
        # ==========================================

        if not placements:

            raise HTTPException(

                status_code=422,

                detail="At least one squad must participate."

            )


        expected_placements = list(

            range(

                1,

                len(placements) + 1

            )

        )


        if sorted(placements) != expected_placements:

            raise HTTPException(

                status_code=422,

                detail=(

                    "Placements must be unique "

                    "and consecutive starting from 1."

                )

            )


        # ==========================================
        # STORE MATCH RESULTS
        # ==========================================

        for result in prepared_results:

            # Update attendance

            db.execute(

                text("""

                    UPDATE arenaai.match_teams

                    SET attendance_status = :attendance

                    WHERE match_team_id = :match_team_id

                    AND match_id = :match_id

                """),

                result

            )


            # Insert verified scores

            saved_total = db.scalar(

                text("""

                    INSERT INTO arenaai.match_results AS x (

                        match_id,

                        match_team_id,

                        placement,

                        total_kills,

                        placement_points,

                        kill_points,

                        penalty_points,

                        verification_status,

                        verified_by,

                        verified_at

                    )

                    VALUES (

                        :match_id,

                        :match_team_id,

                        :placement,

                        :kills,

                        :placement_points,

                        :kill_points,

                        :penalty,

                        'verified',

                        :admin_id,

                        NOW()

                    )

                    ON CONFLICT (match_team_id)

                    DO UPDATE SET

                        placement =
                            EXCLUDED.placement,

                        total_kills =
                            EXCLUDED.total_kills,

                        placement_points =
                            EXCLUDED.placement_points,

                        kill_points =
                            EXCLUDED.kill_points,

                        penalty_points =
                            EXCLUDED.penalty_points,

                        verification_status =
                            'verified',

                        verified_by =
                            EXCLUDED.verified_by,

                        verified_at =
                            NOW(),

                        extraction_method =
                            'manual'

                    WHERE x.verification_status <> 'verified'

                    RETURNING total_points

                """),

                result

            )


            if saved_total is None:

                raise HTTPException(

                    status_code=409,

                    detail="Result already verified."

                )


        # ==========================================
        # MARK MATCH AS COMPLETED
        # ==========================================

        db.execute(

            text("""

                UPDATE arenaai.matches

                SET status = 'completed'

                WHERE match_id = :match_id

            """),

            {

                "match_id": match_id

            }

        )


        # ==========================================
        # AUTOMATIC ROUND QUALIFICATION
        # ==========================================

        qualification = process_round_qualification(

            db=db,

            match_id=match_id,

            admin_id=admin.user_id

        )


        # ==========================================
        # COMMIT COMPLETE TRANSACTION
        # ==========================================

        db.commit()


        # ==========================================
        # RETURN SUCCESS RESPONSE
        # ==========================================

        return {

            "success": True,

            "message": "Results published successfully.",

            "match_id": match_id,

            "total_squads": len(prepared_results),

            "qualification": qualification

        }


    except HTTPException:

        db.rollback()

        raise


    except IntegrityError as exc:

        db.rollback()


        logger.error(

            "Result integrity error: %s",

            type(exc).__name__

        )


        raise HTTPException(

            status_code=409,

            detail=(

                "Duplicate placement, result "

                "or conflicting assignment."

            )

        ) from exc


    except SQLAlchemyError as exc:

        db.rollback()


        logger.error(

            "Result publication error: %s | SQLSTATE=%s",

            type(exc).__name__,

            getattr(

                exc.orig,

                "sqlstate",

                None

            ) if hasattr(exc, "orig") else None

        )


        raise HTTPException(

            status_code=500,

            detail="Unable to publish match results."

        ) from exc


    except Exception:

        db.rollback()

        raise


# ======================================================
# MANUAL QUALIFICATION RETRY AND TIE RESOLUTION
# ======================================================

@router.post("/matches/{match_id}/qualify")
def qualify_round(

    match_id: PositiveInt,

    data: QualificationInput,

    request: Request,

    csrf_token: str = Header(

        ...,

        alias="X-CSRF-Token"

    ),

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    verify_csrf(

        request,

        csrf_token

    )


    try:

        # Verify match ownership

        match = get_admin_match(

            db=db,

            match_id=match_id,

            admin_id=admin.user_id,

            lock=True

        )


        if match["status"] != "completed":

            raise HTTPException(

                status_code=409,

                detail="Publish match results first."

            )


        # Validate duplicate selections

        if len(data.selected_team_ids) != len(

            set(data.selected_team_ids)

        ):

            raise HTTPException(

                status_code=422,

                detail="Duplicate squad selection."

            )


        # Process qualification

        qualification = process_round_qualification(

            db=db,

            match_id=match_id,

            admin_id=admin.user_id,

            selected_team_ids=data.selected_team_ids

        )


        db.commit()


        return {

            "success": True,

            "qualification": qualification

        }


    except HTTPException:

        db.rollback()

        raise


    except IntegrityError as exc:

        db.rollback()

        raise HTTPException(

            status_code=409,

            detail="Qualification conflicts with existing assignments."

        ) from exc


    except SQLAlchemyError as exc:

        db.rollback()


        logger.error(

            "Qualification database error: %s",

            type(exc).__name__

        )


        raise HTTPException(

            status_code=500,

            detail="Unable to process qualification."

        ) from exc


    except Exception:

        db.rollback()

        raise


# ======================================================
# ADMIN AND PLAYER LEADERBOARD
# ======================================================

@router.get("/rankings")
def get_rankings(

    response: Response,

    user=Depends(get_current_user),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    # ==============================================
    # AUTHENTICATION
    # ==============================================

    if not user:

        raise HTTPException(

            status_code=401,

            detail="Please sign in first."

        )


    if (

        not user.is_active

        or user.role not in (

            "admin",

            "player"

        )

    ):

        raise HTTPException(

            status_code=403,

            detail="Access denied."

        )


    try:

        # ==========================================
        # CALCULATE VERIFIED LEADERBOARD
        # ==========================================

        rows = db.execute(

            text("""

                WITH scores AS (

                    SELECT

                        t.tournament_id,

                        t.tournament_name,

                        r.round_id,

                        r.round_number,

                        r.round_name,

                        s.team_id,

                        s.team_name,

                        COUNT(x.placement) AS matches,

                        COUNT(*) FILTER (

                            WHERE x.placement = 1

                        ) AS wins,

                        SUM(x.total_kills) AS kills,

                        SUM(x.placement_points) AS points,

                        SUM(x.kill_points) AS kill_points,

                        SUM(x.penalty_points) AS penalties,

                        SUM(x.total_points) AS total

                    FROM arenaai.match_results x

                    JOIN arenaai.match_teams mt

                        ON mt.match_team_id =
                            x.match_team_id

                    JOIN arenaai.teams s

                        ON s.team_id =
                            mt.team_id

                    JOIN arenaai.rounds r

                        ON r.round_id =
                            mt.round_id

                    JOIN arenaai.tournaments t

                        ON t.tournament_id =
                            r.tournament_id

                    WHERE x.verification_status = 'verified'

                    AND (

                        t.organizer_id = :admin_id

                        OR EXISTS (

                            SELECT 1

                            FROM arenaai.bookings b

                            JOIN arenaai.teams a

                                ON a.team_id = b.team_id

                            WHERE b.tournament_id =
                                t.tournament_id

                            AND b.booking_status = 'confirmed'

                            AND (

                                a.captain_id = :player_id

                                OR EXISTS (

                                    SELECT 1

                                    FROM arenaai.team_members p

                                    WHERE p.team_id =
                                        a.team_id

                                    AND p.user_id =
                                        :player_id

                                )

                            )

                        )

                    )

                    GROUP BY

                        t.tournament_id,

                        t.tournament_name,

                        s.team_id,

                        s.team_name,

                        GROUPING SETS (

                            (),

                            (

                                r.round_id,

                                r.round_number,

                                r.round_name

                            )

                        )

                )

                SELECT

                    *,

                    RANK() OVER (

                        PARTITION BY

                            tournament_id,

                            round_id

                        ORDER BY

                            total DESC,

                            wins DESC,

                            kills DESC

                    ) AS position

                FROM scores

                ORDER BY

                    tournament_id DESC,

                    round_number NULLS FIRST,

                    position,

                    team_id

            """),

            {

                "admin_id": (

                    user.user_id

                    if user.role == "admin"

                    else None

                ),

                "player_id": (

                    user.user_id

                    if user.role == "player"

                    else None

                )

            }

        ).mappings().all()


        return [

            dict(row)

            for row in rows

        ]


    except SQLAlchemyError as exc:

        db.rollback()


        logger.error(

            "Leaderboard database error: %s",

            type(exc).__name__

        )


        raise HTTPException(

            status_code=500,

            detail="Unable to load leaderboard."

        ) from exc