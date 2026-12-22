from io import BytesIO
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    Header,
    Form,
    File,
    UploadFile
)

from PIL import Image, UnidentifiedImageError

from pydantic import BaseModel, Field, PositiveInt

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

from app.services.auth_service import (
    require_admin,
    require_player
)

from app.utils.security import verify_csrf


# ======================================================
# ROUTER CONFIGURATION
# ======================================================

router = APIRouter(
    prefix="/api/v1",
    tags=["Disputes"]
)


# ======================================================
# SCREENSHOT SETTINGS
# ======================================================

MAX_IMAGE_SIZE = 5 * 1024 * 1024

MAX_IMAGE_PIXELS = 16000000


# ======================================================
# ADMIN DECISION SCHEMA
# ======================================================

class DisputeDecision(BaseModel):

    status: Literal[
        "under_review",
        "resolved",
        "rejected"
    ] = "resolved"

    resolution: str = Field(
        default="",
        max_length=4000
    )


# ======================================================
# COMMON DATABASE JOINS
# ======================================================

MATCH_JOINS = """

    FROM arenaai.match_teams mt

    JOIN arenaai.teams t
        ON t.team_id = mt.team_id

    JOIN arenaai.matches m
        ON m.match_id = mt.match_id

    JOIN arenaai.groups g
        ON g.group_id = mt.group_id

    JOIN arenaai.rounds r
        ON r.round_id = mt.round_id

    JOIN arenaai.tournaments e
        ON e.tournament_id = r.tournament_id

"""


# ======================================================
# PLAYER MATCH ELIGIBILITY
# ======================================================

PLAYER_ELIGIBILITY = """

    JOIN arenaai.round_teams rt
        ON rt.round_id = mt.round_id
        AND rt.team_id = t.team_id

    JOIN arenaai.bookings b
        ON b.booking_id = rt.booking_id

    WHERE b.booking_status = 'confirmed'

    AND (

        t.captain_id = :uid

        OR EXISTS (

            SELECT 1

            FROM arenaai.team_members tm

            WHERE tm.team_id = t.team_id

            AND tm.user_id = :uid

        )

    )

"""


# ======================================================
# VALIDATE AND PROCESS SCREENSHOT
# ======================================================

def process_screenshot(
    evidence: UploadFile | None
):

    if evidence is None or not evidence.filename:

        return None

    content = evidence.file.read(
        MAX_IMAGE_SIZE + 1
    )

    if len(content) > MAX_IMAGE_SIZE:

        raise HTTPException(
            status_code=413,
            detail="Screenshot must be smaller than 5 MB."
        )

    try:

        with Image.open(BytesIO(content)) as image:

            if image.format not in (
                "PNG",
                "JPEG",
                "WEBP"
            ):

                raise HTTPException(
                    status_code=400,
                    detail="Only PNG, JPEG and WebP are allowed."
                )

            if image.width * image.height > MAX_IMAGE_PIXELS:

                raise HTTPException(
                    status_code=400,
                    detail="Screenshot dimensions are too large."
                )

            image.load()

            # Convert to a standard JPEG image

            clean_image = image.convert("RGB")

            output = BytesIO()

            clean_image.save(
                output,
                format="JPEG",
                quality=92
            )

            result = output.getvalue()

            if len(result) > MAX_IMAGE_SIZE:

                raise HTTPException(
                    status_code=413,
                    detail="Processed screenshot exceeds 5 MB."
                )

            return result

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError
    ) as exc:

        raise HTTPException(
            status_code=400,
            detail="Invalid or corrupted screenshot."
        ) from exc


# ======================================================
# GET PLAYER'S AVAILABLE DISPUTE MATCHES
# ======================================================

