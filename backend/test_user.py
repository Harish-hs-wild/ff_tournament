from app.database import SessionLocal
from app.models.user import User

with SessionLocal() as db:
    try:
        users = db.query(User).all()

        print("User model working successfully")
        print("Total users:", len(users))

        for user in users:
            print(user.user_id, user.full_name, user.email)

    except Exception as e:
        print("Error:", e)