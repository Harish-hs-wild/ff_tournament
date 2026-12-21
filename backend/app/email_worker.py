import argparse
import logging
import smtplib
import ssl
import time

from datetime import timedelta, timezone

from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate

from urllib.parse import urlsplit

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal

from app.config import (
    SMTP_HOST,
    SMTP_PORT,
    SMTP_EMAIL,
    SMTP_PASSWORD,
    APP_NAME,
    APP_BASE_URL,
    EMAIL_POLL_SECONDS,
    EMAIL_MAX_ATTEMPTS
)


# ======================================================
# LOGGER CONFIGURATION
# ======================================================

logger = logging.getLogger("arenaai.mail")


# ======================================================
# INDIAN STANDARD TIME
# ======================================================

IST = timezone(
    timedelta(hours=5, minutes=30)
)


# ======================================================
# EMAIL QUEUE CONDITIONS
# ======================================================

QUEUE = """

    FROM arenaai.notifications n

    WHERE n.notification_type = 'room_credentials'

    AND n.delivery_status IN (
        'queued',
        'failed'
    )

    AND n.retry_count < :limit

    AND n.next_attempt_at <= NOW()

    AND (

        CAST(:mid AS BIGINT) IS NULL

        OR n.match_id = :mid

    )

"""


# ======================================================
# FETCH MATCH AND TEAM DETAILS
# ======================================================

DETAILS = text("""

    SELECT

        t.tournament_name,

        r.round_name,

        g.group_name,

        m.match_number,

        m.map_name,

        m.scheduled_at,

        s.team_name,

        mt.lobby_slot,

        u.user_id IS NOT NULL AS linked

    FROM arenaai.matches m

    JOIN arenaai.rounds r

        ON r.round_id = m.round_id

    JOIN arenaai.tournaments t

        ON t.tournament_id = r.tournament_id

    JOIN arenaai.groups g

        ON g.group_id = m.group_id

    JOIN arenaai.room_credentials c

        ON c.match_id = m.match_id

    JOIN arenaai.match_teams mt

        ON mt.match_id = m.match_id

    JOIN arenaai.round_teams rt

        ON rt.round_id = mt.round_id

        AND rt.group_id = mt.group_id

        AND rt.team_id = mt.team_id

    JOIN arenaai.bookings b

        ON b.booking_id = rt.booking_id

    JOIN arenaai.teams s

        ON s.team_id = mt.team_id

    JOIN arenaai.team_members p

        ON p.team_id = s.team_id

    LEFT JOIN arenaai.users u

        ON u.user_id = p.user_id

        AND LOWER(u.email) = LOWER(p.email)

        AND u.is_active = TRUE

        AND u.role = 'player'

    WHERE m.match_id = :match_id

    AND LOWER(p.email) = LOWER(:recipient_email)

    AND c.is_published = TRUE

    AND c.version = :credential_version

    AND b.booking_status = 'confirmed'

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

    ORDER BY

        linked DESC,

        mt.lobby_slot

    LIMIT 1

""")


# ======================================================
# CREATE EMAIL MESSAGE
# ======================================================