@router.get("/me/disputes/matches")
def get_dispute_matches(

    response: Response,

    player=Depends(require_player),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    query = text(

        """

        SELECT

            mt.match_team_id AS assignment_id,

            e.tournament_id,

            e.tournament_name,

            t.team_name,

            r.round_name,

            g.group_name,

            m.match_id,

            m.match_number,

            m.map_name,

            m.scheduled_at,

            m.status

        """

        + MATCH_JOINS

        + PLAYER_ELIGIBILITY

        + """

        ORDER BY

            m.scheduled_at DESC,

            mt.match_team_id

        """

    )

    matches = db.execute(

        query,

        {
            "uid": player.user_id
        }

    ).mappings().all()

    return [
        dict(match)
        for match in matches
    ]


# ======================================================
# SUBMIT A NEW DISPUTE
# ======================================================

@router.post(
    "/me/disputes",
    status_code=201
)
def create_dispute(

    request: Request,

    assignment_id: PositiveInt = Form(...),

    subject: str = Form(
        ...,
        max_length=150
    ),

    description: str = Form(
        ...,
        max_length=4000
    ),

    evidence: UploadFile | None = File(None),

    csrf_token: str = Header(
        ...,
        alias="X-CSRF-Token"
    ),

    player=Depends(require_player),

    db: Session = Depends(get_db)

):

    verify_csrf(
        request,
        csrf_token
    )

    subject = subject.strip()

    description = description.strip()

    if not subject or not description:

        raise HTTPException(
            status_code=422,
            detail="Subject and description are required."
        )

    # Validate optional screenshot

    image = process_screenshot(evidence)

    try:

        # Insert only if the player belongs
        # to the assigned squad

        query = text(

            """

            INSERT INTO arenaai.disputes (

                match_team_id,

                raised_by,

                subject,

                description,

                evidence_image

            )

            SELECT

                mt.match_team_id,

                :uid,

                :subject,

                :description,

                :image

            """

            + MATCH_JOINS

            + PLAYER_ELIGIBILITY

            + """

            AND mt.match_team_id = :assignment

            RETURNING dispute_id

            """

        )

        dispute_id = db.scalar(

            query,

            {
                "uid": player.user_id,
                "assignment": assignment_id,
                "subject": subject,
                "description": description,
                "image": image
            }

        )

        if dispute_id is None:

            raise HTTPException(
                status_code=403,
                detail="You cannot raise a dispute for this match."
            )

        db.commit()

        return {

            "success": True,

            "id": dispute_id,

            "message": "Dispute submitted successfully."

        }

    except Exception:

        db.rollback()

        raise


# ======================================================
# COMMON DISPUTE INFORMATION
# ======================================================

DISPUTE_QUERY = """

    SELECT

        d.dispute_id AS id,

        d.subject,

        d.description,

        d.status,

        d.admin_resolution AS resolution,

        d.created_at,

        d.evidence_image IS NOT NULL AS has_image,

        e.tournament_name,

        t.team_name,

        r.round_name,

        g.group_name,

        m.match_number,

        m.map_name,

        mt.lobby_slot,

        mt.attendance_status,

        s.placement,

        s.total_kills,

        s.total_points

""" + MATCH_JOINS + """

    JOIN arenaai.disputes d
        ON d.match_team_id = mt.match_team_id

    LEFT JOIN arenaai.match_results s
        ON s.match_team_id = mt.match_team_id
        AND s.verification_status = 'verified'

"""


# ======================================================
# GET PLAYER'S OWN DISPUTES
# ======================================================

@router.get("/me/disputes")
def get_my_disputes(

    response: Response,

    player=Depends(require_player),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    rows = db.execute(

        text(

            DISPUTE_QUERY + """

            WHERE d.raised_by = :uid

            ORDER BY d.created_at DESC

            """

        ),

        {
            "uid": player.user_id
        }

    ).mappings().all()

    return [
        dict(row)
        for row in rows
    ]


# ======================================================
# ADMIN DISPUTE QUEUE
# ======================================================

@router.get("/disputes")
def get_admin_disputes(

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    rows = db.execute(

        text(

            DISPUTE_QUERY + """

            WHERE e.organizer_id = :uid

            ORDER BY

                CASE d.status

                    WHEN 'open' THEN 1

                    WHEN 'under_review' THEN 2

                    ELSE 3

                END,

                d.created_at DESC

            """

        ),

        {
            "uid": admin.user_id
        }

    ).mappings().all()

    return [
        dict(row)
        for row in rows
    ]


# ======================================================
# ADMIN GET SINGLE DISPUTE
# ======================================================

@router.get("/disputes/{dispute_id}")
def get_dispute_details(

    dispute_id: PositiveInt,

    response: Response,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    response.headers["Cache-Control"] = "no-store"

    dispute = db.execute(

        text(

            DISPUTE_QUERY + """

            WHERE d.dispute_id = :id

            AND e.organizer_id = :uid

            """

        ),

        {
            "id": dispute_id,
            "uid": admin.user_id
        }

    ).mappings().first()

    if dispute is None:

        raise HTTPException(
            status_code=404,
            detail="Dispute not found."
        )

    return dict(dispute)


# ======================================================
# ADMIN VIEW PRIVATE SCREENSHOT
# ======================================================

@router.get("/disputes/{dispute_id}/evidence")
def get_dispute_screenshot(

    dispute_id: PositiveInt,

    admin=Depends(require_admin),

    db: Session = Depends(get_db)

):

    image = db.scalar(

        text(

            """

            SELECT d.evidence_image

            """

            + MATCH_JOINS

            + """

            JOIN arenaai.disputes d

                ON d.match_team_id = mt.match_team_id

            WHERE d.dispute_id = :id

            AND e.organizer_id = :uid

            """

        ),

        {
            "id": dispute_id,
            "uid": admin.user_id
        }

    )

    if image is None:

        raise HTTPException(
            status_code=404,
            detail="Screenshot not found."
        )

    return Response(

        content=bytes(image),

        media_type="image/jpeg",

        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff"
        }

    )


# ======================================================
# ADMIN UPDATE DISPUTE STATUS
# ======================================================

@router.post("/disputes/{dispute_id}/resolve")
def resolve_dispute(

    dispute_id: PositiveInt,

    request: Request,

    data: DisputeDecision,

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

    resolution = data.resolution.strip()

    if (
        data.status in ("resolved", "rejected")
        and not resolution
    ):

        raise HTTPException(
            status_code=422,
            detail="Enter a resolution or rejection reason."
        )

    try:

        updated_id = db.scalar(

            text("""

                UPDATE arenaai.disputes d

                SET

                    status = :state,

                    admin_resolution = :note,

                    resolved_by = CASE

                        WHEN :state = 'under_review'

                            THEN NULL

                        ELSE CAST(:uid AS bigint)

                    END,

                    resolved_at = CASE

                        WHEN :state = 'under_review'

                            THEN NULL

                        ELSE NOW()

                    END

                FROM arenaai.match_teams mt

                JOIN arenaai.rounds r

                    ON r.round_id = mt.round_id

                JOIN arenaai.tournaments e

                    ON e.tournament_id = r.tournament_id

                WHERE d.match_team_id = mt.match_team_id

                AND e.organizer_id = :uid

                AND d.dispute_id = :id

                AND d.status IN ('open', 'under_review')

                AND d.status <> :state

                RETURNING d.dispute_id

            """),

            {

                "id": dispute_id,

                "uid": admin.user_id,

                "state": data.status,

                "note": resolution or None

            }

        )

        if updated_id is None:

            raise HTTPException(
                status_code=409,
                detail=(
                    "Dispute unavailable, already updated "
                    "or previously closed."
                )
            )

        db.commit()

        return {

            "success": True,

            "id": updated_id,

            "status": data.status,

            "message": "Dispute updated successfully."

        }

    except Exception:

        db.rollback()

        raise