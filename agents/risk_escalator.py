from __future__ import annotations

import logging
from typing import Any, Optional

import anthropic

from models.snapshot import Blocker, ProjectSnapshot, RiskAlert

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a risk analyst for software development projects. Identify genuine delivery risks — \
not minor annoyances, but threats that could cause missed deadlines, production incidents, \
or team bottlenecks.

Focus on:
- Deadline risks: overdue tickets, stale PRs blocking a release
- Cascade failures: one blocker triggering multiple downstream delays
- Resource conflicts: key people overloaded or unavailable
- Dependency risks: waiting on external teams, approvals, or services

Only report risks that are real threats based on the data. Omit low-noise items.
"""

_RISK_TOOL: dict[str, Any] = {
    "name": "identify_risks",
    "description": "Identify and report project delivery risks.",
    "input_schema": {
        "type": "object",
        "properties": {
            "risks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "affected_items": {"type": "array", "items": {"type": "string"}},
                        "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                        "recommended_options": {"type": "array", "items": {"type": "string"}},
                        "deadline_at_risk": {"type": ["string", "null"]},
                    },
                    "required": ["title", "description", "severity", "recommended_options"],
                },
            }
        },
        "required": ["risks"],
    },
}


class RiskEscalator:
    def __init__(self, client: anthropic.AsyncAnthropic, ai_config: dict):
        self.client = client
        self.model = ai_config.get("model", "claude-sonnet-4-6")
        self.max_tokens = ai_config.get("max_tokens", 2048)

    async def analyze(self, snapshot: ProjectSnapshot,
                      blockers: Optional[list[Blocker]] = None) -> list[RiskAlert]:
        context = self._build_context(snapshot, blockers or [])
        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=[
                    {
                        "type": "text",
                        "text": _SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                tools=[_RISK_TOOL],
                tool_choice={"type": "tool", "name": "identify_risks"},
                messages=[{"role": "user", "content": context}],
            )
        except Exception as exc:
            logger.error("RiskEscalator Claude call failed: %s", exc)
            return []

        for block in response.content:
            if block.type == "tool_use" and block.name == "identify_risks":
                risks = []
                for r in block.input.get("risks", []):
                    try:
                        risks.append(RiskAlert(**r))
                    except Exception as exc:
                        logger.warning("Skipping malformed risk: %s | %s", r, exc)
                return risks

        return []

    async def escalate(self, alerts: list[RiskAlert], lead_slack_id: str,
                       slack_connector, dry_run: bool = True) -> None:
        if not alerts or not lead_slack_id:
            return
        for alert in alerts:
            lines = [
                f"🚨 *Risk Alert: {alert.title}*",
                f"Severity: *{alert.severity.upper()}*",
                f"{alert.description}",
            ]
            if alert.affected_items:
                lines.append(f"Affected: {', '.join(alert.affected_items[:5])}")
            if alert.recommended_options:
                lines.append("Options:")
                for opt in alert.recommended_options:
                    lines.append(f"  • {opt}")
            message = "\n".join(lines)
            if slack_connector:
                await slack_connector.send_dm(lead_slack_id, message, dry_run=dry_run)
            else:
                logger.info("[ESCALATION] %s", message)

    def _build_context(self, snapshot: ProjectSnapshot, blockers: list[Blocker]) -> str:
        lines = [f"Project: {snapshot.project_name}"]

        overdue = [t for t in snapshot.jira_tickets if t.due_date and
                   t.due_date.timestamp() < snapshot.captured_at.timestamp()]
        lines.append(f"\n## Overdue Tickets ({len(overdue)})")
        for t in overdue:
            lines.append(f"- {t.id} '{t.title}' due {t.due_date} | assignee={t.assignee}")

        stale_prs = [pr for pr in snapshot.pull_requests if pr.status == "stale"]
        lines.append(f"\n## Stale PRs ({len(stale_prs)})")
        for pr in stale_prs:
            lines.append(f"- PR #{pr.id} '{pr.title}' — {pr.days_open} days open, no activity")

        critical_blockers = [b for b in blockers if b.severity in ("high", "critical")]
        lines.append(f"\n## High/Critical Blockers ({len(critical_blockers)})")
        for b in critical_blockers:
            lines.append(f"- [{b.severity}] {b.description} (owner: {b.owner})")

        return "\n".join(lines)
