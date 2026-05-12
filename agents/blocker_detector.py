from __future__ import annotations

import json
import logging
from typing import Any

import anthropic

from models.snapshot import Blocker, ProjectSnapshot

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are an expert project manager AI. Analyze software project data and identify ALL blockers, \
stalled items, and risks that need human attention.

For each blocker be specific about:
- Who owns it (use their name/handle from the data)
- What concrete action is needed to unblock it
- How many days it has been blocked

Blocker types: stale_pr, unanswered_question, missing_approval, overdue_ticket, dependency_risk, unanswered_email
Severity levels: low (minor inconvenience), medium (slowing progress), high (blocking delivery), critical (deadline at risk)
"""

_BLOCKER_TOOL: dict[str, Any] = {
    "name": "report_blockers",
    "description": "Report all identified blockers in the project snapshot.",
    "input_schema": {
        "type": "object",
        "properties": {
            "blockers": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string"},
                        "description": {"type": "string"},
                        "owner": {"type": "string"},
                        "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                        "source": {"type": "string"},
                        "reference_url": {"type": ["string", "null"]},
                        "recommended_action": {"type": "string"},
                        "days_blocked": {"type": "integer"},
                    },
                    "required": ["type", "description", "owner", "severity", "source", "recommended_action"],
                },
            }
        },
        "required": ["blockers"],
    },
}


class BlockerDetector:
    def __init__(self, client: anthropic.AsyncAnthropic, ai_config: dict):
        self.client = client
        self.model = ai_config.get("model", "claude-sonnet-4-6")
        self.max_tokens = ai_config.get("max_tokens", 4096)

    async def detect(self, snapshot: ProjectSnapshot) -> list[Blocker]:
        summary = self._build_summary(snapshot)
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
                tools=[_BLOCKER_TOOL],
                tool_choice={"type": "tool", "name": "report_blockers"},
                messages=[
                    {
                        "role": "user",
                        "content": f"Analyze this project snapshot and identify all blockers:\n\n{summary}",
                    }
                ],
            )
        except Exception as exc:
            logger.error("BlockerDetector Claude call failed: %s", exc)
            return []

        for block in response.content:
            if block.type == "tool_use" and block.name == "report_blockers":
                raw_blockers = block.input.get("blockers", [])
                result = []
                for b in raw_blockers:
                    try:
                        result.append(Blocker(**b))
                    except Exception as exc:
                        logger.warning("Skipping malformed blocker: %s | %s", b, exc)
                return result

        return []

    def _build_summary(self, snapshot: ProjectSnapshot) -> str:
        lines = [f"Project: {snapshot.project_name}", f"Snapshot time: {snapshot.captured_at}"]

        lines.append(f"\n## Pull Requests ({len(snapshot.pull_requests)} open)")
        for pr in snapshot.pull_requests:
            lines.append(
                f"- PR #{pr.id} '{pr.title}' by {pr.author} | status={pr.status} | "
                f"days_open={pr.days_open} | reviewers={pr.reviewers}"
            )

        lines.append(f"\n## Jira Tickets ({len(snapshot.jira_tickets)} open)")
        for t in snapshot.jira_tickets:
            due = t.due_date.strftime("%Y-%m-%d") if t.due_date else "none"
            lines.append(
                f"- {t.id} '{t.title}' | assignee={t.assignee} | status={t.status} | "
                f"days_in_status={t.days_in_status} | due={due} | blocked_by={t.blocked_by}"
            )

        unanswered = [m for m in snapshot.slack_messages if m.unanswered]
        lines.append(f"\n## Unanswered Slack Questions ({len(unanswered)})")
        for m in unanswered:
            lines.append(f"- [{m.channel}] @{m.author}: {m.content[:120]}")

        awaiting = [e for e in snapshot.email_threads if e.awaiting_response]
        lines.append(f"\n## Emails Awaiting Response ({len(awaiting)})")
        for e in awaiting:
            lines.append(f"- '{e.subject}' from {e.sender} | unread={e.unread_count}")

        return "\n".join(lines)
