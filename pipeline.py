#!/usr/bin/env python3
"""
ContentAdFlow — 内容选题 → 广告建议 → CRM 线索 Pipeline

使用方式：
  python pipeline.py --platform douyin --keyword 减脂 --limit 30
  python pipeline.py --platform xiaohongshu --keyword 护肤 --no-crm
  python pipeline.py --platform douyin --keyword 健身 --use-cache --no-crm
"""
import asyncio
import argparse
import json
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

from models.schemas import AnalysisReport, ContentItem
from crawler import get_crawler
from analyzer import TopicAnalyzer, AdAdvisor
from crm import TwentyClient
from utils.logger import get_logger

load_dotenv()
log = get_logger("pipeline")
console = Console()

OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def _filter_top_creators(items: list[ContentItem]) -> list[ContentItem]:
    """筛选高潜力创作者：粉丝 1w-500w，互动率 > 2%，按互动率降序取 TOP10。"""
    filtered = [
        item for item in items
        if 10_000 <= item.author_followers <= 5_000_000
        and item.engagement_rate > 0.02
    ]
    return sorted(filtered, key=lambda x: x.engagement_rate, reverse=True)[:10]


def _print_summary(report: AnalysisReport) -> None:
    topic = report.topic_analysis
    ad = report.ad_advice

    console.print(Panel(
        f"[bold cyan]{report.platform.upper()}[/] · 关键词：[bold]{report.keyword}[/] · "
        f"分析 [bold]{report.items_analyzed}[/] 条内容",
        title="ContentAdFlow 分析报告",
        border_style="cyan",
    ))

    # 选题趋势
    trend_table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    trend_table.add_column("项目", style="bold yellow")
    trend_table.add_column("内容")
    trend_table.add_row("热门话题", "  ".join(topic.trending_topics[:5]))
    trend_table.add_row("情感倾向", topic.sentiment)
    trend_table.add_row("爆款规律", topic.viral_formula)
    trend_table.add_row("推荐关键词", "  ".join(topic.recommended_keywords))
    console.print(Panel(trend_table, title="选题趋势", border_style="yellow"))

    # 投放建议
    ad_table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    ad_table.add_column("项目", style="bold green")
    ad_table.add_column("内容")
    for i, direction in enumerate(ad.creative_directions, 1):
        ad_table.add_row(f"素材方向{i}", direction)
    ad_table.add_row("目标人群", ad.target_audience)
    ad_table.add_row("出价策略", ad.bidding_strategy)
    ad_table.add_row("投放时段", ad.best_posting_time)
    ad_table.add_row("预估 CPM", ad.estimated_cpm_range)
    ad_table.add_row("风险提示", ad.risk_notes)
    console.print(Panel(ad_table, title="投放建议", border_style="green"))

    # 高潜力创作者
    if report.top_creators:
        creator_table = Table(box=box.SIMPLE, padding=(0, 1))
        creator_table.add_column("账号", style="bold")
        creator_table.add_column("粉丝数", justify="right")
        creator_table.add_column("互动率", justify="right")
        creator_table.add_column("链接")
        for c in report.top_creators[:5]:
            creator_table.add_row(
                c.author_name or c.author_id,
                f"{c.author_followers:,}",
                f"{c.engagement_rate:.2%}",
                c.url[:50],
            )
        console.print(Panel(creator_table, title="高潜力创作者 TOP5", border_style="magenta"))


async def run(platform: str, keyword: str, limit: int, push_crm: bool, use_cache: bool) -> None:
    log.info(f"[1/3] 抓取 {platform} / 关键词: {keyword} / 数量: {limit}")
    crawler = get_crawler(platform)
    items = await crawler._safe_fetch(keyword, limit, use_cache=use_cache)
    log.info(f"      获取 {len(items)} 条内容")

    if not items:
        console.print("[red]未抓取到内容，退出。[/]")
        return

    log.info("[2/3] 调用 Claude 分析...")
    analyzer = TopicAnalyzer()
    advisor = AdAdvisor()

    topic = analyzer.analyze_batch(items, platform)
    advice = advisor.generate_advice(topic, platform, keyword)
    top_creators = _filter_top_creators(items)

    report = AnalysisReport(
        items_analyzed=len(items),
        platform=platform,
        keyword=keyword,
        topic_analysis=topic,
        ad_advice=advice,
        top_creators=top_creators,
        generated_at=datetime.now(),
    )

    report_path = OUTPUT_DIR / f"report_{platform}_{keyword}_{datetime.now():%Y%m%d_%H%M}.json"
    report_path.write_text(
        report.model_dump_json(indent=2),
        encoding="utf-8",
    )
    log.info(f"      报告已保存: {report_path}")

    if push_crm:
        log.info("[3/3] 写入 Twenty CRM...")
        crm = TwentyClient()
        ids = await crm.push_report(report, top_n=5)
        log.info(f"      录入 {len(ids)} 条线索")
    else:
        log.info("[3/3] 跳过 CRM（--no-crm）")

    _print_summary(report)
    console.print(f"\n[dim]报告已保存: {report_path}[/]")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ContentAdFlow — 内容采集 → Claude 分析 → CRM 录入",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--platform",
        choices=["douyin", "xiaohongshu"],
        required=True,
        help="目标平台",
    )
    parser.add_argument("--keyword", required=True, help="搜索关键词")
    parser.add_argument("--limit", type=int, default=20, help="抓取数量（默认 20）")
    parser.add_argument("--no-crm", action="store_true", help="跳过 CRM 写入")
    parser.add_argument("--use-cache", action="store_true", help="使用本地爬虫缓存（跳过抓取）")
    args = parser.parse_args()

    asyncio.run(run(
        platform=args.platform,
        keyword=args.keyword,
        limit=args.limit,
        push_crm=not args.no_crm,
        use_cache=args.use_cache,
    ))


if __name__ == "__main__":
    main()
