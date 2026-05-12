from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone

from .base import BaseConnector

logger = logging.getLogger(__name__)


class NotionConnector(BaseConnector):
    def __init__(self, config: dict):
        super().__init__(config)
        self.database_id = config.get("database_id", "")
        self.lookback_hours = config.get("lookback_hours", 48)

    async def fetch(self) -> dict:
        from notion_client import AsyncClient

        token = os.getenv("NOTION_TOKEN", "")
        if not token:
            logger.warning("NOTION_TOKEN not set — Notion connector returning empty.")
            return {"pages": []}

        client = AsyncClient(auth=token)
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=self.lookback_hours)).isoformat()

        try:
            response = await client.databases.query(
                database_id=self.database_id,
                filter={
                    "timestamp": "last_edited_time",
                    "last_edited_time": {"on_or_after": cutoff},
                },
            )
        except Exception as exc:
            logger.error("Notion database query failed: %s", exc)
            return {"pages": []}

        pages = []
        for page in response.get("results", []):
            title = self._extract_title(page)
            last_edited = page.get("last_edited_time", "")
            url = page.get("url", "")
            content_summary = await self._get_content(client, page["id"])

            pages.append({
                "id": page["id"],
                "title": title,
                "last_edited": last_edited,
                "url": url,
                "content_summary": content_summary,
            })

        await client.aclose()
        return {"pages": pages}

    def _extract_title(self, page: dict) -> str:
        props = page.get("properties", {})
        for prop in props.values():
            if prop.get("type") == "title":
                parts = prop.get("title", [])
                return "".join(p.get("plain_text", "") for p in parts)
        return "(untitled)"

    async def _get_content(self, client, page_id: str) -> str:
        try:
            blocks = await client.blocks.children.list(block_id=page_id, page_size=10)
            texts = []
            for block in blocks.get("results", []):
                btype = block.get("type", "")
                block_data = block.get(btype, {})
                rich_text = block_data.get("rich_text", [])
                for rt in rich_text:
                    texts.append(rt.get("plain_text", ""))
                if sum(len(t) for t in texts) > 500:
                    break
            return " ".join(texts)[:500]
        except Exception:
            return ""
