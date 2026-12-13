from datetime import datetime
from typing import Any

from sqlalchemy import Column, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.models.base import tz_column, utcnow


class TargetReport(SQLModel, table=True):
    """The frozen result of a target that has finished.

    A group has one target row, and setting the next target overwrites it — so once a
    target ends, this is the only place its terms and outcome survive. Everything the
    report shows is computed once, at freeze time, and stored: an activity edited or
    deleted months later must not rewrite a result everyone has already seen.

    Unique per (group, window), so inserting the row is also the claim that this report
    exists — the same pattern as the notification claims. Two runs of the job, or the job
    racing a target replacement, can't produce two reports.
    """

    __tablename__ = "target_reports"
    __table_args__ = (UniqueConstraint("group_id", "starts_at", "until"),)

    id: int | None = Field(default=None, sa_column=Column(Integer, primary_key=True))
    group_id: int = Field(
        sa_column=Column(ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    )

    # The terms as they were when the target ended.
    count: int
    period: str
    starts_at: datetime = Field(sa_column=tz_column(nullable=False))
    until: datetime = Field(sa_column=tz_column(nullable=False))
    rules: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))

    # The computed outcome: one entry per member, already ranked. JSONB so the report can
    # grow a field without a migration, and old reports keep the shape they were made in.
    results: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))

    created_at: datetime = Field(default_factory=utcnow, sa_column=tz_column(nullable=False))
    # Set when the report was handed to Telegram and push. Claimed before sending, so a
    # failed send is a missed post rather than a repeated one.
    posted_at: datetime | None = Field(default=None, sa_column=tz_column(nullable=True))
