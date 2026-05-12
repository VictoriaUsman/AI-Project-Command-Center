from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from .base import BaseConnector

logger = logging.getLogger(__name__)


class SlackConnector(BaseConnector):
    def __init__(self, config: dict):
        super().__init__(config)
        self.channels = config.get("channels", [])
        self.lookback_hours = config.get("lookback_hours", 24)
        self.unanswered_threshold_hours = config.get("unanswered_threshold_hours", 4)

    async def fetch(self) -> dict:
        from slack_sdk.web.async_client import AsyncWebClient

        token = os.getenv("SLACK_BOT_TOKEN", "")
        if not token:
            logger.warning("SLACK_BOT_TOKEN not set — Slack connector returning empty.")
            return {"messages": []}

        client = AsyncWebClient(token=token)
        oldest = (datetime.now(timezone.utc) - timedelta(hours=self.lookback_hours)).timestamp()
        threshold = (datetime.now(timezone.utc) - timedelta(hours=self.unanswered_threshold_hours)).timestamp()

        all_messages = []
        for channel_name in self.channels:
            channel_id = await self._resolve_channel_id(client, channel_name)
            if not channel_id:
                logger.warning("Could not resolve channel ID for %s", channel_name)
                continue
            try:
                resp = await client.conversations_history(
                    channel=channel_id,
                    oldest=str(oldest),
                    limit=200,
                )
                for msg in resp.get("messages", []):
                    if msg.get("subtype"):
                        continue
                    ts_float = float(msg.get("ts", "0"))
                    text = msg.get("text", "")
                    reply_count = msg.get("reply_count", 0)
                    unanswered = (
                        text.rstrip().endswith("?")
                        and reply_count == 0
                        and ts_float < threshold
                    )
                    permalink = ""
                    try:
                        pl_resp = await client.chat_getPermalink(
                            channel=channel_id, message_ts=msg["ts"]
                        )
                        permalink = pl_resp.get("permalink", "")
                    except Exception:
                        pass

                    all_messages.append({
                        "channel": channel_name,
                        "author": msg.get("user", "unknown"),
                        "content": text,
                        "timestamp": datetime.fromtimestamp(ts_float, tz=timezone.utc).isoformat(),
                        "thread_replies": reply_count,
                        "unanswered": unanswered,
                        "permalink": permalink,
                    })
            except Exception as exc:
                logger.error("Failed to fetch messages from %s: %s", channel_name, exc)

        return {"messages": all_messages}

    async def _resolve_channel_id(self, client, channel_name: str) -> str:
        name = channel_name.lstrip("#")
        try:
            cursor = None
            while True:
                kwargs = {"limit": 200, "types": "public_channel,private_channel"}
                if cursor:
                    kwargs["cursor"] = cursor
                resp = await client.conversations_list(**kwargs)
                for ch in resp.get("channels", []):
                    if ch["name"] == name:
                        return ch["id"]
                cursor = resp.get("response_metadata", {}).get("next_cursor", "")
                if not cursor:
                    break
        except Exception as exc:
            logger.error("Could not list channels: %s", exc)
        return ""

    async def post_message(self, channel: str, text: str, blocks: Optional[list] = None,
                           dry_run: bool = True) -> bool:
        if dry_run:
            logger.info("[DRY RUN] Slack -> %s: %s", channel, text[:120])
            return True
        from slack_sdk.web.async_client import AsyncWebClient
        token = os.getenv("SLACK_BOT_TOKEN", "")
        client = AsyncWebClient(token=token)
        try:
            kwargs = {"channel": channel, "text": text}
            if blocks:
                kwargs["blocks"] = blocks
            await client.chat_postMessage(**kwargs)
            return True
        except Exception as exc:
            logger.error("Failed to post Slack message: %s", exc)
            return False

    async def send_dm(self, user_id: str, text: str, dry_run: bool = True) -> bool:
        if dry_run:
            logger.info("[DRY RUN] Slack DM -> %s: %s", user_id, text[:120])
            return True
        from slack_sdk.web.async_client import AsyncWebClient
        token = os.getenv("SLACK_BOT_TOKEN", "")
        client = AsyncWebClient(token=token)
        try:
            resp = await client.conversations_open(users=user_id)
            channel = resp["channel"]["id"]
            await client.chat_postMessage(channel=channel, text=text)
            return True
        except Exception as exc:
            logger.error("Failed to send DM to %s: %s", user_id, exc)
            return False
