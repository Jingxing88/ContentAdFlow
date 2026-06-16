import json
import asyncio
from datetime import datetime

from playwright.async_api import async_playwright, Response

from models.schemas import ContentItem
from crawler.base import BaseCrawler
from utils.logger import get_logger

log = get_logger("crawler")

# 目标 API 路径前缀
_TARGET_PATHS = [
    "/aweme/v1/web/hot/search/list/",
    "/aweme/v1/web/search/item/",
    "/aweme/v1/feed/",
    "/aweme/v1/web/aweme/detail/",
]

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}


class DouyinCrawler(BaseCrawler):
    platform = "douyin"

    async def fetch(self, keyword: str, limit: int = 20) -> list[ContentItem]:
        api_data: list[dict] = []

        async def _intercept(resp: Response):
            if any(p in resp.url for p in _TARGET_PATHS):
                try:
                    body = await resp.json()
                    api_data.append(body)
                except Exception:
                    pass

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ],
            )
            context = await browser.new_context(
                extra_http_headers=_HEADERS,
                locale="zh-CN",
                user_agent=_HEADERS["User-Agent"],
                viewport={"width": 1920, "height": 1080},
                java_script_enabled=True,
            )
            # 隐藏 webdriver 特征
            await context.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            )
            page = await context.new_page()
            page.on("response", lambda r: asyncio.ensure_future(_intercept(r)))

            if keyword:
                url = f"https://www.douyin.com/search/{keyword}?type=video"
            else:
                url = "https://www.douyin.com/hot"

            log.info(f"抖音访问: {url}")
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(6000)  # 等待 JS 加载和 API 请求触发

            # 滚动 3 次加载更多
            for _ in range(3):
                await page.evaluate("window.scrollBy(0, window.innerHeight)")
                await page.wait_for_timeout(1500)

            await browser.close()

        items = self._parse(api_data, limit)
        log.info(f"抖音解析到 {len(items)} 条内容")
        return items

    def _parse(self, api_data: list[dict], limit: int) -> list[ContentItem]:
        items: list[ContentItem] = []
        seen: set[str] = set()

        for body in api_data:
            aweme_list = (
                body.get("aweme_list")
                or body.get("data", {}).get("aweme_list", [])
                or []
            )
            for aw in aweme_list:
                if len(items) >= limit:
                    break
                item = self._to_content_item(aw)
                if item and item.id not in seen:
                    seen.add(item.id)
                    items.append(item)

        return items

    def _to_content_item(self, aw: dict) -> ContentItem | None:
        try:
            author = aw.get("author", {})
            stats = aw.get("statistics", {})
            aweme_id = aw.get("aweme_id", "")
            author_id = author.get("uid", "unknown")

            tags = [
                t.get("hashtag_name", "")
                for t in aw.get("text_extra", [])
                if t.get("type") == 1
            ]

            followers = (
                author.get("follower_count")
                or author.get("fans_count")
                or 0
            )

            return ContentItem(
                id=f"douyin_{author_id}_{aweme_id}",
                platform="douyin",
                title=aw.get("desc", "")[:200],
                content=aw.get("desc", ""),
                author_name=author.get("nickname", ""),
                author_id=author_id,
                author_followers=int(followers),
                likes=int(stats.get("digg_count", 0)),
                comments=int(stats.get("comment_count", 0)),
                shares=int(stats.get("share_count", 0)),
                tags=tags,
                url=f"https://www.douyin.com/video/{aweme_id}",
                crawled_at=datetime.now(),
            )
        except Exception as e:
            log.debug(f"解析 aweme 失败: {e}")
            return None
