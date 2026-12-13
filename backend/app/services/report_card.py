"""The final report as an image, for the group's Telegram chat.

Same canvas, palette, type and footer as the activity share card, so the two read as one
app in a chat. The height grows with the number of members.
"""

import io
import re
from datetime import date

from PIL import Image, ImageDraw

from app.schemas.report import MemberReport, TargetReportRead
from app.services.share_card import (
    BG,
    INK,
    INK_MUTED,
    LINE,
    PAD,
    WIDTH,
    _ellipsize,
    _font,
    _paste_mark,
    _wordmark,
)

MIN_HEIGHT = 1350
HEADER_HEIGHT = 560
MEMBER_HEIGHT = 330
FOOTER_HEIGHT = 150

# A period with some training that fell short: between a hit and nothing at all.
PARTIAL = (82, 82, 82)
MAX_MISSED_LISTED = 3


def _plural(word: str, n: int) -> str:
    return word if n == 1 else f"{word}s"


def _day(value: date) -> str:
    return f"{value:%b} {value.day}"


def _hours(seconds: int) -> str:
    hours = seconds / 3600
    if hours >= 10:
        return f"{round(hours)} h"
    whole, minutes = divmod(round(seconds / 60), 60)
    return f"{whole}h {minutes}m" if whole else f"{minutes}m"


def _sport_name(sport_type: str) -> str:
    """"WeightTraining" → "Weight Training"."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", sport_type)


def _terms(report: TargetReportRead) -> str:
    rules = report.rules
    if report.kind == "learning":
        return f"{report.count} per {report.period} · {rules.min_points}+ points"
    minutes = {rule.min_minutes for rule in rules.sports.values() if rule.min_minutes}
    bar = (
        f"{rules.default_min_minutes} min"
        if minutes <= {rules.default_min_minutes}
        else f"{min(minutes | {rules.default_min_minutes})}+ min"
    )
    return f"{report.count} per {report.period} · {bar}"


def _learning_lines(member: MemberReport, period: str) -> list[str]:
    """A learning target has no time or sports: its record is what was learned."""
    lines = [
        f"{member.sessions} {_plural('post', member.sessions)}"
        f" · best streak {member.best_streak} {_plural(period, member.best_streak)}"
    ]
    # The count is on the line above; a long topic is cut off at the edge anyway.
    if member.topics:
        lines.append(f"Latest: {member.topics[-1]}")
    else:
        lines.append("No posts")
    lines.append(_record_line(member, period))
    return lines


def _record_line(member: MemberReport, period: str) -> str:
    parts = []
    if member.best_period is not None:
        parts.append(f"Best {period}: {member.best_period.count} ({_day(member.best_period.start)})")
    if not member.missed:
        parts.append(f"Never missed a {period}")
    elif len(member.missed) <= MAX_MISSED_LISTED:
        parts.append("Missed " + ", ".join(_day(start) for start in member.missed))
    else:
        parts.append(f"Missed {len(member.missed)} {_plural(period, len(member.missed))}")
    return " · ".join(parts)


def _detail_lines(member: MemberReport, period: str) -> list[str]:
    lines = [
        f"{member.sessions} {_plural('session', member.sessions)} · {_hours(member.seconds)}"
        f" · best streak {member.best_streak} {_plural(period, member.best_streak)}"
    ]

    total = sum(share.seconds for share in member.sports) or 1
    if member.sports:
        lines.append(
            " · ".join(
                f"{_sport_name(share.sport_type)} {round(share.seconds / total * 100)}%"
                for share in member.sports[:3]
            )
        )
    else:
        lines.append("No activities")

    lines.append(_record_line(member, period))
    return lines


def _draw_strip(draw: ImageDraw.ImageDraw, member: MemberReport, top: int) -> None:
    """One cell per period: filled for a hit, grey for a try that fell short, dark for none."""
    count = len(member.periods)
    if not count:
        return
    gap = 6 if count <= 30 else 2
    width = (WIDTH - PAD * 2 - gap * (count - 1)) / count
    for index, period in enumerate(member.periods):
        left = PAD + index * (width + gap)
        fill = INK if period.hit else PARTIAL if period.count else LINE
        draw.rounded_rectangle(
            [left, top, left + width, top + 36], radius=min(6, width / 3), fill=fill
        )


def render_report_card(report: TargetReportRead) -> bytes:
    height = max(MIN_HEIGHT, HEADER_HEIGHT + len(report.members) * MEMBER_HEIGHT + FOOTER_HEIGHT + 40)
    image = Image.new("RGB", (WIDTH, height), BG)
    draw = ImageDraw.Draw(image)
    inner = WIDTH - PAD * 2

    # ── Header ──
    kind = report.name or ("Learning" if report.kind == "learning" else "")
    draw.text(
        (PAD, PAD),
        f"FINAL REPORT · {kind.upper()}" if kind else "FINAL REPORT",
        font=_font(30, 500),
        fill=INK_MUTED,
    )
    draw.text(
        (PAD, PAD + 50),
        _ellipsize(report.group_name, _font(66, 700), inner),
        font=_font(66, 700),
        fill=INK,
    )
    draw.text(
        (PAD, PAD + 140),
        f"{_day(report.starts_at.date())} – {_day(report.until.date())}, {report.until:%Y}"
        f" · {_terms(report)}",
        font=_font(32, 400),
        fill=INK_MUTED,
    )

    big = _font(120, 800)
    percent = f"{round(report.group_hit_rate * 100)}%"
    draw.text((PAD, PAD + 220), percent, font=big, fill=INK)
    draw.text(
        (PAD + big.getlength(percent) + 28, PAD + 282),
        f"of {report.period}s hit, together",
        font=_font(34, 500),
        fill=INK_MUTED,
    )

    top = HEADER_HEIGHT - 40
    draw.line([PAD, top, WIDTH - PAD, top], fill=LINE, width=2)

    # ── One block per member, ranked ──
    rank_font = _font(44, 700)
    name_font = _font(44, 700)
    score_font = _font(40, 600)
    detail_font = _font(30, 400)
    for index, member in enumerate(report.members):
        y = HEADER_HEIGHT + index * MEMBER_HEIGHT

        score = (
            f"{member.periods_hit}/{member.periods_in_scope} "
            f"{_plural(report.period, member.periods_in_scope)}"
        )
        score_width = score_font.getlength(score)
        draw.text((PAD, y), str(member.rank), font=rank_font, fill=INK_MUTED)
        draw.text(
            (PAD + 64, y),
            _ellipsize(member.name, name_font, int(inner - 64 - score_width - 32)),
            font=name_font,
            fill=INK,
        )
        draw.text((WIDTH - PAD - score_width, y + 4), score, font=score_font, fill=INK)

        _draw_strip(draw, member, y + 82)

        details = (
            _learning_lines(member, report.period)
            if report.kind == "learning"
            else _detail_lines(member, report.period)
        )
        for line_index, line in enumerate(details):
            draw.text(
                (PAD, y + 150 + line_index * 44),
                _ellipsize(line, detail_font, inner),
                font=detail_font,
                fill=INK_MUTED,
            )

    # ── Footer: the mark, then the wordmark ──
    footer_top = height - FOOTER_HEIGHT
    draw.line([PAD, footer_top, WIDTH - PAD, footer_top], fill=LINE, width=2)
    mark_size = 64
    mark_top = footer_top + 40
    wordmark_x = PAD + mark_size + 24 if _paste_mark(image, PAD, mark_top, mark_size) else PAD
    _wordmark(draw, wordmark_x, mark_top + 14, 30)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
