from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL
)


# ======================================================
# CHECK CONFIGURATION
# ======================================================

if not GEMINI_API_KEY:

    raise ValueError(
        "GEMINI_API_KEY is missing from .env"
    )


# ======================================================
# INITIALIZE GEMINI
# ======================================================

model = ChatGoogleGenerativeAI(

    model=GEMINI_MODEL,

    api_key=GEMINI_API_KEY,

    temperature=1,

    timeout=30,

    max_retries=2

)


# ======================================================
# TEST GEMINI CONNECTION
# ======================================================

def test_gemini():

    try:

        print("Connecting to Gemini...")

        print("Model:", GEMINI_MODEL)

        response = model.invoke(

            "You are the ArenaAI assistant for a Free Fire "
            "tournament management application. "
            "Reply with one sentence confirming that "
            "you are ready."

        )

        print("\nGemini connected successfully.")

        print("\nAI response:")

        print(response.content)

    except Exception as exc:

        print("\nGemini connection failed.")

        print("Error type:", type(exc).__name__)

        print(
            "Check your API key, model access, "
            "internet connection and API quota."
        )


if __name__ == "__main__":

    test_gemini()