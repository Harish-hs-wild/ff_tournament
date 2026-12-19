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


class TournamentRound(Base):

    __tablename__ = "rounds"

    __table_args__ = (
        UniqueConstraint(
            "tournament_id",
            "round_number"
        ),

        UniqueConstraint(
            "round_id",
            "tournament_id"
        ),

        {
            "schema": "arenaai"
        }
    )

    round_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True
    )

    tournament_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "arenaai.tournaments.tournament_id",
            ondelete="RESTRICT"
        ),
        nullable=False
    )

    round_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    round_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    qualifying_teams: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="scheduled",
        nullable=False
    )