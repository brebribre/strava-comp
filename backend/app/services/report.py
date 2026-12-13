"""Final reports: what a target's members achieved, frozen once the target ends.

The job is in three parts, each safe to run any number of times:

1. `freeze_due` saves a report for every target that ended more than `GRACE` ago and has
   none yet. The grace period lets late Strava uploads and far-flung time zones finish
   their last day before anything is counted.
2. `announce_pending` posts every saved report that hasn't been posted, to the group's
   Telegram chat and to every member's phone.
3. `freeze_ended` does step 1 for a single target with no grace, and is called when a
   target that has already ended is about to be edited or removed — otherwise an edit in
   that day would change the terms it is reported against, or a delete erase it.

Training and learning targets share all of it; only what a member's detail lines are made
of differs (sports and time, or the topics they posted).
"""

import logging
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.infra import telegram
from app.models import Activity, Athlete, Group, GroupMembership, GroupTarget, LearningPost, TargetReport
from app.models.base import utcnow
from app.schemas.report import (
    MemberReport,
    PeriodResult,
    ReportResults,
    SportShare,
    TargetReportRead,
)
from app.schemas.target import TargetRules
from app.services.target import (
    LEARNING,
    REPORT_GRACE,
    Item,
    count_items,
    counted_seconds,
    fetch_items,
    in_window,
    label,
    local_time,
    owner_of,
    period_bounds,
)

logger = logging.getLogger(__name__)

# How long after a target's end the report waits before freezing. A day covers Strava
# uploads made the morning after, and the whole of Dec 31 everywhere on Earth.
GRACE = REPORT_GRACE


# ── Computing ────────────────────────────────────────────────────────────────


def _naive_utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(tzinfo=None)


def period_starts(target: GroupTarget) -> list[date]:
    """Every period the target covers, as start dates, oldest first.

    A period counts if any part of it is inside the window — the same rule the weekly
    progress uses for `in_scope`, so the report agrees with what people saw week by week.
    """
    end = _naive_utc(target.until)
    cursor, _ = period_bounds(target.period, _naive_utc(target.starts_at))
    starts: list[date] = []
    # Bounded so a far-future end with weekly periods can't spin.
    while cursor <= end and len(starts) < 1000:
        starts.append(cursor.date())
        _, cursor = period_bounds(target.period, cursor)
    return starts


def _longest_run(flags: list[bool]) -> int:
    best = current = 0
    for flag in flags:
        current = current + 1 if flag else 0
        best = max(best, current)
    return best


def build_results(session: Session, group: Group, target: GroupTarget) -> ReportResults:
    """Compute the report for this target from the activities as they are now."""
    rules = TargetRules.model_validate(target.rules)
    starts = period_starts(target)

    memberships = session.exec(
        select(GroupMembership, Athlete)
        .join(Athlete, Athlete.athlete_id == GroupMembership.athlete_id)
        .where(GroupMembership.group_id == group.id)
        .order_by(GroupMembership.joined_at)
    ).all()
    member_ids = [athlete.athlete_id for _, athlete in memberships]

    grouped: dict[tuple[int, date], list[Item]] = defaultdict(list)
    # `in_window` cuts the exact edges on each member's own clock.
    for item in fetch_items(session, target, member_ids, target.starts_at, target.until):
        if not in_window(item, target):
            continue
        period_start, _ = period_bounds(target.period, local_time(item))
        grouped[(owner_of(item), period_start.date())].append(item)

    members: list[MemberReport] = []
    for membership, athlete in memberships:
        joined_period, _ = period_bounds(target.period, _naive_utc(membership.joined_at))
        mine = [start for start in starts if start >= joined_period.date()]
        if not mine:
            # Joined after the target ended: there is nothing to report on.
            continue

        counts = {start: count_items(target, grouped.get((athlete.athlete_id, start), []), rules) for start in mine}
        periods = [
            PeriodResult(start=start, count=n, hit=n >= target.count) for start, n in counts.items()
        ]
        done = [item for start in mine for item in grouped.get((athlete.athlete_id, start), [])]

        activities = [item for item in done if isinstance(item, Activity)]
        posts = sorted((item for item in done if isinstance(item, LearningPost)), key=local_time)

        by_sport: dict[str, list[Activity]] = defaultdict(list)
        for item in activities:
            by_sport[item.sport_type or "Workout"].append(item)
        sports = sorted(
            (
                SportShare(
                    sport_type=sport,
                    activity_count=len(items),
                    seconds=sum(counted_seconds(item) for item in items),
                )
                for sport, items in by_sport.items()
            ),
            key=lambda share: share.seconds,
            reverse=True,
        )

        hits = sum(1 for period in periods if period.hit)
        best = max(periods, key=lambda period: period.count)  # max keeps the earliest tie
        members.append(
            MemberReport(
                athlete_id=athlete.athlete_id,
                name=athlete.name,
                rank=0,
                periods_in_scope=len(periods),
                periods_hit=hits,
                hit_rate=round(hits / len(periods), 4),
                best_streak=_longest_run([period.hit for period in periods]),
                missed=[period.start for period in periods if not period.hit],
                sessions=sum(period.count for period in periods),
                activity_count=len(done),
                seconds=sum(counted_seconds(item) for item in activities),
                sports=sports,
                topics=[post.topic for post in posts],
                best_period=best if best.count > 0 else None,
                periods=periods,
            )
        )

    # Ranked on how reliably the target was kept, then on how much was done. People who
    # are level on all of that share a place.
    def standing(member: MemberReport) -> tuple:
        return (-member.hit_rate, -member.periods_hit, -member.sessions)

    members.sort(key=lambda member: (*standing(member), -member.seconds, member.name))
    for index, member in enumerate(members):
        tied = index > 0 and standing(members[index - 1]) == standing(member)
        member.rank = members[index - 1].rank if tied else index + 1

    pooled = sum(member.periods_in_scope for member in members)
    return ReportResults(
        group_name=group.name,
        periods_total=len(starts),
        group_hit_rate=round(sum(m.periods_hit for m in members) / pooled, 4) if pooled else 0.0,
        members=members,
    )


