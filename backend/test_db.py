from sqlalchemy import text

from app.database import engine


try:

    with engine.connect() as connection:

        print("Database connected successfully.")

        print("Host:", engine.url.host)

        print("Port:", engine.url.port)

        print("Database:", engine.url.database)

        result = connection.execute(

            text("""

                SELECT

                    current_database() AS database_name,

                    current_user AS database_user,

                    to_regclass(
                        'arenaai.assistant_plans'
                    ) AS assistant_table

            """)

        ).mappings().one()

        print("Database user:", result["database_user"])

        print("Assistant table:", result["assistant_table"])

except Exception as error:

    print("Database error:", type(error).__name__)