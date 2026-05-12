from __future__ import annotations

import logging
from typing import Any, Optional

import anthropic

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a project management assistant. Extract actionable tasks from the provided text \
(meeting notes, chat messages, emails, etc.).

Each task should be:
- Specific and actionable (starts with a verb)
- Assigned to the person most clearly responsible (null if unclear)
- Prioritized based on urgency signals in the text
- Given a realistic due date if mentioned (ISO format YYYY-MM-DD, or null)
"""

_EXTRACT_TOOL: dict[str, Any] = {
    "name": "extract_tasks",
    "description": "Extract structured tasks from unstructured text.",
    "input_schema": {
        "type": "object",
        "properties": {
            "tasks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "assignee": {"type": ["string", "null"]},
                        "due_date": {"type": ["string", "null"]},
                        "priority": {
                            "type": "string",
                            "enum": ["Low", "Medium", "High", "Critical"],
                        },
                        "labels": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["title", "description", "priority"],
                },
            }
        },
        "required": ["tasks"],
    },
}


class TaskCreator:
    def __init__(self, client: anthropic.AsyncAnthropic, ai_config: dict,
                 jira_connector=None, auto_create: bool = False):
        self.client = client
        self.model = ai_config.get("model", "claude-sonnet-4-6")
        self.max_tokens = ai_config.get("max_tokens", 2048)
        self.jira_connector = jira_connector
        self.auto_create = auto_create

    async def create_from_text(self, text: str, source: str = "manual") -> list[dict]:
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
                tools=[_EXTRACT_TOOL],
                tool_choice={"type": "tool", "name": "extract_tasks"},
                messages=[
                    {
                        "role": "user",
                        "content": f"Source: {source}\n\n{text}",
                    }
                ],
            )
        except Exception as exc:
            logger.error("TaskCreator Claude call failed: %s", exc)
            return []

        tasks = []
        for block in response.content:
            if block.type == "tool_use" and block.name == "extract_tasks":
                for task in block.input.get("tasks", []):
                    task["created"] = False
                    task["source"] = source
                    if self.auto_create and self.jira_connector:
                        key = await self.jira_connector.create_ticket(
                            title=task["title"],
                            description=task.get("description", ""),
                            assignee=task.get("assignee"),
                            priority=task.get("priority", "Medium"),
                            labels=task.get("labels", []),
                        )
                        if key:
                            task["created"] = True
                            task["jira_key"] = key
                            logger.info("Created Jira ticket %s: %s", key, task["title"])
                    tasks.append(task)

        return tasks
