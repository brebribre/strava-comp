"""A demo account with a lived-in group, for trying the app locally without Strava.

Only reachable through the dev sign-in route, which is off unless DEV_LOGIN_ENABLED is set
and refuses outright on a secure-cookie (production) deployment. Every call wipes the
previous demo and builds it again relative to now, so the weeks, streaks and "today" in it
are always current.

Everything here lives in its own id range and its own groups: demo athletes sit at
DEMO_ID_BASE and up, their activities at DEMO_ACTIVITY_BASE and up, and the only groups
touched are ones a demo athlete created. Real data is never read or changed.
"""

import math
import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlmodel import Session, delete, select

from app.models import Activity, Athlete, Group, GroupMembership, LearningPost
from app.schemas.target import TargetRules, TargetWrite
from app.services import groups as groups_service
from app.services import report as report_service
from app.services import target as target_service
from app.services.activities import save_activities_to_db

DEMO_ID_BASE = 999_200_000
DEMO_ACTIVITY_BASE = 900_000_000_000_000
DEMO_ATHLETE_ID = DEMO_ID_BASE + 1

# Central European time, like the group the app was built for.
OFFSET = 3600
# A loop's worth of streets to draw GPS traces around.
CENTRE = (52.5163, 13.3777)


@dataclass(frozen=True)
class Person:
    id: int
    name: str
    per_week: int
    sports: tuple[str, ...]


PEOPLE = (
    Person(DEMO_ATHLETE_ID, "Demo Brother", 3, ("Run", "WeightTraining", "Ride")),
    Person(DEMO_ID_BASE + 2, "Jonas Becker", 4, ("Run", "Run", "Ride")),
    Person(DEMO_ID_BASE + 3, "Felix Hartmann", 2, ("WeightTraining", "Swim")),
    Person(DEMO_ID_BASE + 4, "Rafael Sutanto", 3, ("Ride", "Run", "Swim")),
)

GYM_SESSION = """Logged with hevyapp.com

Bench Press (Barbell)
Set 1: 60 kg x 8
Set 2: 65 kg x 6
Set 3: 65 kg x 6

Lat Pulldown (Cable)
Set 1: 50 kg x 10
Set 2: 50 kg x 10

Treadmill
Set 1: 1km - 6min"""

POSTS = {
    DEMO_ID_BASE + 2: [
        ("Zone 2 training and why easy runs build the engine", [
            "Most of the aerobic adaptation happens below the talk-test pace",
            "Mitochondrial density grows with time at low intensity, not with suffering",
            "Keep 80% of the week easy so the hard 20% can actually be hard",
        ]),
        ("Reading a cash flow statement", [
            "Operating cash flow shows whether profit turns into actual money",
            "Capex is where a growing business quietly spends its earnings",
            "Free cash flow is the number dividends and buybacks really come from",
        ]),
    ],
    DEMO_ID_BASE + 3: [
        ("Sleep and recovery", [
            "Growth hormone peaks in the first deep-sleep cycles of the night",
            "A consistent wake time matters more than a consistent bedtime",
            "Caffeine's half-life is about five hours, so the 3 pm coffee is still there at 8",
        ]),
    ],
    DEMO_ID_BASE + 4: [
        ("Deferred tax in a set of accounts", [
            "Book profit and taxable profit differ because of timing, not evasion",
            "Depreciation faster for tax than for the books creates a deferred tax liability",
            "Reconciling the effective rate to the statutory rate explains the gap line by line",
        ]),
        ("How compounding habits work", [
            "Small daily actions are invisible for months, then suddenly obvious",
            "Make the habit easy to start; the hard part is the first two minutes",
        ]),
    ],
    DEMO_ATHLETE_ID: [
        ("Pacing a 10k", [
            "Start 5-10 seconds per km slower than goal pace",
            "The middle kilometres decide the race, not the sprint at the end",
            "Negative splits are easier on the legs than holding on",
        ]),
    ],
}


def _demo_ids() -> list[int]:
    return [person.id for person in PEOPLE]


def wipe(session: Session) -> None:
    """Remove every trace of a previous demo. Touches demo ids and demo-made groups only."""
    ids = _demo_ids()
    session.exec(delete(Group).where(Group.created_by.in_(ids)))
    session.exec(delete(Activity).where(Activity.owner_id.in_(ids)))
    session.exec(delete(Athlete).where(Athlete.athlete_id.in_(ids)))
    session.commit()


def _encode_polyline(points: list[tuple[float, float]]) -> str:
    """Google's encoded polyline format, which is what Strava hands out."""
    out: list[str] = []
    last_lat = last_lng = 0
    for lat, lng in points:
        for value, last in ((round(lat * 1e5), last_lat), (round(lng * 1e5), last_lng)):
            delta = value - last
            delta = ~(delta << 1) if delta < 0 else delta << 1
            while delta >= 0x20:
                out.append(chr((0x20 | (delta & 0x1F)) + 63))
                delta >>= 5
            out.append(chr(delta + 63))
        last_lat, last_lng = round(lat * 1e5), round(lng * 1e5)
    return "".join(out)


def _loop(rng: random.Random, km: float) -> str:
    """A smooth, closed, slightly irregular loop of roughly this length around the centre."""
    radius = km / (2 * math.pi) / 111  # degrees of latitude
    phase_a, phase_b, start = rng.uniform(0, 6.3), rng.uniform(0, 6.3), rng.uniform(0, 6.3)
    points = []
    for step in range(97):
        angle = start + step / 96 * 2 * math.pi
        # Low harmonics only, so the shape bends like streets rather than bristling.
        wobble = 1 + 0.12 * math.sin(2 * angle + phase_a) + 0.06 * math.sin(3 * angle + phase_b)
        lat = CENTRE[0] + radius * wobble * math.sin(angle)
        lng = CENTRE[1] + radius * wobble * 1.6 * math.cos(angle)
        points.append((lat, lng))
    return _encode_polyline(points)


def _part_of_day(moment: datetime) -> str:
    """How Strava names an activity by its start time."""
    if moment.hour < 11:
        return "Morning"
    if moment.hour < 14:
        return "Lunch"
    if moment.hour < 18:
        return "Afternoon"
    return "Evening"


def _activity(rng: random.Random, activity_id: int, sport: str, local_start: datetime) -> dict:
    """One Strava-shaped activity payload."""
    payload: dict = {"id": activity_id, "sport_type": sport, "type": sport}
    if sport == "Run":
        km = rng.uniform(5, 12)
        seconds = int(km * rng.uniform(300, 360))
        payload |= {
            "name": f"{_part_of_day(local_start)} Run",
            "distance": km * 1000,
            "total_elevation_gain": rng.uniform(15, 80),
            "average_heartrate": rng.uniform(140, 165),
            "max_heartrate": rng.uniform(170, 188),
            "map": {"summary_polyline": _loop(rng, km)},
        }
    elif sport == "Ride":
        km = rng.uniform(20, 55)
        seconds = int(km / rng.uniform(24, 31) * 3600)
        payload |= {
            "name": f"{_part_of_day(local_start)} Ride",
            "distance": km * 1000,
            "total_elevation_gain": rng.uniform(80, 400),
            "average_heartrate": rng.uniform(125, 150),
            "max_heartrate": rng.uniform(160, 180),
            "map": {"summary_polyline": _loop(rng, km)},
        }
    elif sport == "Swim":
        metres = rng.choice([1000, 1500, 2000])
        seconds = int(metres / 100 * rng.uniform(120, 150))
        payload |= {"name": f"{_part_of_day(local_start)} Swim", "distance": metres, "average_heartrate": rng.uniform(120, 145)}
    else:
        seconds = int(rng.uniform(45, 75) * 60)
        payload |= {
            "name": "Upper Body",
            "distance": 0,
            "average_heartrate": rng.uniform(105, 125),
            "description": GYM_SESSION,
        }
    start_utc = local_start - timedelta(seconds=OFFSET)
    return payload | {
        "moving_time": seconds,
        "elapsed_time": int(seconds * 1.05),
        "start_date": start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        # Strava writes the local wall clock with a Z on it too.
        "start_date_local": local_start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "utc_offset": OFFSET,
    }


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _week_start(weeks_ago: int, today: date) -> datetime:
    """A week's Monday as a target stores it: the calendar date, at midnight UTC."""
    monday = _monday(today) - timedelta(weeks=weeks_ago)
    return datetime.combine(monday, time(0), tzinfo=UTC)


def _seed_activities(session: Session, now_local: datetime) -> None:
    rng = random.Random(7)
    next_id = DEMO_ACTIVITY_BASE
    today = now_local.date()
    for person in PEOPLE:
        payloads = []
        for weeks_ago in range(16):
            monday = _monday(today) - timedelta(weeks=weeks_ago)
            count = max(0, person.per_week + rng.choice([-1, 0, 0, 1]))
            for weekday in sorted(rng.sample(range(7), min(count, 7))):
                local_start = datetime.combine(
                    monday + timedelta(days=weekday), time(rng.choice([7, 12, 18]), rng.choice([0, 15, 30]))
                )
                if local_start > now_local - timedelta(minutes=30):
                    continue
                next_id += 1
                payloads.append(_activity(rng, next_id, rng.choice(person.sports), local_start))
        # Something from earlier today, so the feed opens on "Today".
        if person.id == DEMO_ID_BASE + 2 and now_local.hour >= 8:
            next_id += 1
            payloads.append(_activity(rng, next_id, "Run", now_local.replace(hour=7, minute=10, second=0, microsecond=0)))
        save_activities_to_db(session, person.id, payloads)


