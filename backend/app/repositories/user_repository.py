from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.user import User


def get_user_by_email(db: Session, email: str):

    statement = select(User).where(
        func.lower(User.email) == email.lower()
    )

    return db.scalar(statement)


def get_user_by_id(db: Session, user_id: int):

    return db.get(User, user_id)


def create_user(
    db: Session,
    full_name: str,
    email: str,
    password_hash: str,
    role: str = "player"
):

    user = User(
        full_name=full_name,
        email=email.lower(),
        password_hash=password_hash,
        role=role,
        is_active=True
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user