def make_message(job, match):

    from html import escape


    # Validate recipient email

    recipient = Address(
        addr_spec=job["recipient_email"]
    )


    if not recipient.domain or not recipient.username:

        raise ValueError("Invalid recipient email.")


    # Create email

    message = EmailMessage()


    message["From"] = Address(

        display_name=APP_NAME,

        addr_spec=SMTP_EMAIL

    )


    message["To"] = recipient


    message["Date"] = formatdate(
        localtime=False
    )


    message["Subject"] = (

        f"{APP_NAME} | Your match room is ready"

    )


    message["Message-ID"] = (

        f"<arenaai.room.{job['notification_id']}."

        f"{job['credential_version']}@"

        f"{SMTP_EMAIL.split('@')[-1]}>"

    )


    # ==============================================
    # CONVERT MATCH TIME TO IST
    # ==============================================

    start = match["scheduled_at"].astimezone(IST)


    match_time = start.strftime(

        "%d %b %Y, %I:%M %p IST"

    )


    # ==============================================
    # PREPARE MATCH DETAILS
    # ==============================================

    tournament_name = escape(
        str(match["tournament_name"])
    )

    team_name = escape(
        str(match["team_name"])
    )

    round_name = escape(
        str(match["round_name"])
    )

    group_name = escape(
        str(match["group_name"])
    )

    map_name = escape(
        str(match["map_name"])
    )

    match_number = match["match_number"]

    lobby_slot = match["lobby_slot"]


    # ==============================================
    # PLAYER CREDENTIAL ACCESS
    # ==============================================

    credentials_url = ""

    action_html = ""


    action = (

        "Contact your squad captain for "
        "the room ID and password."

    )


    if match["linked"]:

        action = (

            "Sign in to ArenaAI and open "
            "Room credentials."

        )


        if APP_BASE_URL:

            credentials_url = (

                f"{APP_BASE_URL}/player-credentials.html"

                f"?match={job['match_id']}"

            )


            action_html = f"""

                <div style="
                    text-align:center;
                    margin:28px 0;
                ">

                    <a
                        href="{escape(credentials_url, quote=True)}"
                        style="
                            display:inline-block;
                            padding:14px 26px;
                            background:#166b63;
                            color:#ffffff;
                            text-decoration:none;
                            border-radius:8px;
                            font-size:15px;
                            font-weight:bold;
                        "
                    >

                        View room credentials

                    </a>

                </div>

            """


    # ==============================================
    # PLAIN TEXT EMAIL
    # ==============================================

    message.set_content(

        f"""
Hello Player,

Your match room has been published.

Tournament: {match["tournament_name"]}

Squad: {match["team_name"]}

Round: {match["round_name"]}

Group: {match["group_name"]}

Match: {match_number}

Map: {match["map_name"]}

Lobby slot: {lobby_slot}

Start time: {match_time}

{action}

{credentials_url}

Please join the room before the scheduled match time.

Regards,
{APP_NAME} Team
        """

    )


    # ==============================================
    # PROFESSIONAL HTML EMAIL TEMPLATE
    # ==============================================

    html = f"""

    <!DOCTYPE html>

    <html>

    <body style="
        margin:0;
        padding:30px 12px;
        background:#f3f5f7;
        font-family:Arial,sans-serif;
        color:#172536;
    ">

        <div style="
            max-width:600px;
            margin:0 auto;
            background:#ffffff;
            border:1px solid #e2e8ec;
            border-radius:14px;
            overflow:hidden;
        ">

            <!-- HEADER -->

            <div style="
                background:#166b63;
                padding:28px;
                color:white;
            ">

                <h1 style="
                    margin:0;
                    font-size:28px;
                    font-weight:bold;
                ">

                    {escape(APP_NAME)}

                </h1>

                <p style="
                    margin:8px 0 0;
                    font-size:14px;
                    color:#e1f4ef;
                ">

                    Free Fire Tournament Management

                </p>

            </div>


            <!-- EMAIL CONTENT -->

            <div style="padding:28px;">

                <h2 style="
                    margin-top:0;
                    font-size:23px;
                    color:#172536;
                ">

                    Your match room is ready!

                </h2>

                <p>Hello Player,</p>

                <p style="
                    font-size:15px;
                    line-height:1.7;
                ">

                    Your tournament organizer has published
                    room credentials for your upcoming match.

                </p>


                <!-- MATCH INFORMATION -->

                <table
                    cellpadding="0"
                    cellspacing="0"
                    style="
                        width:100%;
                        border-collapse:collapse;
                        border:1px solid #e5e7eb;
                        font-size:14px;
                    "
                >

                    <tr>

                        <td style="padding:14px;">
                            Tournament
                        </td>

                        <td style="padding:14px;">
                            <strong>{tournament_name}</strong>
                        </td>

                    </tr>


                    <tr style="background:#f5f7f8;">

                        <td style="padding:14px;">
                            Squad
                        </td>

                        <td style="padding:14px;">
                            <strong>{team_name}</strong>
                        </td>

                    </tr>


                    <tr>

                        <td style="padding:14px;">
                            Round
                        </td>

                        <td style="padding:14px;">
                            {round_name}
                        </td>

                    </tr>


                    <tr style="background:#f5f7f8;">

                        <td style="padding:14px;">
                            Group
                        </td>

                        <td style="padding:14px;">
                            {group_name}
                        </td>

                    </tr>


                    <tr>

                        <td style="padding:14px;">
                            Match
                        </td>

                        <td style="padding:14px;">
                            Match {match_number}
                        </td>

                    </tr>


                    <tr style="background:#f5f7f8;">

                        <td style="padding:14px;">
                            Map
                        </td>

                        <td style="padding:14px;">
                            {map_name}
                        </td>

                    </tr>


                    <tr>

                        <td style="padding:14px;">
                            Lobby slot
                        </td>

                        <td style="
                            padding:14px;
                            color:#166b63;
                            font-size:16px;
                            font-weight:bold;
                        ">

                            Slot {lobby_slot}

                        </td>

                    </tr>


                    <tr style="background:#f5f7f8;">

                        <td style="padding:14px;">
                            Match time
                        </td>

                        <td style="padding:14px;">
                            <strong>{match_time}</strong>
                        </td>

                    </tr>

                </table>


                <!-- ROOM ACCESS BUTTON -->

                {action_html}


                <!-- INSTRUCTIONS -->

                <div style="
                    margin-top:24px;
                    padding:18px;
                    background:#eaf6f3;
                    border-radius:8px;
                    color:#145a52;
                    line-height:1.6;
                ">

                    {escape(action)}

                </div>


                <h3 style="
                    margin-top:28px;
                    font-size:16px;
                ">

                    Match instructions

                </h3>


                <ul style="
                    font-size:14px;
                    line-height:1.8;
                    padding-left:20px;
                ">

                    <li>
                        Join before the scheduled match time.
                    </li>

                    <li>
                        Occupy your assigned lobby slot.
                    </li>

                    <li>
                        Do not share room credentials outside
                        your registered squad.
                    </li>

                    <li>
                        Follow the tournament rules.
                    </li>

                </ul>


                <p style="
                    line-height:1.6;
                    margin-top:24px;
                ">

                    Good luck, and play fair!

                </p>


                <p>

                    Regards,<br>

                    <strong>
                        {escape(APP_NAME)} Team
                    </strong>

                </p>

            </div>


            <!-- FOOTER -->

            <div style="
                background:#f5f7f8;
                border-top:1px solid #e5e7eb;
                padding:20px;
                text-align:center;
                font-size:12px;
                color:#64748b;
            ">

                © {escape(APP_NAME)}
                · Free Fire Tournament Management

                <br><br>

                This is an automated tournament notification.

            </div>

        </div>

    </body>

    </html>

    """


    message.add_alternative(

        html,

        subtype="html"

    )


    return message


