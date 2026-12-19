from datetime import datetime, timezone
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    AwareDatetime,
    model_validator
)


class MatchInput(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    starts_at: AwareDatetime

    map: str = Field(
        min_length=1,
        max_length=50
    )


class RoundInput(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    name: str = Field(
        min_length=1,
        max_length=100
    )

    matches: list[MatchInput] = Field(
        min_length=1,
        max_length=100
    )

    teams: int | None = Field(
        default=None,
        ge=1,
        le=1000
    )


class TournamentCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    name: str = Field(
        min_length=1,
        max_length=120
    )

    type: Literal[
        "scrim",
        "tournament"
    ]

    capacity: int = Field(
        ge=1,
        le=1000
    )

    registration_status: Literal[
        "draft",
        "open"
    ]

    rules: str = Field(
        min_length=1,
        max_length=5000
    )

    rounds: list[RoundInput] = Field(
        min_length=1,
        max_length=20
    )

    @model_validator(mode="after")
    def validate_tournament(self):

        now = datetime.now(timezone.utc)

        previous_time = None

        previous_teams = self.capacity

        for index, round_data in enumerate(self.rounds):

            if index == 0:

                if (
                    round_data.teams is not None
                    and round_data.teams != self.capacity
                ):
                    raise ValueError(
                        "First round must include all squads."
                    )

                round_data.teams = self.capacity

            elif round_data.teams is None:

                round_data.teams = min(
                    previous_teams,
                    12
                )

            if round_data.teams > previous_teams:

                raise ValueError(
                    "A round cannot contain more teams "
                    "than the previous round."
                )

            previous_teams = round_data.teams

            for match in round_data.matches:

                if match.starts_at <= now:

                    raise ValueError(
                        "Match time must be in the future."
                    )

                if (
                    previous_time is not None
                    and match.starts_at <= previous_time
                ):

                    raise ValueError(
                        "Matches must be scheduled "
                        "in chronological order."
                    )

                previous_time = match.starts_at

        return self