import logging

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
    PositiveInt,
    field_validator
)

from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from cryptography.fernet import (
    Fernet,
    InvalidToken
)

from app.database import get_db

from app.config import ROOM_ENCRYPTION_KEY

from app.services.auth_service import (
    get_current_user,
    require_admin
)

from app.utils.security import verify_csrf


logger = logging.getLogger(__name__)


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(
    prefix="/api/v1",
    tags=["Room Management"]
)


# ======================================================
# ENCRYPTION CONFIGURATION
# ======================================================

cipher = Fernet(
    ROOM_ENCRYPTION_KEY.encode()
)


# ======================================================
# ENCRYPT ROOM PASSWORD
# ======================================================

def encrypt_password(password: str) -> str:

    return cipher.encrypt(
        password.encode()
    ).decode()


# ======================================================
# DECRYPT ROOM PASSWORD
# ======================================================

def decrypt_password(encrypted_password: str) -> str:

    try:

        return cipher.decrypt(
            encrypted_password.encode()
        ).decode()

    except InvalidToken as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve room credentials."
        ) from exc


# ======================================================
# PLAYER AUTHORIZATION
# ======================================================

def require_room_player(
    user=Depends(get_current_user)
):

    if not user:

        raise HTTPException(
            status_code=401,
            detail="Please sign in first."
        )

    if user.role != "player" or not user.is_active:

        raise HTTPException(
            status_code=403,
            detail="Active player account required."
        )

    return user


# ======================================================
# ROOM INPUT VALIDATION
# ======================================================

class RoomInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    room_id: str = Field(
        min_length=1,
        max_length=50
    )

    password: str = Field(
        min_length=1,
        max_length=100,
        repr=False
    )

    notify: bool = True


    @field_validator("room_id")
    @classmethod
    def validate_room_id(cls, value):

        value = value.strip()

        if not value:

            raise ValueError(
                "Enter a valid room ID."
            )

        return value


    @field_validator("password")
    @classmethod
    def validate_password(cls, value):

        if not value.strip():

            raise ValueError(
                "Enter a valid room password."
            )

        return value


# ======================================================
# COMMON ELIGIBILITY QUERY
# ======================================================

ELIGIBLE = """

    FROM arenaai.match_teams mt

    JOIN arenaai.matches m

        ON m.match_id = mt.match_id

    JOIN arenaai.groups g

        ON g.group_id = mt.group_id

    JOIN arenaai.rounds r

        ON r.round_id = mt.round_id

    JOIN arenaai.tournaments t

        ON t.tournament_id = r.tournament_id

    JOIN arenaai.round_teams rt

        ON rt.round_id = mt.round_id

        AND rt.group_id = mt.group_id

        AND rt.team_id = mt.team_id

    JOIN arenaai.bookings b

        ON b.booking_id = rt.booking_id

    JOIN arenaai.teams s

        ON s.team_id = mt.team_id

    LEFT JOIN arenaai.room_credentials c

        ON c.match_id = m.match_id

    WHERE b.booking_status = 'confirmed'

    AND rt.qualification_status = 'qualified'

    AND mt.attendance_status IN (
        'expected',
        'present'
    )

    AND m.status IN (
        'scheduled',
        'ongoing'
    )

    AND r.status IN (
        'scheduled',
        'ongoing'
    )

    AND t.status IN (
        'open',
        'closed',
        'ongoing'
    )

"""


# ======================================================
# VERIFY PLAYER MEMBERSHIP
# ======================================================

PLAYER_ACCESS = """

    AND (

        s.captain_id = :player_id

        OR EXISTS (

            SELECT 1

            FROM arenaai.team_members p

            WHERE p.team_id = s.team_id

            AND p.user_id = :player_id

        )

    )

"""


# ======================================================
# VERIFY ADMIN MATCH OWNERSHIP
# ======================================================

def get_owned_match(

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

            g.group_name,

            r.round_name,

            r.status AS round_status,

            t.tournament_id,

            t.tournament_name,

            t.status AS tournament_status

        FROM arenaai.matches m

        JOIN arenaai.groups g

            ON g.group_id = m.group_id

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
            detail="Match not found."
        )


    return dict(match)


# ======================================================
# ADMIN GET ROOM DETAILS
# ======================================================

@router.get("/matches/{match_id}/room")
def get_room_details(

    match_id: PositiveInt,

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    try:

        match = get_owned_match(

            db=db,

            match_id=match_id,

            admin_id=admin.user_id

        )


        # Get room publication information

        room = db.execute(

            text("""

                SELECT

                    room_code AS room_id,

                    is_published,

                    published_at,

                    version

                FROM arenaai.room_credentials

                WHERE match_id = :match_id

            """),

            {
                "match_id": match_id
            }

        ).mappings().first()


        # Get eligible recipients

        recipients = db.execute(

            text(f"""

                WITH eligible AS (

                    SELECT

                        s.team_id,

                        s.team_name,

                        c.version

                    {ELIGIBLE}

                    AND m.match_id = :match_id

                )

                SELECT

                    e.team_name,

                    p.email,

                    COALESCE(

                        n.delivery_status,

                        'not_queued'

                    ) AS delivery_status,

                    COALESCE(

                        n.sent_at,

                        n.created_at

                    ) AS updated_at

                FROM eligible e

                JOIN arenaai.team_members p

                    ON p.team_id = e.team_id

                LEFT JOIN arenaai.notifications n

                    ON n.match_id = :match_id

                    AND n.credential_version = e.version

                    AND n.notification_type =
                        'room_credentials'

                    AND LOWER(n.recipient_email) =
                        LOWER(p.email)

                ORDER BY

                    e.team_name,

                    p.member_number

            """),

            {
                "match_id": match_id
            }

        ).mappings().all()


        return {

            "match": match,

            "room": dict(room) if room else None,

            "recipients": [

                dict(row) for row in recipients

            ]

        }


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(
            "Room retrieval error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to load room details."
        ) from exc


# ======================================================
# ADMIN PUBLISH OR UPDATE ROOM
# ======================================================

@router.put("/matches/{match_id}/room")
def publish_room(

    match_id: PositiveInt,

    data: RoomInput,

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

        # Verify tournament ownership

        match = get_owned_match(

            db=db,

            match_id=match_id,

            admin_id=admin.user_id,

            lock=True

        )


        # Validate tournament and match status

        if (

            match["status"] not in (
                "scheduled",
                "ongoing"
            )

            or match["round_status"] not in (
                "scheduled",
                "ongoing"
            )

            or match["tournament_status"] not in (
                "open",
                "closed",
                "ongoing"
            )

        ):

            raise HTTPException(
                status_code=409,
                detail="Room publication is unavailable."
            )


        # Check eligible squads

        eligible_count = db.scalar(

            text(f"""

                SELECT COUNT(DISTINCT s.team_id)

                {ELIGIBLE}

                AND m.match_id = :match_id

            """),

            {
                "match_id": match_id
            }

        )


        if not eligible_count:

            raise HTTPException(
                status_code=409,
                detail="No eligible squads assigned to this match."
            )


        # Encrypt password before storing

        encrypted = encrypt_password(
            data.password
        )


        # Save or update room credentials

        version = db.scalar(

            text("""

                INSERT INTO arenaai.room_credentials AS existing (

                    match_id,

                    room_code,

                    encrypted_password,

                    created_by,

                    is_published,

                    published_at

                )

                VALUES (

                    :match_id,

                    :room_id,

                    :password,

                    :admin_id,

                    TRUE,

                    NOW()

                )

                ON CONFLICT (match_id)

                DO UPDATE SET

                    room_code = EXCLUDED.room_code,

                    encrypted_password =
                        EXCLUDED.encrypted_password,

                    created_by = EXCLUDED.created_by,

                    is_published = TRUE,

                    published_at = NOW(),

                    version = existing.version + 1

                RETURNING version

            """),

            {

                "match_id": match_id,

                "room_id": data.room_id,

                "password": encrypted,

                "admin_id": admin.user_id

            }

        )


        # Cancel outdated pending notifications

        db.execute(

            text("""

                UPDATE arenaai.notifications

                SET delivery_status = 'cancelled'

                WHERE match_id = :match_id

                AND notification_type = 'room_credentials'

                AND credential_version < :version

                AND delivery_status IN (
                    'queued',
                    'failed'
                )

            """),

            {

                "match_id": match_id,

                "version": version

            }

        )


        queued = 0


        # ==============================================
        # QUEUE EMAIL NOTIFICATIONS
        # ==============================================

        if data.notify:

            queued_rows = db.execute(

                text(f"""

                    WITH eligible AS (

                        SELECT

                            s.team_id,

                            c.version

                        {ELIGIBLE}

                        AND m.match_id = :match_id

                    )

                    INSERT INTO arenaai.notifications (

                        match_id,

                        recipient_email,

                        notification_type,

                        credential_version,

                        subject

                    )

                    SELECT

                        :match_id,

                        p.email,

                        'room_credentials',

                        e.version,

                        'ArenaAI - Match room published'

                    FROM eligible e

                    JOIN arenaai.team_members p

                        ON p.team_id = e.team_id

                    ON CONFLICT DO NOTHING

                    RETURNING notification_id

                """),

                {
                    "match_id": match_id
                }

            ).all()


            queued = len(queued_rows)


        # Save publication and notifications together

        db.commit()


        return {

            "success": True,

            "message": "Room published successfully.",

            "version": version,

            "eligible_squads": eligible_count,

            "emails_queued": queued

        }


    except HTTPException:

        db.rollback()

        raise


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(
            "Room publication error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to publish room."
        ) from exc


# ======================================================
# PLAYER GET ASSIGNED MATCHES
# ======================================================

@router.get("/me/room-credentials")
def player_rooms(

    response: Response,

    player=Depends(require_room_player),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    try:

        rows = db.execute(

            text(f"""

                SELECT

                    m.match_id,

                    t.tournament_name,

                    r.round_name,

                    g.group_name,

                    m.match_number AS number,

                    m.map_name AS map,

                    m.scheduled_at AS starts_at,

                    mt.lobby_slot AS slot,

                    COALESCE(

                        c.is_published,

                        FALSE

                    ) AS published

                {ELIGIBLE}

                {PLAYER_ACCESS}

                ORDER BY

                    m.scheduled_at,

                    m.match_id

            """),

            {
                "player_id": player.user_id
            }

        ).mappings().all()


        return [

            dict(row) for row in rows

        ]


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(
            "Player room query error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to load assigned matches."
        ) from exc


# ======================================================
# PLAYER REVEAL ROOM CREDENTIALS
# ======================================================

@router.get("/me/room-credentials/{match_id}")
def reveal_room(

    match_id: PositiveInt,

    response: Response,

    player=Depends(require_room_player),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"


    try:

        room = db.execute(

            text(f"""

                SELECT

                    c.room_code,

                    c.encrypted_password

                {ELIGIBLE}

                {PLAYER_ACCESS}

                AND m.match_id = :match_id

                AND c.is_published = TRUE

            """),

            {

                "match_id": match_id,

                "player_id": player.user_id

            }

        ).mappings().first()


        if room is None:

            raise HTTPException(
                status_code=404,
                detail="Room credentials unavailable."
            )


        return {

            "room_id": room["room_code"],

            "password": decrypt_password(
                room["encrypted_password"]
            )

        }


    except SQLAlchemyError as exc:

        db.rollback()

        logger.error(
            "Credential retrieval error: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve credentials."
        ) from exc