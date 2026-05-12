from __future__ import annotations

import asyncio
import base64
import logging
import os
from datetime import datetime, timedelta, timezone
from email.utils import parseaddr

from .base import BaseConnector

logger = logging.getLogger(__name__)


class GmailConnector(BaseConnector):
    def __init__(self, config: dict):
        super().__init__(config)
        self.labels = config.get("labels", ["INBOX"])
        self.lookback_hours = config.get("lookback_hours", 24)

    async def fetch(self) -> dict:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._fetch_sync)

    def _fetch_sync(self) -> dict:
        creds_path = os.getenv("GOOGLE_CREDENTIALS_JSON", "")
        if not creds_path or not os.path.exists(creds_path):
            logger.warning(
                "GOOGLE_CREDENTIALS_JSON not found (%s) — Gmail connector returning empty.", creds_path
            )
            return {"threads": []}

        try:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build

            scopes = ["https://www.googleapis.com/auth/gmail.readonly"]
            creds = service_account.Credentials.from_service_account_file(creds_path, scopes=scopes)
            service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        except Exception as exc:
            logger.error("Failed to build Gmail service: %s", exc)
            return {"threads": []}

        cutoff_epoch = int(
            (datetime.now(timezone.utc) - timedelta(hours=self.lookback_hours)).timestamp()
        )
        query = f"after:{cutoff_epoch}"

        threads = []
        seen_ids = set()

        for label in self.labels:
            try:
                result = (
                    service.users()
                    .threads()
                    .list(userId="me", labelIds=[label], q=query, maxResults=50)
                    .execute()
                )
                for thread_meta in result.get("threads", []):
                    tid = thread_meta["id"]
                    if tid in seen_ids:
                        continue
                    seen_ids.add(tid)
                    thread_data = self._parse_thread(service, tid)
                    if thread_data:
                        threads.append(thread_data)
            except Exception as exc:
                logger.error("Gmail list failed for label %s: %s", label, exc)

        return {"threads": threads}

    def _parse_thread(self, service, thread_id: str) -> dict:
        try:
            thread = (
                service.users()
                .threads()
                .get(userId="me", id=thread_id, format="metadata",
                     metadataHeaders=["Subject", "From", "To", "Date"])
                .execute()
            )
            messages = thread.get("messages", [])
            if not messages:
                return {}

            def get_header(msg, name):
                for h in msg.get("payload", {}).get("headers", []):
                    if h["name"].lower() == name.lower():
                        return h["value"]
                return ""

            first_msg = messages[0]
            last_msg = messages[-1]

            subject = get_header(first_msg, "Subject")
            sender = get_header(last_msg, "From")
            to_header = get_header(last_msg, "To")

            recipients = [addr for _, addr in [parseaddr(a) for a in to_header.split(",")]]
            _, sender_addr = parseaddr(sender)

            date_str = get_header(last_msg, "Date")
            try:
                from email.utils import parsedate_to_datetime
                last_message = parsedate_to_datetime(date_str).isoformat()
            except Exception:
                last_message = datetime.now(timezone.utc).isoformat()

            unread_count = sum(
                1 for m in messages if "UNREAD" in m.get("labelIds", [])
            )

            # Awaiting response: last message not from our account (service account email)
            sa_email = os.getenv("GOOGLE_SERVICE_ACCOUNT_EMAIL", "")
            awaiting_response = bool(sa_email) and sa_email not in sender_addr

            snippet = thread.get("snippet", "")[:200]

            return {
                "id": thread_id,
                "subject": subject,
                "sender": sender_addr,
                "recipients": recipients,
                "last_message": last_message,
                "unread_count": unread_count,
                "awaiting_response": awaiting_response,
                "snippet": snippet,
            }
        except Exception as exc:
            logger.error("Failed to parse thread %s: %s", thread_id, exc)
            return {}
