"""Final report checkpoint: the numbers, the window's edges, freezing, posting, and the API.

Run with:  .venv/bin/python -m scripts.check_report

Seeds its own athletes and group on the local database and removes them afterwards.
Nothing is posted anywhere: the seeded group has no Telegram chat and its athletes have no
push subscriptions.
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from app.config import get_settings
from app.infra.db import engine
from app.main import app
from app.models import Activity, Athlete, Group, GroupMembership, GroupTarget, LearningPost, TargetReport
from app.schemas.target import TargetRules, TargetWrite
from app.services import report as report_service
from app.services.report_card import render_report_card
from app.services.session import create_session_token
from app.services.target import create_target, delete_target, update_target

ALICE_ID = 999_000_601  # UTC
BOB_ID = 999_000_602  # Tokyo, UTC+9
CAROL_ID = 999_000_603  # trains hard, not a member
DAVE_ID = 999_000_604  # joins halfway through
SEEDED = (ALICE_ID, BOB_ID, CAROL_ID, DAVE_ID)

# Mon Nov 2 to Wed Dec 2: five weeks, the last of which straddles the end date.
STARTS = datetime(2026, 11, 2, tzinfo=UTC)
UNTIL = datetime(2026, 12, 2, 23, 59, 59, tzinfo=UTC)

settings = get_settings()


def check(label: str, condition: bool, detail: str = "") -> None:
    assert condition, f"{label} FAILED {detail}"
    print(f"  ✓ {label}{(' — ' + detail) if detail else ''}")


def cleanup() -> None:
    with Session(engine) as session:
        ids = [g.id for g in session.exec(select(Group).where(Group.created_by.in_(SEEDED))).all()]
        if ids:
            # Targets, memberships, posts and reports cascade with the group.
            session.exec(delete(Group).where(Group.id.in_(ids)))
        session.exec(delete(Activity).where(Activity.owner_id.in_(SEEDED)))
        session.exec(delete(Athlete).where(Athlete.athlete_id.in_(SEEDED)))
        session.commit()


def run(activity_id: int, owner_id: int, local: datetime, offset_hours: float = 0, minutes: int = 50) -> Activity:
    """A qualifying run at `local` on the athlete's own clock (naive)."""
    when = (local - timedelta(hours=offset_hours)).replace(tzinfo=UTC)
    return Activity(
        id=activity_id,
        owner_id=owner_id,
        name=f"Run {activity_id}",
        sport_type="Run",
        distance=8000,
        moving_time=minutes * 60,
        elapsed_time=minutes * 60,
        total_elevation_gain=0.0,
        start_date=when,
        start_date_local=local,
        utc_offset=int(offset_hours * 3600),
        raw_data={"id": activity_id},
    )


def day(month: int, dom: int, hour: int = 8) -> datetime:
    return datetime(2026, month, dom, hour)


def seed() -> int:
    cleanup()
    with Session(engine) as session:
        for athlete_id, name in (
            (ALICE_ID, "Alice"),
            (BOB_ID, "Bob"),
            (CAROL_ID, "Carol"),
            (DAVE_ID, "Dave"),
        ):
            session.add(
                Athlete(
                    athlete_id=athlete_id,
                    name=name,
                    access_token="x",
                    refresh_token="x",
                    token_expires_at=datetime.now(UTC) + timedelta(hours=6),
                )
            )
        group = Group(name="Report Test", invite_code="report-test-1", created_by=ALICE_ID)
        session.add(group)
        session.commit()
        session.refresh(group)

        early = datetime(2026, 10, 1, tzinfo=UTC)
        session.add(GroupMembership(group_id=group.id, athlete_id=ALICE_ID, joined_at=early))
        session.add(GroupMembership(group_id=group.id, athlete_id=BOB_ID, joined_at=early))
        session.add(
            GroupMembership(
                group_id=group.id, athlete_id=DAVE_ID, joined_at=datetime(2026, 11, 20, tzinfo=UTC)
            )
        )
        session.add(
            GroupTarget(
                group_id=group.id,
                count=2,
                period="week",
                starts_at=STARTS,
                until=UNTIL,
                rules={"default_min_minutes": 45, "sports": {}},
            )
        )

        items = [
            # Alice: hit, hit, one short, three (best), and one inside + one after the end.
            run(7001, ALICE_ID, day(11, 3)),
            run(7002, ALICE_ID, day(11, 4)),
            run(7003, ALICE_ID, day(11, 10)),
            run(7004, ALICE_ID, day(11, 12)),
            run(7005, ALICE_ID, day(11, 17)),
            run(7006, ALICE_ID, day(11, 23, 7)),  # Monday of the Nov 23 week
            run(7007, ALICE_ID, day(11, 25)),
            run(7008, ALICE_ID, day(11, 27)),
            run(7009, ALICE_ID, day(12, 1)),
            run(7010, ALICE_ID, day(12, 3)),  # after the end: must not count
            run(7011, ALICE_ID, day(10, 30)),  # before the start: must not count
            # Bob in Tokyo. His first run is Nov 1 in UTC but Nov 2 for him: it counts.
            run(7101, BOB_ID, day(11, 2, 5), offset_hours=9),
            run(7102, BOB_ID, day(11, 5), offset_hours=9),
            run(7103, BOB_ID, day(11, 10), offset_hours=9),
            run(7104, BOB_ID, day(11, 11), offset_hours=9),
            run(7105, BOB_ID, day(11, 17), offset_hours=9),
            run(7106, BOB_ID, day(11, 18), offset_hours=9),
            run(7107, BOB_ID, day(11, 24), offset_hours=9),
            run(7108, BOB_ID, day(11, 26), offset_hours=9),
            run(7109, BOB_ID, day(12, 1), offset_hours=9),
            # Dec 2 in UTC, Dec 3 for him: past his end, so his last week is one short.
            run(7110, BOB_ID, day(12, 3, 5), offset_hours=9),
            # Dave joined on Nov 20 and hits every week he was there for.
            run(7201, DAVE_ID, day(11, 19)),
            run(7202, DAVE_ID, day(11, 21)),
            run(7203, DAVE_ID, day(11, 24)),
            run(7204, DAVE_ID, day(11, 26)),
            run(7205, DAVE_ID, day(12, 1)),
            run(7206, DAVE_ID, day(12, 2, 22)),
            # Carol isn't a member.
            run(7301, CAROL_ID, day(11, 3)),
            run(7302, CAROL_ID, day(11, 4)),
        ]
        session.add_all(items)
        session.commit()
        return group.id