# ======================================================
# SEND EMAIL USING GMAIL SMTP
# ======================================================

def send_email(job, match):

    message = make_message(job, match)


    smtp = smtplib.SMTP_SSL(

        SMTP_HOST,

        SMTP_PORT,

        timeout=20,

        context=ssl.create_default_context()

    )


    try:

        # Authenticate Gmail

        smtp.login(

            SMTP_EMAIL,

            SMTP_PASSWORD

        )


        # Send individual email

        smtp.send_message(

            message,

            from_addr=SMTP_EMAIL,

            to_addrs=[job["recipient_email"]]

        )


    finally:

        smtp.close()


# ======================================================
# PROCESS ONE EMAIL NOTIFICATION
# ======================================================

def process_one(params):

    with SessionLocal.begin() as db:

        # ==========================================
        # FETCH NEXT PENDING EMAIL
        # ==========================================

        job = db.execute(

            text(

                "SELECT n.* " + QUEUE + """

                    ORDER BY

                        n.next_attempt_at,

                        n.notification_id

                    LIMIT 1

                    FOR UPDATE OF n SKIP LOCKED

                """

            ),

            params

        ).mappings().first()


        # Nothing to process

        if job is None:

            return None


        notification_id = job["notification_id"]


        # ==========================================
        # VERIFY CURRENT ELIGIBILITY
        # ==========================================

        match = db.execute(

            DETAILS,

            dict(job)

        ).mappings().first()


        # ==========================================
        # CANCEL OUTDATED NOTIFICATIONS
        # ==========================================

        if match is None:

            db.execute(

                text("""

                    UPDATE arenaai.notifications

                    SET delivery_status = 'cancelled'

                    WHERE notification_id = :id

                """),

                {
                    "id": notification_id
                }

            )


            return notification_id, "cancelled"


        # ==========================================
        # SEND EMAIL
        # ==========================================

        try:

            send_email(job, match)


        except smtplib.SMTPAuthenticationError:

            # Stop worker for invalid Gmail credentials

            raise


        except (

            OSError,

            ValueError,

            smtplib.SMTPException

        ) as exc:

            # ======================================
            # CALCULATE RETRY DELAY
            # ======================================

            delay = min(

                3600,

                30 * 2 ** min(

                    job["retry_count"],

                    7

                )

            )


            # ======================================
            # MARK EMAIL AS FAILED
            # ======================================

            db.execute(

                text("""

                    UPDATE arenaai.notifications

                    SET

                        delivery_status = 'failed',

                        retry_count = retry_count + 1,

                        next_attempt_at =

                            clock_timestamp()

                            + :delay * INTERVAL '1 second'

                    WHERE notification_id = :id

                """),

                {

                    "id": notification_id,

                    "delay": delay

                }

            )


            return (

                notification_id,

                f"failed ({type(exc).__name__})"

            )


        # ==========================================
        # MARK EMAIL AS SENT
        # ==========================================

        db.execute(

            text("""

                UPDATE arenaai.notifications

                SET

                    delivery_status = 'sent',

                    sent_at = clock_timestamp()

                WHERE notification_id = :id

            """),

            {
                "id": notification_id
            }

        )


        return notification_id, "sent"


