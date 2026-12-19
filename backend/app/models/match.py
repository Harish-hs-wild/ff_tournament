from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Integer,
    String,
    DateTime,
    Identity,
    ForeignKeyConstraint,
    UniqueConstraint
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TournamentMatch(Base):

    __tablename__ = "matches"

    __table_args__ = (

        ForeignKeyConstraint(
            ["group_id", "round_id"],
            [
                "arenaai.groups.group_id",
                "arenaai.groups.round_id"
            ],
            ondelete="RESTRICT"
        ),

        UniqueConstraint(
            "group_id",
            "match_number"
        ),

        UniqueConstraint(
            "match_id",
            "group_id",
            "round_id"
        ),

        {
            "schema": "arenaai"
        }
    )

    match_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True
    )

    group_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    round_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    match_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    map_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="scheduled",
        nullable=False
    )