# ── Freezing ─────────────────────────────────────────────────────────────────


def _exists(session: Session, target: GroupTarget) -> bool:
    return (
        session.exec(
            select(TargetReport.id).where(
                TargetReport.target_id == target.id,
                TargetReport.starts_at == target.starts_at,
                TargetReport.until == target.until,
            )
        ).first()
        is not None
    )


def _freeze(session: Session, target: GroupTarget) -> TargetReport | None:
    """Save this target's report. None if it was already saved (by now, or by a rival run)."""
    if _exists(session, target):
        return None
    group = session.get(Group, target.group_id)
    if group is None:
        return None

    results = build_results(session, group, target)
    report = TargetReport(
        group_id=target.group_id,
        target_id=target.id,
        kind=target.kind,
        name=target.name,
        count=target.count,
        period=target.period,
        starts_at=target.starts_at,
        until=target.until,
        rules=target.rules,
        results=results.model_dump(mode="json"),
    )
    session.add(report)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return None
    session.refresh(report)
    logger.info("froze final report %s for target %s", report.id, target.id)
    return report


def freeze_ended(session: Session, target: GroupTarget, now: datetime | None = None) -> TargetReport | None:
    """Freeze this target now, without the grace period, if it has already ended.

    For the moment just before that target is edited or deleted. A target that is still
    running is being adjusted, not finished, and gets no report.
    """
    now = now or utcnow()
    if now <= target.until:
        return None
    return _freeze(session, target)


def freeze_due(session: Session, now: datetime | None = None) -> list[TargetReport]:
    """Freeze every target whose end, plus the grace period, has passed."""
    now = now or utcnow()
    due = session.exec(select(GroupTarget).where(GroupTarget.until <= now - GRACE)).all()
    return [report for target in due if (report := _freeze(session, target)) is not None]


# ── Reading ──────────────────────────────────────────────────────────────────


def to_read(report: TargetReport) -> TargetReportRead:
    return TargetReportRead(
        id=report.id,
        group_id=report.group_id,
        target_id=report.target_id,
        kind=report.kind,
        name=report.name,
        count=report.count,
        period=report.period,
        starts_at=report.starts_at,
        until=report.until,
        rules=TargetRules.model_validate(report.rules),
        created_at=report.created_at,
        posted_at=report.posted_at,
        **ReportResults.model_validate(report.results).model_dump(),
    )


def list_reports(session: Session, group_id: int) -> list[TargetReportRead]:
    """Every finished target of the group, most recent first."""
    reports = session.exec(
        select(TargetReport)
        .where(TargetReport.group_id == group_id)
        .order_by(TargetReport.until.desc(), TargetReport.id.desc())
    ).all()
    return [to_read(report) for report in reports]


# ── Announcing ───────────────────────────────────────────────────────────────


def _unit(period: str, n: int) -> str:
    return f"{period}{'' if n == 1 else 's'}"


def _distinct(report: TargetReportRead) -> bool:
    """Does the report need saying which target it is? Not for a plain training target —
    the kind every group had before there were others, whose message stays as it was."""
    return report.kind == LEARNING or bool(report.name)


def _what(report: TargetReportRead, n: int) -> str:
    noun = "post" if report.kind == LEARNING else "session"
    return f"{n} {noun}{'' if n == 1 else 's'}"


