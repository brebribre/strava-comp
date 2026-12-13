from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status

from app.api.deps import CurrentAthlete, DbSession, MemberGroup
from app.schemas.groups import GroupCreate, GroupJoin, GroupMember, GroupRead
from app.schemas.feed import GroupFeed
from app.schemas.learning import LearningPostRead, LearningPostWrite
from app.schemas.integrations import TelegramSettings, TelegramTestResult
from app.schemas.summary import GroupSummary, GroupTrend
from app.schemas.report import TargetReportRead
from app.schemas.target import TargetHistory, TargetProgress, TargetRead, TargetWrite
from app.services import groups as groups_service
from app.services import learning as learning_service
from app.services import summary as summary_service
from app.services import notifications as notifications_service
from app.services import report as report_service
from app.services import target as target_service
from app.infra import telegram
from app.services.errors import GroupNotFound

router = APIRouter(prefix="/groups", tags=["groups"])


def _to_read(group, count: int) -> GroupRead:
    return GroupRead(
        id=group.id,
        name=group.name,
        invite_code=group.invite_code,
        created_by=group.created_by,
        created_at=group.created_at,
        member_count=count,
    )


@router.post(
    "",
    summary="Create a group",
    description="Creates a group with a random invite code and adds you as its first member.",
    response_model=GroupRead,
    status_code=status.HTTP_201_CREATED,
)
def create_group(body: GroupCreate, athlete: CurrentAthlete, session: DbSession) -> GroupRead:
    group = groups_service.create_group(session, body.name.strip(), athlete.athlete_id)
    return _to_read(group, groups_service.member_count(session, group.id))


@router.post(
    "/join",
    summary="Join a group by invite code",
    description="Idempotent — joining a group you are already in returns the group unchanged.",
    response_model=GroupRead,
)
def join_group(body: GroupJoin, athlete: CurrentAthlete, session: DbSession) -> GroupRead:
    try:
        group = groups_service.join_group(session, body.invite_code.strip(), athlete.athlete_id)
    except GroupNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="No group with that invite code"
        ) from None
    return _to_read(group, groups_service.member_count(session, group.id))


@router.get(
    "",
    summary="List your groups",
    response_model=list[GroupRead],
)
def list_groups(athlete: CurrentAthlete, session: DbSession) -> list[GroupRead]:
    return [
        _to_read(group, count)
        for group, count in groups_service.list_groups_for_athlete(session, athlete.athlete_id)
    ]


@router.get(
    "/{group_id}/members",
    summary="List group members",
    description="Members only — 403 if you don't belong to the group, 404 if it doesn't exist.",
    response_model=list[GroupMember],
)
def list_members(group: MemberGroup, session: DbSession) -> list[GroupMember]:
    return [
        GroupMember(athlete_id=athlete.athlete_id, name=athlete.name, joined_at=membership.joined_at)
        for athlete, membership in groups_service.list_members(session, group.id)
    ]


DAYS_QUERY = Query(
    default=30,
    ge=1,
    le=365,
    description="Window size in days. Defaults to 30; BACKFILL_DAYS bounds how much history exists.",
)


@router.get(
    "/{group_id}/summary",
    summary="Activity summary for every group member",
    description=(
        "Totals per member and per sport over the window. Members with no activities are "
        "included with zeroes, and members are ordered by moving time (most active first). "
        "Members only."
    ),
    response_model=GroupSummary,
)
def group_summary(group: MemberGroup, session: DbSession, days: int = DAYS_QUERY) -> GroupSummary:
    return summary_service.group_summary(session, group, days)


@router.get(
    "/{group_id}/trend",
    summary="Weekly activity trend per member",
    description="Same window, bucketed by week — for a comparison chart across members. Members only.",
    response_model=GroupTrend,
)
def group_trend(group: MemberGroup, session: DbSession, days: int = DAYS_QUERY) -> GroupTrend:
    return summary_service.group_trend(session, group, days)


@router.get(
    "/{group_id}/feed",
    summary="Group activity feed",
    description=(
        "Every member's activities, newest first — the group's shared timeline. Paginate by "
        "passing the previous response's `next_before` back as `?before=`; a null `next_before` "
        "means there is nothing older. Members only."
    ),
    response_model=GroupFeed,
)
def group_feed(
    group: MemberGroup,
    session: DbSession,
    limit: int = Query(default=30, ge=1, le=100),
    before: datetime | None = Query(default=None, description="Return activities started before this timestamp."),
) -> GroupFeed:
    return summary_service.group_feed(session, group, limit=limit, before=before)


def _target_or_404(session, group_id: int, target_id: int):
    target = target_service.get_target(session, group_id, target_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No such target")
    return target


@router.get(
    "/{group_id}/targets",
    summary="List the group's targets",
    description="Every target, running or not: training first, then oldest first. Members only.",
    response_model=list[TargetRead],
)
def list_targets(group: MemberGroup, session: DbSession) -> list[TargetRead]:
    return [target_service.to_read(target) for target in target_service.list_targets(session, group.id)]


@router.post(
    "/{group_id}/targets",
    summary="Add a target",
    description=(
        "A group can run several targets at once. `kind` decides what counts: Strava "
        "activities (`training`) or learning posts (`learning`). Any member may add one — "
        "the group decides together."
    ),
    response_model=TargetRead,
    status_code=status.HTTP_201_CREATED,
)
def create_target(body: TargetWrite, group: MemberGroup, session: DbSession) -> TargetRead:
    return target_service.to_read(target_service.create_target(session, group.id, body))


@router.get(
    "/{group_id}/targets/progress",
    summary="Progress on every current target",
    description=(
        "One entry per target that is running, upcoming, or ended less than a day ago (its "
        "final report is not out yet). Each counts the *current* period for every member, "
        "furthest-ahead first. Empty when there is nothing current."
    ),
    response_model=list[TargetProgress],
)
def current_progress(group: MemberGroup, session: DbSession) -> list[TargetProgress]:
    return target_service.current_progress(session, group)


@router.get("/{group_id}/targets/{target_id}", summary="Get one target", response_model=TargetRead)
def get_target(target_id: int, group: MemberGroup, session: DbSession) -> TargetRead:
    return target_service.to_read(_target_or_404(session, group.id, target_id))


@router.put(
    "/{group_id}/targets/{target_id}",
    summary="Change a target's terms",
    description="Its kind can't change: that is set when the target is created.",
    response_model=TargetRead,
)
def put_target(target_id: int, body: TargetWrite, group: MemberGroup, session: DbSession) -> TargetRead:
    target = _target_or_404(session, group.id, target_id)
    return target_service.to_read(target_service.update_target(session, target, body))


@router.delete(
    "/{group_id}/targets/{target_id}",
    summary="Remove a target",
    description="A target that has already ended keeps its final report.",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_target(target_id: int, group: MemberGroup, session: DbSession) -> None:
    target_service.delete_target(session, _target_or_404(session, group.id, target_id))


@router.get(
    "/{group_id}/targets/{target_id}/history",
    summary="Week-by-week progress against one target",
    description="Newest week first. Members only.",
    response_model=TargetHistory,
)
def target_history(
    target_id: int,
    group: MemberGroup,
    session: DbSession,
    weeks: int = Query(default=12, ge=1, le=52),
) -> TargetHistory:
    target = _target_or_404(session, group.id, target_id)
    return target_service.target_history(session, group, target, weeks=weeks)


@router.get(
    "/{group_id}/targets/{target_id}/progress",
    summary="How every member is tracking against one target",
    description="Counts the *current* period for every member, furthest-ahead first.",
    response_model=TargetProgress,
)
def target_progress(target_id: int, group: MemberGroup, session: DbSession) -> TargetProgress:
    target = _target_or_404(session, group.id, target_id)
    return target_service.target_progress(session, group, target)


@router.post(
    "/{group_id}/learning",
    summary="Share something you learned",
    description=(
        "A topic and 1–5 key points, posted to this group. It shows in the feed, goes to the "
        "group's Telegram chat, and notifies the other members. It counts for the group's "
        "learning targets in the week it is posted, on the author's own clock."
    ),
    response_model=LearningPostRead,
    status_code=status.HTTP_201_CREATED,
)
def create_learning_post(
    body: LearningPostWrite,
    group: MemberGroup,
    athlete: CurrentAthlete,
    session: DbSession,
    background: BackgroundTasks,
) -> LearningPostRead:
    post = learning_service.create_post(session, group, athlete, body)
    background.add_task(learning_service.announce_in_background, post.id)
    return learning_service.to_read(post, athlete.name)


def _own_post_or_error(session, group_id: int, post_id: int, athlete):
    post = learning_service.get_post(session, group_id, post_id)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No such post")
    if post.athlete_id != athlete.athlete_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the author can change a post")
    return post


@router.put(
    "/{group_id}/learning/{post_id}",
    summary="Edit your learning post",
    description="Only the words change; the week it counts in stays. Author only. Not re-announced.",
    response_model=LearningPostRead,
)
def update_learning_post(
    post_id: int,
    body: LearningPostWrite,
    group: MemberGroup,
    athlete: CurrentAthlete,
    session: DbSession,
) -> LearningPostRead:
    post = _own_post_or_error(session, group.id, post_id, athlete)
    return learning_service.to_read(learning_service.update_post(session, post, body), athlete.name)


@router.delete(
    "/{group_id}/learning/{post_id}",
    summary="Delete your learning post",
    description="It stops counting. Final reports already made keep the count they had. Author only.",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_learning_post(post_id: int, group: MemberGroup, athlete: CurrentAthlete, session: DbSession) -> None:
    learning_service.delete_post(session, _own_post_or_error(session, group.id, post_id, athlete))


@router.get(
    "/{group_id}/reports",
    summary="Final reports of the group's finished targets",
    description=(
        "Most recent first; empty until a target has ended and its report has been frozen "
        "(a day after the end date, or straight away when an ended target is replaced). "
        "Members only."
    ),
    response_model=list[TargetReportRead],
)
def list_reports(group: MemberGroup, session: DbSession) -> list[TargetReportRead]:
    return report_service.list_reports(session, group.id)


def _telegram_settings(session, group_id: int) -> TelegramSettings:
    """Always includes a pairing code, so the setup screen has something to show."""
    integration = notifications_service.get_integration(session, group_id)
    bot_username = None
    try:
        bot_username = telegram.get_me().get("username")
    except telegram.TelegramError:
        # A missing or broken token shouldn't stop the settings page rendering.
        pass

    return TelegramSettings(
        is_configured=bool(integration and integration.telegram_chat_id),
        chat_title=integration.telegram_chat_title if integration else None,
        pairing_code=notifications_service.issue_pairing_code(session, group_id),
        bot_username=bot_username,
    )


@router.get(
    "/{group_id}/telegram",
    summary="Telegram connection status and pairing code",
    response_model=TelegramSettings,
)
def get_telegram(group: MemberGroup, session: DbSession) -> TelegramSettings:
    return _telegram_settings(session, group.id)


@router.delete(
    "/{group_id}/telegram",
    summary="Disconnect the Telegram chat",
    response_model=TelegramSettings,
)
def delete_telegram(group: MemberGroup, session: DbSession) -> TelegramSettings:
    notifications_service.set_telegram_chat(session, group.id, None)
    return _telegram_settings(session, group.id)


@router.post(
    "/{group_id}/telegram/test",
    summary="Send a test message to the connected chat",
    description="Confirms the bot can post, without waiting for a workout.",
    response_model=TelegramTestResult,
)
def test_telegram(group: MemberGroup, session: DbSession) -> TelegramTestResult:
    integration = notifications_service.get_integration(session, group.id)
    chat_id = integration.telegram_chat_id if integration else None
    if chat_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No Telegram chat connected yet"
        )
    try:
        telegram.send_message(
            chat_id,
            f"Bruderbande is connected to {group.name}. Activities will show up here.",
        )
    except telegram.TelegramNotConfigured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The server has no Telegram bot token configured",
        ) from None
    except telegram.TelegramError as exc:
        # Telegram's own wording ("chat not found", "bot was kicked") is the useful part.
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from None
    return TelegramTestResult(sent=True, detail="Test message sent")
