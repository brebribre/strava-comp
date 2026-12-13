from datetime import datetime

from sqlalchemy import Column, ForeignKey, Index, Integer
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from app.models.base import tz_column, utcnow


class LearningPost(SQLModel, table=True):
    """Something a member learned: a topic and the key points they took from it.

    Posted to one group, and counted by that group's learning targets. It counts in the
    week it was posted, on the author's own clock — there is no date to pick, so a post
    can't be backdated into a week that would otherwise be missed.
    """

    __tablename__ = "learning_posts"
    # The feed pages through a group's posts newest first.
    __table_args__ = (Index("ix_learning_posts_group_created", "group_id", "created_at"),)

    id: int | None = Field(default=None, sa_column=Column(Integer, primary_key=True))
    group_id: int = Field(
        sa_column=Column(ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    athlete_id: int = Field(
        sa_column=Column(
            ForeignKey("athletes.athlete_id", ondelete="CASCADE"), nullable=False, index=True
        )
    )

    topic: str
    points: list[str] = Field(sa_column=Column(JSONB, nullable=False))

    # The author's wall clock when they posted, naive — the learning equivalent of an
    # activity's start_date_local, and what weeks are counted on.
    local_at: datetime
    created_at: datetime = Field(default_factory=utcnow, sa_column=tz_column(nullable=False))
    updated_at: datetime = Field(default_factory=utcnow, sa_column=tz_column(nullable=False))
