import smtplib
import ssl

from email.message import EmailMessage

from app.config import (
    SMTP_HOST,
    SMTP_PORT,
    SMTP_EMAIL,
    SMTP_PASSWORD
)


# ======================================================
# TEST GMAIL CONNECTION
# ======================================================

def test_email():

    if not SMTP_EMAIL or not SMTP_PASSWORD:

        print("Gmail configuration is missing.")
        return


    message = EmailMessage()

    message["From"] = f"ArenaAI <{SMTP_EMAIL}>"

    message["To"] = SMTP_EMAIL

    message["Subject"] = (
        "ArenaAI | Gmail integration successful"
    )


    message.set_content(

        "ArenaAI Gmail integration is working successfully."

    )


    message.add_alternative(

        """

        <!DOCTYPE html>

        <html>

        <body style="
            background:#f3f5f7;
            padding:30px;
            font-family:Arial,sans-serif;
        ">

            <div style="
                max-width:550px;
                margin:auto;
                background:white;
                border-radius:12px;
                overflow:hidden;
            ">

                <div style="
                    background:#166b63;
                    color:white;
                    padding:25px;
                ">

                    <h1>ArenaAI</h1>

                    <p>
                        Free Fire Tournament Management
                    </p>

                </div>

                <div style="padding:25px;">

                    <h2>Gmail integration successful!</h2>

                    <p>Hello Admin,</p>

                    <p>

                        Your ArenaAI application has
                        successfully connected to Gmail.

                    </p>

                    <p>

                        The email service is ready for
                        tournament notifications.

                    </p>

                    <p>

                        Regards,<br>
                        <strong>ArenaAI Team</strong>

                    </p>

                </div>

            </div>

        </body>

        </html>

        """,

        subtype="html"

    )


    try:

        print("Connecting to Gmail...")


        context = ssl.create_default_context()


        with smtplib.SMTP_SSL(

            SMTP_HOST,

            SMTP_PORT,

            context=context,

            timeout=20

        ) as server:

            server.login(

                SMTP_EMAIL,

                SMTP_PASSWORD

            )


            print("Gmail authentication successful.")


            server.send_message(message)


            print("Test email accepted by Gmail.")


    except smtplib.SMTPAuthenticationError:

        print("Authentication failed.")

        print("Check your Gmail App Password.")


    except smtplib.SMTPException as exc:

        print("SMTP error:", type(exc).__name__)


    except OSError as exc:

        print("Connection error:", type(exc).__name__)


if __name__ == "__main__":

    test_email()