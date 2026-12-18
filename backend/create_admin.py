from getpass import getpass

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from pydantic import ValidationError

from app.database import SessionLocal
from app.schemas.auth import RegisterInput

from app.repositories.user_repository import (
    create_user,
    get_user_by_email
)

from app.utils.security import hash_password


def main():

    print("\n===== ArenaAI Admin Account Creation =====\n")

    full_name = input("Enter admin name: ").strip()

    email = input("Enter admin email: ").strip().lower()

    password = getpass("Enter password: ")

    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        print("Passwords do not match.")
        return

    # Validate user details

    try:

        data = RegisterInput(
            full_name=full_name,
            email=email,
            password=password
        )

    except ValidationError:

        print("Invalid name, email or password.")
        print("Password must contain at least 12 characters.")
        return

    # Connect to PostgreSQL

    with SessionLocal() as db:

        try:

            existing_user = get_user_by_email(
                db,
                data.email
            )

            if existing_user:
                print("Email already registered.")
                return

            # Hash password

            hashed_password = hash_password(
                data.password
            )

            # Create admin account

            user = create_user(
                db=db,
                full_name=data.full_name,
                email=data.email,
                password_hash=hashed_password,
                role="admin"
            )

            print("\nAdmin account created successfully!")
            print("User ID:", user.user_id)
            print("Name:", user.full_name)
            print("Email:", user.email)
            print("Role:", user.role)

        except IntegrityError:

            db.rollback()
            print("Account creation failed. Check database constraints.")

        except SQLAlchemyError as error:

            db.rollback()
            print("Database error:", type(error).__name__)


if __name__ == "__main__":
    main()