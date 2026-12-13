from datetime import datetime

from pydantic import BaseModel, Field, field_validator

MAX_POINTS = 5


class LearningPostWrite(BaseModel):
    """A topic and the key points taken from it. Kept exactly as typed, apart from trimming."""

    topic: str = Field(min_length=1, max_length=200)
    points: list[str] = Field(min_length=1, max_length=MAX_POINTS)

    @field_validator("topic")
    @classmethod
    def _topic(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("topic can't be blank")
        return value

    @field_validator("points")
    @classmethod
    def _points(cls, value: list[str]) -> list[str]:
        # Blank rows from the form are dropped rather than rejected.
        points = [point.strip() for point in value if point.strip()]
        if not points:
            raise ValueError("add at least one point")
        if any(len(point) > 500 for point in points):
            raise ValueError("a point can be at most 500 characters")
        return points


class LearningPostRead(BaseModel):
    id: int
    group_id: int
    athlete_id: int
    athlete_name: str
    topic: str
    points: list[str]
    local_at: datetime
    created_at: datetime
    updated_at: datetime
