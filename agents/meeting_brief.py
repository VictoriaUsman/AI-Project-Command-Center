from __future__ import annotations

import logging

import anthropic

from models.snapshot import CalendarEvent, ProjectSnapshot

logger = logging.getLogger(__name__)

_STANDUP_SYSTEM = """\
You are a meeting facilitator generating a pre-standup brief. Be concise — standups are short.
Focus on: what was completed yesterday, what's planned today, and what is blocked.
Format as clean markdown. Keep the entire brief under 300 words.
"""

_REVIEW_SYSTEM = """\
You are a meeting facilitator generating a pre-review/planning brief. Be thorough but scannable.
Include: completed work to demonstrate, open decisions that need resolution, blockers, and risks.
Format as clean markdown with clear section headers.
"""


class MeetingBriefAgent:
    def __init__(self, client: anthropic.AsyncAnthropic, ai_config: dict):
        self.client = client
        self.model = ai_config.get("model", "claude-sonnet-4-6")
        self.max_tokens = ai_config.get("max_tokens", 2048)

    async def generate(self, event: CalendarEvent, snapshot: ProjectSnapshot) -> str:
        system_prompt = _STANDUP_SYSTEM if event.is_standup else _REVIEW_SYSTEM
        context = self._build_context(event, snapshot)
        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=[
                    {
                        "type": "text",
                        "text": system_prompt,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": context}],
            )
            for block in response.content:
                if block.type == "text":
                    return block.text
        except Exception as exc:
            logger.error("MeetingBriefAgent failed for '%s': %s", event.title, exc)
        return ""

    def _build_context(self, event: CalendarEvent, snapshot: ProjectSnapshot) -> str:
        attendee_set = set(event.attendees)
        lines = [
            f"Meeting: {event.title}",
            f"Time: {event.start_time}",
            f"Attendees: {', '.join(event.attendees)}",
        ]
        if event.description:
            lines.append(f"Description: {event.description}")

        lines.append("\n## Project Context")

        # PRs relevant to attendees
        relevant_prs = [
            pr for pr in snapshot.pull_requests
            if pr.author in attendee_set or any(r in attendee_set for r in pr.reviewers)
        ] or snapshot.pull_requests[:10]

        lines.append(f"\n### Open PRs ({len(relevant_prs)})")
        for pr in relevant_prs:
            lines.append(f"- [{pr.status}] PR #{pr.id} '{pr.title}' by {pr.author} ({pr.days_open}d open)")

        # Tickets assigned to attendees
        relevant_tickets = [
            t for t in snapshot.jira_tickets if t.assignee in attendee_set
        ] or snapshot.jira_tickets[:10]

        lines.append(f"\n### Active Tickets ({len(relevant_tickets)})")
        for t in relevant_tickets:
            due = t.due_date.strftime("%Y-%m-%d") if t.due_date else "no due date"
            lines.append(f"- [{t.status}] {t.id} '{t.title}' ({t.assignee}) due {due}")

        # Unanswered questions
        unanswered = [m for m in snapshot.slack_messages if m.unanswered]
        if unanswered:
            lines.append(f"\n### Unanswered Questions ({len(unanswered)})")
            for m in unanswered[:5]:
                lines.append(f"- {m.author}: {m.content[:100]}")

        return "\n".join(lines)
