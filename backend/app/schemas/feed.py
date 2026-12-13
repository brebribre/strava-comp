from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.workout import Exercise


class FeedItem(BaseModel):
    """One activity by one group member, as it appears in the feed."""

    kind: Literal["activity"] = "activity"
    activity_id: int
    athlete_id: int
    athlete_name: str
    name: str | None
    sport_type: str | None
    distance: float
    moving_time: int
    elapsed_time: int
    total_elevation_gain: float
    average_heartrate: float | None
    start_date: datetime

    # Visual for the card: the GPS trace and/or a photo, whichever the activity has.
    polyline: str | None
    photo_url: str | None
    # The lifts, for a gym session that was logged with them. Small enough to send whole:
    # a session is a handful of exercises, and the card decides how many to show.
    exercises: list[Exercise]


class LearningFeedItem(BaseModel):
    """One learning post, as it appears in the feed."""

    kind: Literal["learning"] = "learning"
    post_id: int
    athlete_id: int
    athlete_name: str
    topic: str
    points: list[str]
    # When it was posted: the feed's sort key, shared with an activity's start_date.
    start_date: datetime
    edited: bool


GroupFeedItem = Annotated[FeedItem | LearningFeedItem, Field(discriminator="kind")]


class GroupFeed(BaseModel):
    group_id: int
    group_name: str
    # Activities and learning posts, interleaved newest first.
    items: list[GroupFeedItem]
    # Pass back as ?before= to load the next page; null when there is nothing older.
    next_before: datetime | None
