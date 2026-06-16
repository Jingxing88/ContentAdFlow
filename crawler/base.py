import json
import asyncio
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from models.schemas import ContentItem
from utils.logger import get_logger

_CACHE_DIR = Path(__file__).parent.parent / "cache"
_CACHE_DIR.mkdir(exist_ok=True)


class BaseCrawler(ABC):
    platform: str

    @abstractmethod
    async def fetch(self, keyword: str, limit: int = 20) -> list[ContentItem]:
        """实际抓取逻辑，子类实现；失败时抛出异常"""
        ...

    async def _safe_fetch(
        self, keyword: str, limit: int = 20, use_cache: bool = False
    ) -> list[ContentItem]:
        """包装层：缓存读写 + 异常吞噬"""
        log = get_logger("crawler")
        cache_file = _CACHE_DIR / f"raw_{self.platform}_{keyword}_{datetime.now():%Y%m%d}.json"

        if use_cache and cache_file.exists():
            log.info(f"使用缓存: {cache_file.name}")
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            return [ContentItem(**d) for d in data]

        try:
            items = await self.fetch(keyword, limit)
            cache_file.write_text(
                json.dumps([i.model_dump(mode="json") for i in items], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return items
        except Exception as e:
            log.opt(exception=False).warning(f"{self.platform} 抓取失败: {e}")
            return []