def _seed_posts(session: Session, group_id: int, now_local: datetime) -> None:
    for athlete_id, posts in POSTS.items():
        for index, (topic, points) in enumerate(posts):
            # Newest first: this week for the first post where there is one, a week back
            # for the next. The demo account's own post is last week's, so this week is
            # still open for them to try.
            weeks_back = index + (1 if athlete_id == DEMO_ATHLETE_ID else 0)
            # Staggered per person, so a day's posts don't all carry the same minute.
            spread = (athlete_id - DEMO_ID_BASE) * 97
            local_at = now_local - timedelta(weeks=weeks_back, hours=2 + index, minutes=spread)
            if weeks_back == 0 and local_at.date() < _monday(now_local.date()):
                local_at = datetime.combine(_monday(now_local.date()), time(9))
            created = (local_at - timedelta(seconds=OFFSET)).replace(tzinfo=UTC)
            session.add(
                LearningPost(
                    group_id=group_id,
                    athlete_id=athlete_id,
                    topic=topic,
                    points=points,
                    local_at=local_at,
                    created_at=created,
                    updated_at=created,
                )
            )
    session.commit()


def reset(session: Session, now: datetime | None = None) -> Athlete:
    """Build the demo from scratch and return the account to sign in as."""
    now = now or datetime.now(UTC)
    now_local = (now + timedelta(seconds=OFFSET)).replace(tzinfo=None)
    today = now_local.date()

    wipe(session)

    for person in PEOPLE:
        session.add(
            Athlete(
                athlete_id=person.id,
                name=person.name,
                # No usable Strava tokens: syncing and detail fetches fail quietly and the
                # app falls back to what is stored, as it does for any Strava outage.
                access_token="demo-no-token",
                refresh_token="demo-no-token",
                token_expires_at=now - timedelta(days=365),
                utc_offset=OFFSET,
            )
        )
    session.commit()

    crew = groups_service.create_group(session, "Demo Crew", DEMO_ATHLETE_ID)
    for person in PEOPLE[1:]:
        session.add(GroupMembership(group_id=crew.id, athlete_id=person.id))
    book_club = groups_service.create_group(session, "Book Club", DEMO_ATHLETE_ID)
    session.add(GroupMembership(group_id=book_club.id, athlete_id=PEOPLE[2].id))
    session.commit()

    # Members since before any of the history, so the ended target's report counts them:
    # a report only covers people from the week they joined.
    joined = now - timedelta(weeks=20)
    for group in (crew, book_club):
        group.created_at = joined
        session.add(group)
    for membership in session.exec(
        select(GroupMembership).where(GroupMembership.group_id.in_([crew.id, book_club.id]))
    ).all():
        membership.joined_at = joined
        session.add(membership)
    session.commit()

    _seed_activities(session, now_local)
    _seed_posts(session, crew.id, now_local)

    # The live targets: three sessions and one learning post a week.
    target_service.create_target(
        session,
        crew.id,
        TargetWrite(
            kind="training",
            count=3,
            period="week",
            starts_at=_week_start(4, today),
            until=_week_start(-8, today),
            rules=TargetRules(),
        ),
    )
    target_service.create_target(
        session,
        crew.id,
        TargetWrite(
            kind="learning",
            name="Reading",
            count=1,
            period="week",
            starts_at=_week_start(4, today),
            until=_week_start(-8, today),
            rules=TargetRules(min_points=3),
        ),
    )

    # One that hasn't started: listed under Settings → Targets, kept off the group page.
    target_service.create_target(
        session,
        crew.id,
        TargetWrite(
            kind="training",
            name="Q1 Workout",
            count=2,
            period="week",
            starts_at=_week_start(-9, today),
            until=_week_start(-22, today),
            rules=TargetRules(),
        ),
    )

    # One that ended a fortnight ago, frozen into its final report as the hourly job would.
    ended = target_service.create_target(
        session,
        crew.id,
        TargetWrite(
            kind="training",
            name="Autumn block",
            count=2,
            period="week",
            starts_at=_week_start(10, today),
            until=_week_start(2, today) - timedelta(days=1),
            rules=TargetRules(),
        ),
    )
    report_service.freeze_ended(session, ended, now)

    athlete = session.get(Athlete, DEMO_ATHLETE_ID)
    assert athlete is not None
    return athlete