def caption_for(report: TargetReportRead) -> str:
    """The text under the image in Telegram: the standings, readable without the picture."""
    window = f"{report.starts_at:%b %-d} – {report.until:%b %-d, %Y}"
    title = f"Final report · {report.group_name}"
    if _distinct(report):
        title += f" · {label(report.kind, report.name)}"
    lines = [title, window, ""]
    for member in report.members:
        lines.append(
            f"{member.rank}. {member.name} — {member.periods_hit}/{member.periods_in_scope} "
            f"{_unit(report.period, member.periods_in_scope)} ({round(member.hit_rate * 100)}%), "
            f"{_what(report, member.sessions)}"
        )
    lines += ["", f"Together: {round(report.group_hit_rate * 100)}% of {report.period}s hit"]
    return "\n".join(lines)


def push_payload(report: TargetReportRead) -> dict:
    leader = report.members[0] if report.members else None
    body = (
        f"{leader.name} hit {leader.periods_hit} of {leader.periods_in_scope} "
        f"{_unit(report.period, leader.periods_in_scope)}. See how everyone did."
        if leader
        else "See how everyone did."
    )
    return {
        "title": (
            f"{report.group_name}: the {label(report.kind, report.name)} report is in"
            if _distinct(report)
            else f"{report.group_name}: the final report is in"
        ),
        "body": body,
        "url": f"/groups/{report.group_id}/summary",
    }


def _claim(session: Session, report: TargetReport) -> bool:
    """Mark the report posted before posting it. False if another run got there first.

    A conditional update rather than read-then-write, so two runs can't both see it unposted.
    """
    result = session.exec(
        update(TargetReport)
        .where(TargetReport.id == report.id, TargetReport.posted_at.is_(None))
        .values(posted_at=utcnow())
    )
    session.commit()
    return result.rowcount == 1


def _render(report: TargetReport) -> tuple[TargetReportRead, bytes, str]:
    # Imported here: the renderer pulls in Pillow and fonts, which nothing else needs.
    from app.services.report_card import render_report_card

    read = to_read(report)
    return read, render_report_card(read), caption_for(read)


def announce(session: Session, report: TargetReport) -> bool:
    """Post one report to the group's Telegram chat and every member's phone.

    False if it had already been posted. A failed send is logged and not retried: the
    report itself is safe in the database and on the group page either way.
    """
    from app.services import notifications, push

    if not _claim(session, report):
        return False
    read, image, caption = _render(report)

    integration = notifications.get_integration(session, report.group_id)
    if integration and integration.telegram_chat_id:
        try:
            telegram.send_photo(integration.telegram_chat_id, image, caption, filename="report.png")
        except telegram.TelegramError as exc:
            logger.warning("telegram report failed for group %s: %s", report.group_id, exc)

    try:
        push.send_to_athletes(session, push.members_of(session, report.group_id), push_payload(read))
    except Exception:  # noqa: BLE001 — a push failure must not stop the other groups' reports
        logger.exception("push report failed for group %s", report.group_id)
    return True


def announce_pending(session: Session) -> int:
    pending = session.exec(select(TargetReport).where(TargetReport.posted_at.is_(None))).all()
    return sum(1 for report in pending if announce(session, report))


def run(session: Session, now: datetime | None = None) -> int:
    """One pass of the job. Returns how many reports were posted."""
    freeze_due(session, now)
    return announce_pending(session)


def preview(session: Session, group_id: int, out_dir: Path, target_id: int | None = None) -> list[Path]:
    """Write the report each of the group's targets would get, without saving or sending.

    Works on targets that are still running too, which is how a report is checked before
    the real one is due. Pass `target_id` for just one.
    """
    group = session.get(Group, group_id)
    if group is None:
        raise LookupError(f"no group {group_id}")
    targets = session.exec(select(GroupTarget).where(GroupTarget.group_id == group_id)).all()
    if target_id is not None:
        targets = [target for target in targets if target.id == target_id]
    if not targets:
        raise LookupError(f"group {group_id} has no such target")

    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for target in targets:
        transient = TargetReport(
            id=0,
            group_id=group_id,
            target_id=target.id,
            kind=target.kind,
            name=target.name,
            count=target.count,
            period=target.period,
            starts_at=target.starts_at,
            until=target.until,
            rules=target.rules,
            results=build_results(session, group, target).model_dump(mode="json"),
            created_at=utcnow(),
        )
        read, image, caption = _render(transient)
        stem = f"report-group-{group_id}-target-{target.id}"
        image_path = out_dir / f"{stem}.png"
        image_path.write_bytes(image)
        (out_dir / f"{stem}.txt").write_text(f"{caption}\n\n--- push ---\n{push_payload(read)}\n")
        written.append(image_path)
    return written
