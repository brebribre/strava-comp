"""The in-process scheduler: one background loop, run inside the API process.

A separate cron service would need its own copy of the database URL, the bot token and
the push keys. The backend already has all three and runs continuously, so the job lives
here. Every step it runs is idempotent and claimed in the database, so a restart, a
second replica or an overlapping run can't post a report twice.
"""

import asyncio
import logging

from sqlmodel import Session

from app.infra.db import engine

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 60 * 60
# Lets the app finish booting and pass its health check before the first run.
FIRST_RUN_DELAY_SECONDS = 60


def run_jobs() -> None:
    from app.services import report

    with Session(engine) as session:
        posted = report.run(session)
    if posted:
        logger.info("posted %s final report(s)", posted)


async def _loop() -> None:
    await asyncio.sleep(FIRST_RUN_DELAY_SECONDS)
    while True:
        try:
            # The job is synchronous database work; a thread keeps it off the event loop.
            await asyncio.to_thread(run_jobs)
        except Exception:  # noqa: BLE001 — one bad run must not end the loop
            logger.exception("scheduled jobs failed")
        await asyncio.sleep(INTERVAL_SECONDS)


def start_scheduler() -> asyncio.Task:
    logger.info("scheduler started: final reports every %s minutes", INTERVAL_SECONDS // 60)
    return asyncio.create_task(_loop())
