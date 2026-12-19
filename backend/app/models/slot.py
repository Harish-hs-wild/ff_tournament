from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Integer,
    Boolean,
    DateTime,
    Identity,
    ForeignKey,
    UniqueConstraint,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Slot(Base):

    __tablename__ = "slots"

    __table_args__ = (

        UniqueConstraint(
            "tournament_id",
            "slot_number"
        ),

        UniqueConstraint(
            "slot_id",
            "tournament_id"
        ),

        {
            "schema": "arenaai"
        }
    )

    slot_id: Mapped[int] = mapped_column(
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

    slot_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )