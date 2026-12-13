from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.target import Period, TargetKind, TargetRules


class PeriodResult(BaseModel):
    """One period (a week, for a weekly target) of one member's target."""

    start: date
    count: int
    hit: bool


class SportShare(BaseModel):
    sport_type: str
    activity_count: int
    seconds: int


class MemberReport(BaseModel):
    """How one person did over the whole target.

    Periods are counted from the one they joined in: someone added halfway through is
    measured on the weeks they were there for, not marked absent for the ones before.
    """

    athlete_id: int
    name: str
    rank: int

    periods_in_scope: int
    periods_hit: int
    hit_rate: float  # 0–1
    best_streak: int
    missed: list[date]

    # What counted — qualifying exercises, or learning posts with enough points — counted
    # exactly as the weekly progress counts them.
    sessions: int
    # Training: every activity in the window, qualifying or not, and the time given to them.
    # Learning: every post in the window, with no time.
    activity_count: int
    seconds: int
    sports: list[SportShare]  # most time first; empty for learning
    # Learning only: the topics posted, oldest first.
    topics: list[str] = []

    best_period: PeriodResult | None
    periods: list[PeriodResult]  # oldest first


class ReportResults(BaseModel):
    """What is stored in `target_reports.results`."""

    group_name: str
    periods_total: int
    group_hit_rate: float  # 0–1, every member's periods pooled
    members: list[MemberReport]  # ranked


class TargetReportRead(ReportResults):
    id: int
    group_id: int
    # Null once the target itself has been deleted; the report stays.
    target_id: int | None
    kind: TargetKind
    name: str | None
    count: int
    period: Period
    starts_at: datetime
    until: datetime
    rules: TargetRules
    created_at: datetime
    posted_at: datetime | None
