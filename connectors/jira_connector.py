from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from functools import partial
from typing import Optional

from .base import BaseConnector

logger = logging.getLogger(__name__)


class JiraConnector(BaseConnector):
    def __init__(self, config: dict):
        super().__init__(config)
        self.server = config.get("server", "")
        self.project_key = config.get("project_key", "")
        self.overdue_threshold_days = config.get("overdue_threshold_days", 1)

    async def fetch(self) -> dict:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._fetch_sync)

    def _fetch_sync(self) -> dict:
        from jira import JIRA, JIRAError

        email = os.getenv("JIRA_EMAIL", "")
        token = os.getenv("JIRA_API_TOKEN", "")
        if not email or not token:
            logger.warning("JIRA_EMAIL or JIRA_API_TOKEN not set — Jira connector returning empty.")
            return {"tickets": []}

        try:
            jira = JIRA(server=self.server, basic_auth=(email, token))
        except JIRAError as exc:
            logger.error("Could not connect to Jira: %s", exc)
            return {"tickets": []}

        jql = (
            f"project = {self.project_key} "
            "AND status NOT IN (Done, Closed, Resolved) "
            "ORDER BY updated DESC"
        )
        try:
            issues = jira.search_issues(jql, maxResults=100, expand="changelog")
        except JIRAError as exc:
            logger.error("Jira JQL failed: %s", exc)
            return {"tickets": []}

        now = datetime.now(timezone.utc)
        tickets = []
        for issue in issues:
            fields = issue.fields
            assignee = fields.assignee.displayName if fields.assignee else None
            priority = fields.priority.name if fields.priority else "Medium"
            due_date = None
            if fields.duedate:
                try:
                    due_date = datetime.fromisoformat(fields.duedate).isoformat()
                except ValueError:
                    due_date = None

            # Calculate days in current status from changelog
            days_in_status = 0
            try:
                for history in reversed(issue.changelog.histories):
                    for item in history.items:
                        if item.field == "status":
                            change_dt = datetime.fromisoformat(history.created.replace("Z", "+00:00"))
                            days_in_status = (now - change_dt).days
                            break
                    else:
                        continue
                    break
            except Exception:
                pass

            # Blocked-by link extraction
            blocked_by = []
            if hasattr(fields, "issuelinks"):
                for link in fields.issuelinks:
                    if hasattr(link, "inwardIssue") and "block" in (link.type.inward or "").lower():
                        blocked_by.append(link.inwardIssue.key)

            tickets.append({
                "id": issue.key,
                "title": fields.summary,
                "status": fields.status.name,
                "assignee": assignee,
                "priority": priority,
                "due_date": due_date,
                "days_in_status": days_in_status,
                "blocked_by": blocked_by,
                "url": f"{self.server}/browse/{issue.key}",
                "description": (fields.description or "")[:300],
            })

        return {"tickets": tickets}

    async def create_ticket(self, title: str, description: str, assignee: Optional[str],
                            priority: str, labels: list[str]) -> Optional[str]:
        """Creates a Jira ticket. Returns the issue key or None on failure."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, partial(self._create_ticket_sync, title, description, assignee, priority, labels)
        )

    def _create_ticket_sync(self, title, description, assignee, priority, labels):
        from jira import JIRA, JIRAError
        from functools import partial

        email = os.getenv("JIRA_EMAIL", "")
        token = os.getenv("JIRA_API_TOKEN", "")
        if not email or not token:
            return None
        try:
            jira = JIRA(server=self.server, basic_auth=(email, token))
            fields = {
                "project": {"key": self.project_key},
                "summary": title,
                "description": description,
                "issuetype": {"name": "Task"},
                "priority": {"name": priority},
            }
            if labels:
                fields["labels"] = labels
            issue = jira.create_issue(fields=fields)
            return issue.key
        except JIRAError as exc:
            logger.error("Failed to create Jira ticket: %s", exc)
            return None
