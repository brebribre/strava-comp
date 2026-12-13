"""Learning posts and learning targets: posting, editing, counting, and the feed.

Run with:  .venv/bin/python -m scripts.check_learning

Seeds its own athletes and groups on the local database and removes them afterwards.
Nothing is posted anywhere: the seeded groups have no Telegram chat and the athletes have
no push subscriptions.
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from app.config import get_settings
from app.infra.db import engine
from app.main import app
from app.models import Activity, Athlete, Group, GroupMembership, GroupTarget, LearningPost
from app.services import learning as learning_service
from app.services.session import create_session_token
from app.services.target import period_bounds, target_history, target_progress

ALICE_ID = 999_000_701
BOB_ID = 999_000_702  # Tokyo
CAROL_ID = 999_000_703  # not a member
SEEDED = (ALICE_ID, BOB_ID, CAROL_ID)

settings = get_settings()


def check(label: str, condition: bool, detail: str = "") -> None:
    assert condition, f"{label} FAILED {detail}"
    print(f"  ✓ {label}{(' — ' + detail) if detail else ''}")


def cleanup() -> None:
    with Session(engine) as session:
        ids = [g.id for g in session.exec(select(Group).where(Group.created_by.in_(SEEDED))).all()]
        if ids:
            # Targets, memberships and posts cascade with the group.
            session.exec(delete(Group).where(Group.id.in_(ids)))
        session.exec(delete(Activity).where(Activity.owner_id.in_(SEEDED)))
        session.exec(delete(Athlete).where(Athlete.athlete_id.in_(SEEDED)))
        session.commit()


def seed() -> tuple[int, int]:
    cleanup()
    with Session(engine) as session:
        for athlete_id, name, offset in ((ALICE_ID, "Alice", 0), (BOB_ID, "Bob", 9 * 3600), (CAROL_ID, "Carol", 0)):
            session.add(
                Athlete(
                    athlete_id=athlete_id,
                    name=name,
                    access_token="x",
                    refresh_token="x",
                    token_expires_at=datetime.now(UTC) + timedelta(hours=6),
                    utc_offset=offset,
                )
            )
        group = Group(name="Learning Test", invite_code="learning-test-1", created_by=ALICE_ID)
        other = Group(name="Other Test", invite_code="learning-test-2", created_by=ALICE_ID)
        session.add_all([group, other])
        session.commit()
        session.refresh(group)
        session.refresh(other)
        early = datetime(2026, 1, 1, tzinfo=UTC)
        for gid in (group.id, other.id):
            session.add(GroupMembership(group_id=gid, athlete_id=ALICE_ID, joined_at=early))
        session.add(GroupMembership(group_id=group.id, athlete_id=BOB_ID, joined_at=early))
        session.commit()
        return group.id, other.id


def client(athlete_id: int) -> TestClient:
    c = TestClient(app)
    c.cookies.set(settings.session_cookie_name, create_session_token(athlete_id))
    return c


def main() -> None:
    group_id, other_id = seed()
    alice, bob, carol = client(ALICE_ID), client(BOB_ID), client(CAROL_ID)
    now = datetime.now(UTC)
    week_start, _ = period_bounds("week", now)
    try:
        print("\ntargets")
        window = {
            "period": "week",
            "starts_at": (week_start - timedelta(weeks=2)).isoformat(),
            "until": (now + timedelta(days=60)).isoformat(),
        }
        r = alice.post(f"/groups/{group_id}/targets", json={**window, "kind": "learning", "name": "Reading", "count": 1})
        check("a learning target can be added", r.status_code == 201 and r.json()["kind"] == "learning", str(r.json())[:200])
        learning_id = r.json()["id"]
        check("it needs 3 points by default", r.json()["rules"]["min_points"] == 3)
        r = alice.post(f"/groups/{group_id}/targets", json={**window, "count": 2})
        check("alongside a training target", r.status_code == 201 and r.json()["kind"] == "training")
        training_id = r.json()["id"]
        listed = alice.get(f"/groups/{group_id}/targets").json()
        check("both are listed, training first", [t["kind"] for t in listed] == ["training", "learning"])
        check("a blank name is stored as none",
              alice.put(f"/groups/{group_id}/targets/{training_id}", json={**window, "count": 2, "name": "  "}).json()["name"] is None)

        print("\nposting")
        post = {
            "topic": "  Mempelajari Laporan Keuangan 2025 PT Indoretail Makmur International Tbk ",
            "points": [
                "Faktor penyebab turunnya tarif pajak di 2025",
                "",
                "Mekanisme rekonsiliasi fiskal dan pajak tangguhannya",
                "*Arus kas* pembayaran pajak jauh lebih banyak dari pengakuan pada laba rugi",
            ],
        }
        r = alice.post(f"/groups/{group_id}/learning", json=post)
        check("POST → 201", r.status_code == 201, str(r.json())[:300])
        body = r.json()
        post_id = body["id"]
        check("topic trimmed, text kept as typed", body["topic"].startswith("Mempelajari") and body["topic"].endswith("Tbk"))
        check("blank points dropped", len(body["points"]) == 3 and body["points"][2].startswith("*Arus kas*"))
        bob_post = bob.post(f"/groups/{group_id}/learning", json=post).json()
        local = datetime.fromisoformat(bob_post["local_at"])
        check("placed on the author's own clock",
              abs((local - (now.replace(tzinfo=None) + timedelta(hours=9))).total_seconds()) < 120)
        bob.delete(f"/groups/{group_id}/learning/{bob_post['id']}")

        check("no topic → 422", alice.post(f"/groups/{group_id}/learning", json={**post, "topic": "   "}).status_code == 422)
        check("no points → 422", alice.post(f"/groups/{group_id}/learning", json={**post, "points": ["", " "]}).status_code == 422)
        check("six points → 422", alice.post(f"/groups/{group_id}/learning", json={**post, "points": ["x"] * 6}).status_code == 422)
        check("non-member → 403", carol.post(f"/groups/{group_id}/learning", json=post).status_code == 403)

        print("\ncounting")
        progress = {p["target"]["id"]: p for p in alice.get(f"/groups/{group_id}/targets/progress").json()}
        mine = lambda pid: next(m for m in progress[pid]["members"] if m["athlete_id"] == ALICE_ID)  # noqa: E731
        check("the post counts for the learning target", mine(learning_id)["completed"] == 1 and mine(learning_id)["is_complete"])
        check("but not for the training target", mine(training_id)["completed"] == 0)

        thin = alice.post(f"/groups/{group_id}/learning", json={**post, "points": ["one", "two"]}).json()
        r = alice.get(f"/groups/{group_id}/targets/{learning_id}/progress").json()
        check("a post with too few points doesn't count",
              next(m for m in r["members"] if m["athlete_id"] == ALICE_ID)["completed"] == 1)

        alice.post(f"/groups/{other_id}/learning", json={**post, "topic": "Only in the other group"})
        r = alice.get(f"/groups/{group_id}/targets/{learning_id}/progress").json()
        check("a post in another group doesn't count here",
              next(m for m in r["members"] if m["athlete_id"] == ALICE_ID)["completed"] == 1)

        with Session(engine) as session:
            # Bob posts at 23:30 UTC on Sunday — already Monday morning in Tokyo, his week.
            sunday_late = week_start - timedelta(minutes=30)
            session.add(
                LearningPost(
                    group_id=group_id,
                    athlete_id=BOB_ID,
                    topic="Tokyo Monday",
                    points=["a", "b", "c"],
                    local_at=(sunday_late + timedelta(hours=9)).replace(tzinfo=None),
                    created_at=sunday_late,
                    updated_at=sunday_late,
                )
            )
            session.commit()
        # Read at a fixed moment — Monday 01:00 UTC, Monday 10:00 for him — so the check
        # doesn't depend on which side of a Tokyo midnight it happens to run.
        with Session(engine) as session:
            monday = week_start + timedelta(hours=1)
            at_monday = target_progress(
                session, session.get(Group, group_id), session.get(GroupTarget, learning_id), monday
            )
            history = target_history(
                session, session.get(Group, group_id), session.get(GroupTarget, learning_id), 3, monday
            )
        check("a post counts in the week of the author's own clock",
              next(m for m in at_monday.members if m.athlete_id == BOB_ID).completed == 1)
        check("history agrees", history.target_id == learning_id
              and next(m for m in history.weeks[0].members if m.athlete_id == BOB_ID).completed == 1)

        print("\nediting and deleting")
        r = alice.put(f"/groups/{group_id}/learning/{post_id}", json={**post, "topic": "Edited topic"})
        check("the author can edit", r.status_code == 200 and r.json()["topic"] == "Edited topic")
        check("and the time it counts in stays", r.json()["local_at"] == body["local_at"])
        check("someone else can't edit", bob.put(f"/groups/{group_id}/learning/{post_id}", json=post).status_code == 403)
        check("nor through another group", alice.put(f"/groups/{other_id}/learning/{post_id}", json=post).status_code == 404)
        check("someone else can't delete", bob.delete(f"/groups/{group_id}/learning/{post_id}").status_code == 403)

        print("\nfeed")
        with Session(engine) as session:
            session.add(
                Activity(
                    id=9_990_701,
                    owner_id=ALICE_ID,
                    name="Morning run",
                    sport_type="Run",
                    distance=5000,
                    moving_time=1800,
                    elapsed_time=1800,
                    total_elevation_gain=0.0,
                    start_date=now - timedelta(minutes=10),
                    start_date_local=(now - timedelta(minutes=10)).replace(tzinfo=None),
                    utc_offset=0,
                    raw_data={"id": 9_990_701},
                )
            )
            session.commit()
        feed = bob.get(f"/groups/{group_id}/feed", params={"limit": 50}).json()
        kinds = [item["kind"] for item in feed["items"]]
        check("posts and activities share the feed", "learning" in kinds and "activity" in kinds, str(kinds))
        times = [item["start_date"] for item in feed["items"]]
        check("newest first", times == sorted(times, reverse=True))
        edited = next(item for item in feed["items"] if item.get("post_id") == post_id)
        check("an edited post says so", edited["edited"] and edited["topic"] == "Edited topic")
        check("another group's posts stay there",
              all(item.get("topic") != "Only in the other group" for item in feed["items"]))

        page, seen = alice.get(f"/groups/{group_id}/feed", params={"limit": 2}).json(), []
        while True:
            seen += [(item["kind"], item.get("post_id") or item.get("activity_id")) for item in page["items"]]
            if not page["next_before"]:
                break
            page = alice.get(f"/groups/{group_id}/feed", params={"limit": 2, "before": page["next_before"]}).json()
        full = [(item["kind"], item.get("post_id") or item.get("activity_id"))
                for item in alice.get(f"/groups/{group_id}/feed", params={"limit": 50}).json()["items"]]
        check("paging two at a time sees every item once", seen == full, f"{len(seen)} items")

        check("the author can delete", alice.delete(f"/groups/{group_id}/learning/{post_id}").status_code == 204)
        alice.delete(f"/groups/{group_id}/learning/{thin['id']}")
        r = alice.get(f"/groups/{group_id}/targets/{learning_id}/progress").json()
        check("a deleted post stops counting",
              next(m for m in r["members"] if m["athlete_id"] == ALICE_ID)["completed"] == 0)

        print("\nannouncing")
        with Session(engine) as session:
            sample = LearningPost(group_id=group_id, athlete_id=ALICE_ID, topic="Topic", points=["one", "two"],
                                  local_at=now.replace(tzinfo=None))
            message = learning_service.message_for(sample, "Alice")
            payload = learning_service.push_payload(sample, "Alice")
        check("Telegram gets the topic and every point",
              message == "Alice learned something new\n\nTopic\n\n• one\n• two", repr(message))
        check("push opens the feed", payload["url"] == f"/groups/{group_id}/feed" and payload["body"] == "Topic")

        with Session(engine) as session:
            remaining = session.exec(select(GroupTarget).where(GroupTarget.group_id == group_id)).all()
        check("both targets still there", len(remaining) == 2)

        print("\nall learning checks passed\n")
    finally:
        cleanup()


if __name__ == "__main__":
    main()
