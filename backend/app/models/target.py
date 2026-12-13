from datetime import datetime
from typing import Any

from sqlalchemy import Column, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.models.base import tz_column, utcnow


class GroupTarget(SQLModel, table=True):
    """One of a group's targets — the contracts its members hold each other to.

    A group can run several at once, of different kinds: a training target counts Strava
    activities, a learning target counts learning posts. Each is measured on its own.
    """

    __tablename__ = "group_targets"

    id: int | None = Field(default=None, sa_column=Column(Integer, primary_key=True))
    group_id: int = Field(
        sa_column=Column(ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    )

    # training | learning. Fixed when the target is created: what it counts is the
    # contract itself, and switching it midway would rewrite every week already lived.
    kind: str = Field(default="training")
    # Optional label for telling targets apart, e.g. "Gym" or "Reading".
    name: str | None = None

    # "count this many per period", e.g. 4 per week.
    count: int
    period: str  # week | month | year

    # The window the target applies to. Weeks before starts_at are out of scope entirely —
    # nobody should be marked as having missed a target that didn't exist yet.
    starts_at: datetime = Field(default_factory=utcnow, sa_column=tz_column(nullable=False))
    # The target stops applying after this date.
    until: datetime = Field(sa_column=tz_column(nullable=False))

    # What counts: per-sport bars for training, the number of points for learning. JSONB
    # so adding a sport or a new kind of threshold doesn't need a migration.
    rules: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))

    created_at: datetime = Field(default_factory=utcnow, sa_column=tz_column(nullable=False))
    updated_at: datetime = Field(default_factory=utcnow, sa_column=tz_column(nullable=False))
