from __future__ import annotations

import logging
from typing import Any

import anthropic

from models.snapshot import ProjectSnapshot

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a project summarizer. Given a software project snapshot, classify work items and \
produce a concise status summary. Focus on what matters most to the team right now.

- completed: items that were closed/merged/resolved recently (today)
- in_progress: items actively being worked on
- next_priorities: the 5 most important things the team should do next, ordered by urgency
"""

_CLASSIFY_TOOL: dict[str, Any] = {
    "name": "classify_items",
    "description": "Classify project items into completed, in_progress, and next_priorities.",
    "input_schema": {
        "type": "object",
        "properties": {
            "completed": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Short descriptions of items completed today.",
            },
            "in_progress": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Short descriptions of items actively in progress.",
            },
            "next_priorities": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Top 5 priorities ordered by urgency.",
                "maxItems": 5,
            },
        },
        "required": ["completed", "in_progress", "next_priorities"],
    },
}


class ProjectSummarizer:
    def __init__(self, client: anthropic.AsyncAnthropic, ai_config: dict):
        self.client = client
        self.model = ai_config.get("model", "claude-sonnet-4-6")
        self.max_tokens = ai_config.get("max_tokens", 2048)

    async def summarize(self, snapshot: ProjectSnapshot) -> dict:
        content = self._build_content(snapshot)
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
                tools=[_CLASSIFY_TOOL],
                tool_choice={"type": "tool", "name": "classify_items"},
                messages=[{"role": "user", "content": content}],
            )
        except Exception as exc:
            logger.error("ProjectSummarizer Claude call failed: %s", exc)
            return {"completed": [], "in_progress": [], "next_priorities": []}

        for block in response.content:
            if block.type == "tool_use" and block.name == "classify_items":
                return block.input

        return {"completed": [], "in_progress": [], "next_priorities": []}

    def _build_content(self, snapshot: ProjectSnapshot) -> str:
        lines = [f"Project: {snapshot.project_name}"]

        lines.append("\n## PRs")
        for pr in snapshot.pull_requests:
            lines.append(f"- PR #{pr.id} '{pr.title}' | status={pr.status}")

        lines.append("\n## Jira Tickets")
        for t in snapshot.jira_tickets:
            lines.append(f"- {t.id} '{t.title}' | status={t.status} | assignee={t.assignee}")

        lines.append("\n## Recent Notion Pages")
        for p in snapshot.notion_pages:
            lines.append(f"- '{p.title}' (last edited {p.last_edited})")

        return "\n".join(lines)
