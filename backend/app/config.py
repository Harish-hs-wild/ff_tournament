import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]

FRONTEND_DIR = BASE_DIR.parent / "frontend"

load_dotenv(BASE_DIR / ".env")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.environ["DB_NAME"]
DB_USER = os.environ["DB_USER"]
DB_PASSWORD = os.environ["DB_PASSWORD"]

SESSION_SECRET = os.environ["SESSION_SECRET"]

COOKIE_SECURE = (
    os.getenv("COOKIE_SECURE", "false").lower() == "true"
)

if len(SESSION_SECRET) < 32:
    raise ValueError("SESSION_SECRET must be at least 32 characters")

# ======================================================
# ROOM PASSWORD ENCRYPTION
# ======================================================

ROOM_ENCRYPTION_KEY = os.environ[
    "ROOM_ENCRYPTION_KEY"
]

# ======================================================
# GMAIL SMTP CONFIGURATION
# ======================================================

SMTP_HOST = os.getenv(
    "SMTP_HOST",
    "smtp.gmail.com"
)

SMTP_PORT = int(
    os.getenv("SMTP_PORT", "465")
)

SMTP_EMAIL = os.getenv(
    "SMTP_EMAIL",
    ""
).strip()

SMTP_PASSWORD = os.getenv(
    "SMTP_PASSWORD",
    ""
).replace(" ", "")

APP_NAME = os.getenv(
    "APP_NAME",
    "ArenaAI"
)

APP_BASE_URL = os.getenv(
    "APP_BASE_URL",
    ""
).strip().rstrip("/")

EMAIL_POLL_SECONDS = max(
    1,
    int(os.getenv("EMAIL_POLL_SECONDS", "5"))
)

EMAIL_MAX_ATTEMPTS = max(
    1,
    int(os.getenv("EMAIL_MAX_ATTEMPTS", "5"))
)

# Google Authentication

GOOGLE_CLIENT_ID = os.environ["GOOGLE_CLIENT_ID"]

# ======================================================
# GEMINI AI CONFIGURATION
# ======================================================

GEMINI_API_KEY = os.getenv(
    "GEMINI_API_KEY",
    ""
).strip()

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.1-flash-lite"
).strip()