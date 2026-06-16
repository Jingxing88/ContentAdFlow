import re
import asyncio
from datetime import datetime

import aiohttp

from models.schemas import ContentItem
from crawler.base import BaseCrawler
from utils.logger import get_logger

log = get_logger("crawler")

_JINA_BASE = "https://r.jina.ai/"
_XHS_SEARCH = "https://www.xiaohongshu.com/search_result?keyword={keyword}&type=51"

# 匹配小红书帖子链接
_POST_RE = re.compile(r"https://www\.xiaohongshu\.com/explore/([a-f0-9]+)")

_HEADERS = {
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (compatible; ContentAdFlow/1.0)",
}


class XiaohongshuCrawler(BaseCrawler):
    platform = "xiaohongshu"

    async def fetch(self, keyword: str, limit: int = 20) -> list[ContentItem]:
        async with aiohttp.ClientSession(headers=_HEADERS) as session:
            links = await self._search(session, keyword, limit)
            log.info(f"小红书搜索到 {len(links)} 个帖子链接")

            tasks = [self._fetch_post(session, link) for link in links]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        items = [r for r in results if isinstance(r, ContentItem)]
        log.info(f"小红书成功解析 {len(items)} 条内容")
        return items

    async def _search(self, session: aiohttp.ClientSession, keyword: str, limit: int) -> list[str]:
        url = _JINA_BASE + _XHS_SEARCH.format(keyword=keyword)
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                if resp.content_type == "application/json":
                    data = await resp.json()
                    text = data.get("content", "")
                else:
                    text = await resp.text()
        except Exception as e:
            log.warning(f"小红书搜索请求失败: {e}")
            return []

        links = list(dict.fromkeys(_POST_RE.findall(text)))  # 去重保序
        return [f"https://www.xiaohongshu.com/explore/{pid}" for pid in links[:limit]]

    async def _fetch_post(self, session: aiohttp.ClientSession, url: str) -> ContentItem | None:
        jina_url = _JINA_BASE + url
        try:
            async with session.get(jina_url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.content_type == "application/json":
                    data = await resp.json()
                    text = data.get("content", "")
                    title = data.get("title", "")
                else:
                    text = await resp.text()
                    title = ""
        except Exception as e:
            log.debug(f"小红书帖子抓取失败 {url}: {e}")
            return None

        post_id = url.rstrip("/").split("/")[-1]
        tags = re.findall(r"#([^\s#]+)", text)
        likes = self._extract_number(text, r"(\d+)\s*(?:点赞|赞|likes?)")
        comments = self._extract_number(text, r"(\d+)\s*(?:评论|comments?)")
        followers = self._extract_number(text, r"(\d+(?:\.\d+)?)[万w]?\s*(?:粉丝|followers?)")

        return ContentItem(
            id=f"xiaohongshu_unknown_{post_id}",
            platform="xiaohongshu",
            title=title[:200] if title else text[:80],
            content=text[:500],
            author_name="",
            author_id="unknown",
            author_followers=followers,
            likes=likes,
            comments=comments,
            shares=0,
            tags=tags[:10],
            url=url,
            crawled_at=datetime.now(),
        )

    @staticmethod
    def _extract_number(text: str, pattern: str) -> int:
        m = re.search(pattern, text, re.IGNORECASE)
        if not m:
            return 0
        raw = m.group(1).replace(",", "")
        try:
            val = float(raw)
            # 如果单位含"万/w"就乘 10000
            if re.search(r"[万w]", m.group(0), re.IGNORECASE):
                val *= 10000
            return int(val)
        except ValueError:
            return 0
