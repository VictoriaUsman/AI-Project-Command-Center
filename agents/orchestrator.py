from __future__ import annotations

import asyncio
import logging
from datetime import datetime

import anthropic

from connectors.gcal_connector import GCalConnector
from connectors.github_connector import GitHubConnector
from connectors.gmail_connector import GmailConnector
from connectors.jira_connector import JiraConnector
from connectors.notion_connector import NotionConnector
from connectors.slack_connector import SlackConnector
from models.snapshot import (
    CalendarEvent, EmailThread, JiraTicket, NotionPage,
    ProjectHealthReport, ProjectSnapshot, PullRequest, SlackMessage,
)
from agents.blocker_detector import BlockerDetector
from agents.summarizer import ProjectSummarizer
from agents.risk_escalator import RiskEscalator
from agents.follow_up import FollowUpAgent
from reports.health_report import HealthReportBuilder

logger = logging.getLogger(__name__)


class ProjectOrchestrator:
    def __init__(self, config: dict, client: anthropic.AsyncAnthropic):
        self.config = config
        self.client = client
        cc = config.get("connectors", {})
        self.connectors = {
            "github": GitHubConnector(cc.get("github", {})),
            "jira": JiraConnector(cc.get("jira", {})),
            "slack": SlackConnector(cc.get("slack", {})),
            "gcal": GCalConnector(cc.get("google_calendar", {})),
            "notion": NotionConnector(cc.get("notion", {})),
            "gmail": GmailConnector(cc.get("gmail", {})),
        }

    async def run_daily_scan(self) -> ProjectHealthReport:
        logger.info("Starting daily project scan for '%s'", self.config["project"]["name"])

        snapshot = await self._gather_snapshot_only()

        ai_cfg = self.config.get("ai", {})
        detector = BlockerDetector(self.client, ai_cfg)
        summarizer = ProjectSummarizer(self.client, ai_cfg)
        escalator = RiskEscalator(self.client, ai_cfg)

        blockers, summary, risks = await asyncio.gather(
            detector.detect(snapshot),
            summarizer.summarize(snapshot),
            escalator.analyze(snapshot),
        )

        # Enrich risk analysis with detected blockers
        if blockers:
            risks = await escalator.analyze(snapshot, blockers)

        owners: dict[str, list[str]] = {}
        for b in blockers:
            owners.setdefault(b.owner, []).append(b.description)

        builder = HealthReportBuilder()
        report = ProjectHealthReport(
            snapshot=snapshot,
            blockers=blockers,
            risks=risks,
            completed_items=summary.get("completed", []),
            in_progress_items=summary.get("in_progress", []),
            next_priorities=summary.get("next_priorities", []),
            owners_to_notify=owners,
            generated_at=datetime.utcnow(),
        )
        report.report_markdown = builder.build_markdown(report)

        dry_run = self.config.get("reports", {}).get("dry_run", True)

        if self.config.get("reports", {}).get("send_to_slack"):
            await self._post_report_to_slack(report, dry_run)

        follow_up = FollowUpAgent(self.client, self.config, self.connectors["slack"])
        await follow_up.send_reminders(owners)

        critical_risks = [r for r in risks if r.severity in ("high", "critical")]
        if critical_risks:
            lead = self.config["project"].get("lead_slack_id", "")
            await escalator.escalate(critical_risks, lead, self.connectors["slack"], dry_run=dry_run)

        logger.info(
            "Scan complete — %d blockers, %d risks, %d priorities",
            len(blockers), len(risks), len(report.next_priorities),
        )
        return report

    async def _gather_snapshot_only(self) -> ProjectSnapshot:
        results = await asyncio.gather(
            *[c.safe_fetch() for c in self.connectors.values()]
        )
        raw = dict(zip(self.connectors.keys(), results))
        return self._build_snapshot(raw)

    def _build_snapshot(self, raw: dict) -> ProjectSnapshot:
        def _parse(cls, items):
            out = []
            for item in items:
                try:
                    out.append(cls(**item))
                except Exception as exc:
                    logger.warning("Could not parse %s item: %s | %s", cls.__name__, item, exc)
            return out

        return ProjectSnapshot(
            captured_at=datetime.utcnow(),
            project_name=self.config["project"]["name"],
            pull_requests=_parse(PullRequest, raw.get("github", {}).get("pull_requests", [])),
            jira_tickets=_parse(JiraTicket, raw.get("jira", {}).get("tickets", [])),
            slack_messages=_parse(SlackMessage, raw.get("slack", {}).get("messages", [])),
            calendar_events=_parse(CalendarEvent, raw.get("gcal", {}).get("events", [])),
            notion_pages=_parse(NotionPage, raw.get("notion", {}).get("pages", [])),
            email_threads=_parse(EmailThread, raw.get("gmail", {}).get("threads", [])),
        )

    async def _post_report_to_slack(self, report: ProjectHealthReport, dry_run: bool) -> None:
        channel = self.config["project"].get("slack_alert_channel", "#general")
        builder = HealthReportBuilder()
        blocks = builder.build_slack_blocks(report)
        slack = self.connectors["slack"]
        await slack.post_message(
            channel=channel,
            text=f"Project Health Report — {report.snapshot.project_name}",
            blocks=blocks,
            dry_run=dry_run,
        )
