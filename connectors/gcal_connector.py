from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from .base import BaseConnector

logger = logging.getLogger(__name__)

_STANDUP_KEYWORDS = ("standup", "stand-up", "stand up", "daily", "scrum")
_REVIEW_KEYWORDS = ("review", "retro", "retrospective", "planning", "sprint", "demo")


class GCalConnector(BaseConnector):
    def __init__(self, config: dict):
        super().__init__(config)
        self.calendar_id = config.get("calendar_id", "primary")
        self.lookahead_hours = config.get("lookahead_hours", 24)

    async def fetch(self) -> dict:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._fetch_sync)

    def _fetch_sync(self) -> dict:
        creds_path = os.getenv("GOOGLE_CREDENTIALS_JSON", "")
        if not creds_path or not os.path.exists(creds_path):
            logger.warning(
                "GOOGLE_CREDENTIALS_JSON not found (%s) — GCal connector returning empty.", creds_path
            )
            return {"events": []}

        try:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build

            scopes = ["https://www.googleapis.com/auth/calendar.readonly"]
            creds = service_account.Credentials.from_service_account_file(creds_path, scopes=scopes)
            service = build("calendar", "v3", credentials=creds, cache_discovery=False)
        except Exception as exc:
            logger.error("Failed to build Google Calendar service: %s", exc)
            return {"events": []}

        now = datetime.now(timezone.utc)
        time_min = now.isoformat()
        time_max = (now + timedelta(hours=self.lookahead_hours)).isoformat()

        try:
            result = (
                service.events()
                .list(
                    calendarId=self.calendar_id,
                    timeMin=time_min,
                    timeMax=time_max,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
        except Exception as exc:
            logger.error("GCal events.list failed: %s", exc)
            return {"events": []}

        events = []
        for item in result.get("items", []):
            title = item.get("summary", "")
            title_lower = title.lower()
            is_standup = any(kw in title_lower for kw in _STANDUP_KEYWORDS)
            is_review = any(kw in title_lower for kw in _REVIEW_KEYWORDS)

            start = item.get("start", {})
            end = item.get("end", {})
            start_time = start.get("dateTime") or start.get("date", "")
            end_time = end.get("dateTime") or end.get("date", "")

            attendees = [
                a.get("email", "") for a in item.get("attendees", []) if a.get("email")
            ]

            events.append({
                "id": item.get("id", ""),
                "title": title,
                "start_time": start_time,
                "end_time": end_time,
                "attendees": attendees,
                "is_standup": is_standup,
                "is_review": is_review,
                "description": (item.get("description") or "")[:500],
            })

        return {"events": events}