# ======================================================
# PREVIEW PENDING EMAILS
# ======================================================

def preview_emails(params):

    with SessionLocal() as db:

        rows = db.execute(

            text(

                "SELECT n.match_id, COUNT(*) AS due " +

                QUEUE +

                """

                    GROUP BY n.match_id

                    ORDER BY n.match_id

                """

            ),

            params

        ).all()


        print("=" * 50)

        print("ArenaAI pending email notifications")

        print("=" * 50)


        for row in rows:

            print(

                f"Match {row.match_id}: "

                f"{row.due} emails due"

            )


        if not rows:

            print("No notifications due.")


        print("=" * 50)

        print("Preview only. No emails sent.")


# ======================================================
# VALIDATE EMAIL CONFIGURATION
# ======================================================

def validate_configuration():

    if not SMTP_EMAIL:

        raise SystemExit(
            "SMTP_EMAIL is missing in backend/.env"
        )


    if not SMTP_PASSWORD:

        raise SystemExit(
            "SMTP_PASSWORD is missing in backend/.env"
        )


    if APP_BASE_URL:

        url = urlsplit(APP_BASE_URL)


        if (

            url.scheme != "https"

            or not url.hostname

            or url.username

            or url.password

            or url.query

            or url.fragment

        ):

            raise SystemExit(

                "Use a public HTTPS APP_BASE_URL "

                "or leave it empty."

            )


# ======================================================
# MAIN EMAIL WORKER
# ======================================================

def main():

    parser = argparse.ArgumentParser(

        description="ArenaAI Gmail notification worker"

    )


    parser.add_argument(

        "--send",

        action="store_true",

        help="Start sending queued emails"

    )


    parser.add_argument(

        "--match-id",

        type=int,

        help="Process notifications for one match only"

    )


    args = parser.parse_args()


    params = {

        "mid": args.match_id,

        "limit": EMAIL_MAX_ATTEMPTS

    }


    # Preview mode

    if not args.send:

        preview_emails(params)

        return


    # Check Gmail configuration

    validate_configuration()


    logger.info("ArenaAI email worker started")

    logger.info("Checking PostgreSQL notification queue")


    if args.match_id is not None:

        logger.info(

            "Processing match ID %s",

            args.match_id

        )


    # ==============================================
    # CONTINUOUS EMAIL PROCESSING
    # ==============================================

    while True:

        try:

            result = process_one(params)


            if result:

                notification_id, status = result


                logger.info(

                    "Notification %s: %s",

                    notification_id,

                    status

                )


            # Wait between emails and database checks

            time.sleep(

                1 if result else EMAIL_POLL_SECONDS

            )


        except smtplib.SMTPAuthenticationError:

            raise SystemExit(

                "Gmail authentication failed. "

                "Check SMTP_EMAIL and SMTP_PASSWORD."

            )


        except SQLAlchemyError as exc:

            logger.error(

                "Database error: %s",

                type(exc).__name__

            )


            time.sleep(EMAIL_POLL_SECONDS)


# ======================================================
# START WORKER
# ======================================================

if __name__ == "__main__":

    logging.basicConfig(

        level=logging.INFO,

        format="%(asctime)s | %(levelname)s | %(message)s"

    )


    try:

        main()


    except KeyboardInterrupt:

        print("\nArenaAI email worker stopped.")