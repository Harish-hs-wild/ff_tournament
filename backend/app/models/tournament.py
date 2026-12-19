from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    String,
    Text,
    Integer,
    Numeric,
    DateTime,
    ForeignKey,
    Identity,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Tournament(Base):

    __tablename__ = "tournaments"

    __table_args__ = {
        "schema": "arenaai"
    }

    tournament_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True
    )

    organizer_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "arenaai.users.user_id",
            ondelete="RESTRICT"
        ),
        nullable=False
    )

    tournament_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    event_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    max_teams: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    entry_fee: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=0,
        nullable=False
    )

    prize_pool: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=0,
        nullable=False
    )

    registration_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    registration_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="draft",
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )