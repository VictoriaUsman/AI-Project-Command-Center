from __future__ import annotations

import logging

import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)


class CommandCenterScheduler:
    def __init__(self, orchestrator, config: dict):
        self.orchestrator = orchestrator
        self.config = config
        tz = pytz.timezone(config["project"].get("timezone", "UTC"))
        self.scheduler = AsyncIOScheduler(timezone=tz)

    def start(self):
        sched = self.config.get("schedule", {})

        self.scheduler.add_job(
            self._run_daily_scan,
            CronTrigger.from_crontab(sched.get("daily_scan", "0 8 * * 1-5")),
            id="daily_scan",
            name="Daily Project Scan",
            replace_existing=True,
            misfire_grace_time=600,
        )

        self.scheduler.add_job(
            self._run_meeting_briefs,
            CronTrigger.from_crontab(sched.get("meeting_brief", "30 7 * * 1-5")),
            id="meeting_brief",
            name="Morning Meeting Briefs",
            replace_existing=True,
            misfire_grace_time=600,
        )

        self.scheduler.start()
        logger.info(
            "Scheduler started. Next daily_scan: %s | Next meeting_brief: %s",
            self.scheduler.get_job("daily_scan").next_run_time,
            self.scheduler.get_job("meeting_brief").next_run_time,
        )

    def stop(self):
        self.scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")

    async def _run_daily_scan(self):
        logger.info("Running daily project scan...")
        try:
            report = await self.orchestrator.run_daily_scan()
            logger.info(
                "Scan complete — %d blockers | %d risks | %d priorities",
                len(report.blockers),
                len(report.risks),
                len(report.next_priorities),
            )
        except Exception as exc:
            logger.error("Daily scan failed: %s", exc, exc_info=True)

    async def _run_meeting_briefs(self):
        logger.info("Generating morning meeting briefs...")
        from agents.meeting_brief import MeetingBriefAgent

        try:
            snapshot = await self.orchestrator._gather_snapshot_only()
            meetings = [e for e in snapshot.calendar_events if e.is_standup or e.is_review]
            if not meetings:
                logger.info("No standups or reviews found today.")
                return

            agent = MeetingBriefAgent(self.orchestrator.client, self.config.get("ai", {}))
            for event in meetings:
                brief = await agent.generate(event, snapshot)
                if brief:
                    logger.info("Brief for '%s':\n%s", event.title, brief)
        except Exception as exc:
            logger.error("Meeting briefs failed: %s", exc, exc_info=True)
