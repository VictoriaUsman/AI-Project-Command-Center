from __future__ import annotations

import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class BaseConnector(ABC):
    def __init__(self, config: dict):
        self.config = config
        self.enabled = config.get("enabled", True)

    @abstractmethod
    async def fetch(self) -> dict:
        """Fetch raw data from the integration. Returns a dict of lists."""
        pass

    async def safe_fetch(self) -> dict:
        if not self.enabled:
            logger.info("%s is disabled, skipping.", self.__class__.__name__)
            return {}
        try:
            return await self.fetch()
        except Exception as exc:
            logger.error("%s fetch failed: %s", self.__class__.__name__, exc, exc_info=True)
            return {}
