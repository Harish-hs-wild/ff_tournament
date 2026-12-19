from sqlalchemy import (
    BigInteger,
    Integer,
    String,
    ForeignKey,
    Identity,
    UniqueConstraint
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TournamentGroup(Base):

    __tablename__ = "groups"

    __table_args__ = (
        UniqueConstraint(
            "round_id",
            "group_name"
        ),

        UniqueConstraint(
            "group_id",
            "round_id"
        ),

        {
            "schema": "arenaai"
        }
    )

    group_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True
    )

    round_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "arenaai.rounds.round_id",
            ondelete="RESTRICT"
        ),
        nullable=False
    )

    group_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    max_teams: Mapped[int] = mapped_column(
        Integer,
        default=12,
        nullable=False
    )