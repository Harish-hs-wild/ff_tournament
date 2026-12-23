from sqlalchemy import text

from app.database import engine


try:

    with engine.begin() as connection:

        connection.execute(

            text("""

                CREATE TABLE IF NOT EXISTS
                arenaai.assistant_plans (

                    id UUID PRIMARY KEY,

                    admin_id BIGINT NOT NULL

                        REFERENCES arenaai.users(user_id)

                        ON DELETE CASCADE,

                    payload JSONB NOT NULL,

                    created_at TIMESTAMPTZ NOT NULL
                        DEFAULT NOW(),

                    expires_at TIMESTAMPTZ NOT NULL

                )

            """)

        )

        connection.execute(

            text("""

                CREATE INDEX IF NOT EXISTS
                ix_assistant_plans_admin

                ON arenaai.assistant_plans(admin_id)

            """)

        )

        connection.execute(

            text("""

                CREATE INDEX IF NOT EXISTS
                ix_assistant_plans_expiry

                ON arenaai.assistant_plans(expires_at)

            """)

        )

        result = connection.scalar(

            text("""

                SELECT to_regclass(
                    'arenaai.assistant_plans'
                )

            """)

        )

        print("Database:", engine.url.database)

        print("Assistant table:", result)

    print("Table created and verified successfully.")

except Exception as error:

    print("Error:", type(error).__name__)

    print(
        "SQLSTATE:",
        getattr(
            getattr(error, "orig", None),
            "sqlstate",
            None
        )
    )