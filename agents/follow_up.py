from __future__ import annotations

import logging
from typing import Any

import anthropic

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a project management assistant helping to keep a team aligned. \
Write brief, professional, friendly follow-up messages for teammates who have items needing attention.

Rules:
- 2-3 sentences maximum
- Start with context (what is blocked), then a clear ask
- Never sound aggressive, accusatory, or pushy
- Use first name if you have it; otherwise use their handle
- Focus on enabling them, not pressuring them
"""

_COMPOSE_TOOL: dict[str, Any] = {
    "name": "compose_message",
    "description": "Compose a follow-up Slack message for a teammate.",
    "input_schema": {
        "type": "object",
        "properties": {
            "message": {"type": "string", "description": "The Slack message to send."}
        },
        "required": ["message"],
    },
}


class FollowUpAgent:
    def __init__(self, client: anthropic.AsyncAnthropic, config: dict, slack_connector=None):
        self.client = client
        self.model = config.get("ai", {}).get("model", "claude-sonnet-4-6")
        self.max_tokens = 512
        self.slack_connector = slack_connector
        self.dry_run = config.get("reports", {}).get("dry_run", True)

    async def send_reminders(self, owners_to_notify: dict[str, list[str]]) -> None:
        for owner, items in owners_to_notify.items():
            if not items:
                continue
            message = await self._compose(owner, items)
            if message:
                if self.slack_connector:
                    await self.slack_connector.send_dm(owner, message, dry_run=self.dry_run)
                else:
                    logger.info("[DRY RUN] Follow-up for %s: %s", owner, message)

    async def _compose(self, owner: str, items: list[str]) -> str:
        items_text = "\n".join(f"- {item}" for item in items[:5])
        prompt = (
            f"Write a follow-up Slack message to {owner}.\n"
            f"They need to address these items:\n{items_text}"
        )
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
                tools=[_COMPOSE_TOOL],
                tool_choice={"type": "tool", "name": "compose_message"},
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as exc:
            logger.error("FollowUpAgent compose failed for %s: %s", owner, exc)
            return ""

        for block in response.content:
            if block.type == "tool_use" and block.name == "compose_message":
                return block.input.get("message", "")

        return ""