def main() -> None:
    group_id = seed()
    try:
        with Session(engine) as session:
            group = session.get(Group, group_id)
            target = session.exec(select(GroupTarget).where(GroupTarget.group_id == group_id)).one()
            target_id = target.id

            print("\nperiods")
            starts = report_service.period_starts(target)
            check("five weeks, the last straddling the end", len(starts) == 5, f"{starts[0]} … {starts[-1]}")

            print("\nresults")
            results = report_service.build_results(session, group, target)
            by_name = {member.name: member for member in results.members}
            check("Carol is not in the report", "Carol" not in by_name)
            check(
                "ranked by hit rate: Dave, Bob, Alice",
                [m.name for m in results.members] == ["Dave", "Bob", "Alice"],
                str([(m.name, m.rank) for m in results.members]),
            )

            alice = by_name["Alice"]
            check("Alice hit 3 of 5", (alice.periods_hit, alice.periods_in_scope) == (3, 5))
            check(
                "Alice's Dec 3 run is past the end, so her last week is short",
                alice.periods[-1].count == 1 and not alice.periods[-1].hit,
            )
            check("Alice's run before the start is ignored", alice.periods[0].count == 2)
            check("Alice: 9 sessions", alice.sessions == 9, str(alice.sessions))
            check("Alice's best streak is 2", alice.best_streak == 2)
            check(
                "Alice missed Nov 16 and Nov 30",
                [d.isoformat() for d in alice.missed] == ["2026-11-16", "2026-11-30"],
            )
            check(
                "Alice's best week is Nov 23 with 3",
                alice.best_period is not None
                and (alice.best_period.start.isoformat(), alice.best_period.count) == ("2026-11-23", 3),
            )
            check("Alice's time counts only the window", alice.seconds == 9 * 50 * 60)

            bob = by_name["Bob"]
            check("Bob's local Nov 2 run counts in week one", bob.periods[0].count == 2)
            check("Bob hit 4 of 5, local Dec 3 excluded", (bob.periods_hit, bob.periods[-1].count) == (4, 1))
            check("Bob's best streak is 4", bob.best_streak == 4)

            dave = by_name["Dave"]
            check("Dave is measured from the week he joined", dave.periods_in_scope == 3)
            check("Dave hit every one", dave.hit_rate == 1.0 and dave.best_streak == 3)
            check("Dave's Nov 19 run, before he joined that week, still counts", dave.periods[0].count == 2)

            check("group hit rate pools everyone's weeks", results.group_hit_rate == round(10 / 13, 4))
            check(
                "sport mix is all run",
                [s.sport_type for s in alice.sports] == ["Run"] and alice.activity_count == 9,
            )

            print("\nfreezing")
            check(
                "nothing freezes inside the grace period",
                report_service.freeze_due(session, UNTIL + timedelta(hours=12)) == [],
            )
            frozen = [r for r in report_service.freeze_due(session, UNTIL + timedelta(hours=25)) if r.group_id == group_id]
            check("freezes a day after the end", len(frozen) == 1)
            check(
                "a second run freezes nothing new",
                not [r for r in report_service.freeze_due(session, UNTIL + timedelta(hours=26)) if r.group_id == group_id],
            )
            stored = report_service.to_read(frozen[0])
            check("stored results match the computed ones", stored.members[0].name == "Dave" and stored.count == 2)

            print("\nposting")
            report = session.get(TargetReport, frozen[0].id)
            check("first announce claims it", report_service.announce(session, report))
            session.refresh(report)
            check("posted_at is set", report.posted_at is not None)
            check("a second announce posts nothing", not report_service.announce(session, report))
            check("caption lists the standings", "1. Dave — 3/3 weeks (100%)" in report_service.caption_for(stored))
            png = render_report_card(stored)
            check("renders a PNG", png[:4] == b"\x89PNG", f"{len(png)} bytes")

            print("\ntwo targets sharing a window")
            session.delete(report)
            session.commit()
            learning = create_target(
                session,
                group_id,
                TargetWrite(kind="learning", count=1, period="week", starts_at=STARTS, until=UNTIL),
            )
            # Alice posts in two weeks; one post is too thin to count.
            for days_in, points in ((1, ["a", "b", "c"]), (8, ["a", "b", "c", "d"]), (15, ["only one"])):
                at = STARTS + timedelta(days=days_in, hours=9)
                session.add(
                    LearningPost(
                        group_id=group_id,
                        athlete_id=ALICE_ID,
                        topic=f"Topic {days_in}",
                        points=points,
                        local_at=at.replace(tzinfo=None),
                        created_at=at,
                        updated_at=at,
                    )
                )
            session.commit()
            both = [r for r in report_service.freeze_due(session, UNTIL + timedelta(hours=25)) if r.group_id == group_id]
            check("each target gets its own report", sorted(r.kind for r in both) == ["learning", "training"])
            learned = report_service.to_read(next(r for r in both if r.kind == "learning"))
            alice_l = next(m for m in learned.members if m.name == "Alice")
            check("learning counts posts with enough points", alice_l.periods_hit == 2 and alice_l.sessions == 2)
            check("and lists every topic posted", alice_l.topics == ["Topic 1", "Topic 8", "Topic 15"])
            check("learning report has no time or sports", alice_l.seconds == 0 and alice_l.sports == [])
            check("learning caption says posts", "2 posts" in report_service.caption_for(learned))
            check("learning card renders", render_report_card(learned)[:4] == b"\x89PNG")
            for r in both:
                session.delete(r)
            session.commit()
            delete_target(session, session.get(GroupTarget, learning.id))
            session.exec(delete(TargetReport).where(TargetReport.group_id == group_id))
            session.commit()

            print("\nediting or deleting an ended target")
            target = session.get(GroupTarget, target_id)
            update_target(
                session,
                target,
                TargetWrite(count=3, period="week", starts_at=STARTS, until=datetime(2027, 6, 30, tzinfo=UTC)),
            )
            kept = session.exec(select(TargetReport).where(TargetReport.group_id == group_id)).all()
            check("the old terms' report is saved before an edit", len(kept) == 1)
            check("with the old terms", kept[0].count == 2 and kept[0].until == UNTIL and kept[0].target_id == target_id)
            update_target(
                session,
                session.get(GroupTarget, target_id),
                TargetWrite(count=4, period="week", starts_at=STARTS, until=datetime(2027, 6, 30, tzinfo=UTC)),
            )
            check(
                "editing a running target makes no report",
                len(session.exec(select(TargetReport).where(TargetReport.group_id == group_id)).all()) == 1,
            )
            create_target(
                session,
                group_id,
                TargetWrite(count=1, period="week", starts_at=datetime(2027, 1, 4, tzinfo=UTC), until=datetime(2027, 3, 1, tzinfo=UTC)),
            )
            check(
                "adding another target leaves the first alone",
                len(session.exec(select(GroupTarget).where(GroupTarget.group_id == group_id)).all()) == 2,
            )
            session.exec(delete(TargetReport).where(TargetReport.group_id == group_id))
            session.commit()
            ended = create_target(
                session,
                group_id,
                TargetWrite(
                    count=2,
                    period="week",
                    starts_at=STARTS,
                    until=UNTIL,
                    rules=TargetRules(default_min_minutes=45),
                ),
            )
            delete_target(session, ended)
            kept = session.exec(select(TargetReport).where(TargetReport.group_id == group_id)).all()
            check("deleting an ended target keeps its report", len(kept) == 1 and kept[0].target_id is None)

        print("\napi")
        alice_client = TestClient(app)
        alice_client.cookies.set(settings.session_cookie_name, create_session_token(ALICE_ID))
        carol_client = TestClient(app)
        carol_client.cookies.set(settings.session_cookie_name, create_session_token(CAROL_ID))

        response = alice_client.get(f"/groups/{group_id}/reports")
        check("members can list reports", response.status_code == 200 and len(response.json()) == 1)
        body = response.json()[0]
        check(
            "response carries the terms and the ranking",
            body["count"] == 2
            and body["kind"] == "training"
            and body["members"][0]["name"] == "Dave"
            and body["rules"]["default_min_minutes"] == 45,
        )
        check("non-members get 403", carol_client.get(f"/groups/{group_id}/reports").status_code == 403)

        print("\nall final report checks passed\n")
    finally:
        cleanup()


if __name__ == "__main__":
    main()
