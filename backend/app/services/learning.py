"""Learning posts: something a member learned, shared with one group.

A post is a topic and a few key points. It shows in the group's feed, goes to the group's
Telegram chat as text, and buzzes the other members' phones. A learning target counts the
posts made in its group, in the week each was posted, on the author's own clock.
"""

import logging
from datetime import timedelta

from sqlmodel import Session, select

from app.infra import telegram
from app.infra.db import engine
from app.models import Athlete, Group, LearningPost
from app.models.base import utcnow
from app.schemas.learning import LearningPostRead, LearningPostWrite

logger = logging.getLogger(__name__)


def get_post(session: Session, group_id: int, post_id: int) -> LearningPost | None:
    """The post, if it was made in this group — ids are global, groups are not."""
    post = session.get(LearningPost, post_id)
    return post if post is not None and post.group_id == group_id else None


def to_read(post: LearningPost, author_name: str) -> LearningPostRead:
    return LearningPostRead(
        id=post.id,
        group_id=post.group_id,
        athlete_id=post.athlete_id,
        athlete_name=author_name,
        topic=post.topic,
        points=list(post.points),
        local_at=post.local_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
    )


def create_post(
    session: Session, group: Group, athlete: Athlete, data: LearningPostWrite
) -> LearningPost:
    now = utcnow()
    # Where the post sits on the author's calendar: the same offset their weekly progress
    # is read on (their latest Strava activity's), so a post made late on Sunday lands in
    # the week their progress card is showing, never the one either side of it.
    offset = athlete.utc_offset or 0
    post = LearningPost(
        group_id=group.id,
        athlete_id=athlete.athlete_id,
        topic=data.topic,
        points=data.points,
        local_at=now.replace(tzinfo=None) + timedelta(seconds=offset),
        created_at=now,
        updated_at=now,
    )
    session.add(post)
    session.commit()
    session.refresh(post)
    return post


def update_post(session: Session, post: LearningPost, data: LearningPostWrite) -> LearningPost:
    """Change the words. The time it was posted, and so the week it counts in, stays."""
    post.topic = data.topic
    post.points = data.points
    post.updated_at = utcnow()
    session.add(post)
    session.commit()
    session.refresh(post)
    return post


def delete_post(session: Session, post: LearningPost) -> None:
    session.delete(post)
    session.commit()


def list_posts(
    session: Session, group_id: int, member_ids: list[int], limit: int, before=None
) -> list[LearningPost]:
    """The group's posts by current members, newest first, for the feed."""
    if not member_ids:
        return []
    statement = (
        select(LearningPost)
        .where(LearningPost.group_id == group_id, LearningPost.athlete_id.in_(member_ids))
        .order_by(LearningPost.created_at.desc(), LearningPost.id.desc())
        .limit(limit)
    )
    if before is not None:
        statement = statement.where(LearningPost.created_at < before)
    return list(session.exec(statement).all())


# ── Announcing ───────────────────────────────────────────────────────────────


def message_for(post: LearningPost, author_name: str) -> str:
    """The Telegram message: plain text, so whatever was typed arrives as typed."""
    points = "\n".join(f"• {point}" for point in post.points)
    return f"{author_name} learned something new\n\n{post.topic}\n\n{points}"


def push_payload(post: LearningPost, author_name: str) -> dict:
    return {
        "title": f"{author_name} learned something new",
        "body": post.topic,
        "url": f"/groups/{post.group_id}/feed",
    }


def announce(session: Session, post_id: int) -> None:
    """Post to the group's Telegram chat and push to every other member.

    Runs once, right after the post is created; edits are not re-announced. A failed send
    is logged, not retried: the post itself is safe and in the feed either way.
    """
    from app.services import notifications, push

    post = session.get(LearningPost, post_id)
    if post is None:
        return
    author = session.get(Athlete, post.athlete_id)
    name = author.name if author else "Someone"

    integration = notifications.get_integration(session, post.group_id)
    if integration and integration.telegram_chat_id:
        try:
            telegram.send_message(integration.telegram_chat_id, message_for(post, name))
        except telegram.TelegramError as exc:
            logger.warning("telegram learning post %s failed: %s", post.id, exc)

    others = [athlete_id for athlete_id in push.members_of(session, post.group_id) if athlete_id != post.athlete_id]
    if others:
        try:
            push.send_to_athletes(session, others, push_payload(post, name))
        except Exception:  # noqa: BLE001 — a push failure must not surface to the author
            logger.exception("push for learning post %s failed", post.id)


def announce_in_background(post_id: int) -> None:
    """Entry point for FastAPI BackgroundTasks — owns its own DB session."""
    try:
        with Session(engine) as session:
            announce(session, post_id)
    except Exception:  # noqa: BLE001 - background task must not crash the worker
        logger.exception("announcing learning post %s failed", post_id)
