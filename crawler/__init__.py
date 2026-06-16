from crawler.base import BaseCrawler
from crawler.douyin import DouyinCrawler
from crawler.xiaohongshu import XiaohongshuCrawler

CRAWLER_REGISTRY: dict[str, type[BaseCrawler]] = {
    "douyin": DouyinCrawler,
    "xiaohongshu": XiaohongshuCrawler,
}


def get_crawler(platform: str) -> BaseCrawler:
    cls = CRAWLER_REGISTRY.get(platform)
    if not cls:
        raise ValueError(f"不支持的平台: {platform}，可选: {list(CRAWLER_REGISTRY)}")
    return cls()
