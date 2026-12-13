"""Demo account checkpoint: the dev sign-in is shut where it should be, and the demo it
builds is complete, repeatable and confined to its own data.

Run with:  .venv/bin/python -m scripts.check_demo
"""

from fastapi.testclient import TestClient
from sqlmodel import Session, func, select

from app.api.routes import auth as auth_routes
from app.infra.db import engine
from app.main import app
from app.models import Activity, Athlete, Group, LearningPost
from app.models.report import TargetReport
from app.models.target import GroupTarget
from app.services import demo
from app.services import target as target_service

settings = auth_routes.settings


def check(label: str, condition: bool, detail: str = "") -> None:
    assert condition, f"{label} FAILED {detail}"
    print(f"  ok  {label}")


def count(session: Session, model, *where) -> int:
    return session.exec(select(func.count()).select_from(model).where(*where)).one()


def outside_demo(session: Session) -> dict[str, int]:
    """Row counts of everything that isn't the demo's, to prove it is left alone."""
    ids = [person.id for person in demo.PEOPLE]
    demo_groups = select(Group.id).where(Group.created_by.in_(ids))
    return {
        "athletes": count(session, Athlete, Athlete.athlete_id.not_in(ids)),
        "activities": count(session, Activity, Activity.owner_id.not_in(ids)),
        "groups": count(session, Group, Group.id.not_in(demo_groups)),
        "posts": count(session, LearningPost, LearningPost.group_id.not_in(demo_groups)),
    }


def demo_login_status(enabled: bool, secure: bool) -> int:
    original = (settings.dev_login_enabled, settings.cookie_secure)
    settings.dev_login_enabled, settings.cookie_secure = enabled, secure
    try:
        with TestClient(app) as client:
            response = client.post("/auth/dev/demo")
            if response.status_code == 200:
                me = client.get("/me")
                check("the demo session signs in as the demo athlete",
                      me.status_code == 200 and me.json()["athlete_id"] == demo.DEMO_ATHLETE_ID)
            return response.status_code
    finally:
        settings.dev_login_enabled, settings.cookie_secure = original


def main() -> None:
    print("\nthe dev sign-in is shut by default and in production")
    check("off unless DEV_LOGIN_ENABLED", demo_login_status(enabled=False, secure=False) == 404)
    check("off on a secure-cookie deployment, even if enabled",
          demo_login_status(enabled=True, secure=True) == 404)

    with Session(engine) as session:
        before = outside_demo(session)

    print("\nthe demo builds, signs in, and leaves real data alone")
    check("on when enabled locally", demo_login_status(enabled=True, secure=False) == 200)

    with Session(engine) as session:
        demo.reset(session)  # a second build replaces the first rather than adding to it
        check("real data untouched", outside_demo(session) == before, str(outside_demo(session)))

        ids = [person.id for person in demo.PEOPLE]
        groups = session.exec(select(Group).where(Group.created_by.in_(ids))).all()
        check("exactly the two demo groups, after two builds",
              sorted(group.name for group in groups) == ["Book Club", "Demo Crew"])
        crew = next(group for group in groups if group.name == "Demo Crew")

        check("months of activities for everyone",
              all(count(session, Activity, Activity.owner_id == person.id) > 20 for person in demo.PEOPLE))
        check("learning posts in the feed", count(session, LearningPost, LearningPost.group_id == crew.id) >= 5)

        targets = session.exec(select(GroupTarget).where(GroupTarget.group_id == crew.id)).all()
        check("a training and a learning target running, one ended, one upcoming",
              sorted(t.kind for t in targets) == ["learning", "training", "training", "training"])

        progress = target_service.current_progress(session, crew)
        running = [item for item in progress if not item.is_pending]
        check("progress covers all four members on both running targets",
              len(running) == 2 and all(len(item.members) == 4 for item in running))

        report = session.exec(select(TargetReport).where(TargetReport.group_id == crew.id)).one()
        check("the ended target has a final report with every member in it",
              len(report.results["members"]) == 4 and report.results["group_hit_rate"] > 0)

    print("\nall demo checks passed")


if __name__ == "__main__":
    main()
