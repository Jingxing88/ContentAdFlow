import os
import aiohttp
from typing import Optional

from models.schemas import ContentItem, AnalysisReport, CRMRecord
from utils.logger import get_logger

log = get_logger("crm")


class TwentyClient:
    def __init__(self):
        self.base_url = os.getenv("TWENTY_BASE_URL", "http://localhost:3000").rstrip("/")
        self.api_key = os.getenv("TWENTY_API_KEY", "")
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def upsert_person(self, item: ContentItem) -> Optional[str]:
        """先查重，已存在返回 ID，否则创建。"""
        async with aiohttp.ClientSession(headers=self.headers) as session:
            # 先搜索
            existing_id = await self._find_person(session, item.author_name, item.platform)
            if existing_id:
                log.info(f"CRM 已有记录: {item.author_name} ({existing_id})")
                return existing_id

            # 创建新 Person
            payload = {
                "name": {
                    "firstName": item.author_name or item.author_id,
                    "lastName": "",
                },
                "jobTitle": f"{item.platform} 内容创作者",
                "linkedinLink": {"url": item.url, "label": item.platform},
            }
            async with session.post(
                f"{self.base_url}/rest/people",
                json=payload,
            ) as resp:
                if resp.status not in (200, 201):
                    body = await resp.text()
                    log.warning(f"创建 Person 失败 {resp.status}: {body[:200]}")
                    return None
                data = await resp.json()
                person_id = data.get("data", {}).get("id") or data.get("id")
                log.info(f"CRM 创建 Person: {item.author_name} -> {person_id}")
                return person_id

    async def _find_person(
        self, session: aiohttp.ClientSession, name: str, platform: str
    ) -> Optional[str]:
        """按姓名搜索 Person，返回第一个匹配的 ID。"""
        if not name:
            return None
        params = {"filter": f"name.firstName[like]:{name}", "limit": "1"}
        try:
            async with session.get(
                f"{self.base_url}/rest/people", params=params
            ) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                records = (
                    data.get("data", {}).get("people", {}).get("edges", [])
                    or data.get("data", [])
                    or []
                )
                if records:
                    node = records[0].get("node", records[0])
                    return node.get("id")
        except Exception as e:
            log.debug(f"CRM 查询失败: {e}")
        return None

    async def create_note(self, person_id: str, note_body: str) -> Optional[str]:
        """创建 Note 并关联到 Person。"""
        payload = {
            "title": "ContentAdFlow 投放建议",
            "body": note_body,
            "noteTargets": [{"personId": person_id}],
        }
        async with aiohttp.ClientSession(headers=self.headers) as session:
            async with session.post(
                f"{self.base_url}/rest/notes", json=payload
            ) as resp:
                if resp.status not in (200, 201):
                    body = await resp.text()
                    log.warning(f"创建 Note 失败 {resp.status}: {body[:200]}")
                    return None
                data = await resp.json()
                note_id = data.get("data", {}).get("id") or data.get("id")
                log.info(f"CRM 创建 Note -> {note_id}")
                return note_id

    async def push_report(self, report: AnalysisReport, top_n: int = 5) -> list[str]:
        """批量录入高潜力创作者，返回创建的 person_id 列表。"""
        created_ids: list[str] = []
        for creator in report.top_creators[:top_n]:
            person_id = await self.upsert_person(creator)
            if not person_id:
                continue
            note_body = self._format_note(report, creator)
            await self.create_note(person_id, note_body)
            created_ids.append(person_id)
        log.info(f"CRM 共录入 {len(created_ids)} 条线索")
        return created_ids

    def _format_note(self, report: AnalysisReport, creator: ContentItem) -> str:
        ad = report.ad_advice
        topic = report.topic_analysis
        return (
            f"## ContentAdFlow 分析报告\n\n"
            f"**分析时间**：{report.generated_at:%Y-%m-%d %H:%M}\n"
            f"**平台**：{report.platform}　**关键词**：{report.keyword}\n\n"
            f"### 创作者信息\n"
            f"- 账号：{creator.author_name}（{creator.author_id}）\n"
            f"- 粉丝数：{creator.author_followers:,}\n"
            f"- 互动率：{creator.engagement_rate:.2%}\n"
            f"- 主页：{creator.url}\n\n"
            f"### 选题趋势\n"
            f"- 热门话题：{', '.join(topic.trending_topics[:3])}\n"
            f"- 爆款规律：{topic.viral_formula}\n\n"
            f"### 投放建议\n"
            f"**素材方向**\n"
            + "\n".join(f"- {d}" for d in ad.creative_directions)
            + f"\n\n**目标人群**：{ad.target_audience}\n"
            f"**出价策略**：{ad.bidding_strategy}\n"
            f"**投放时段**：{ad.best_posting_time}\n"
            f"**预估 CPM**：{ad.estimated_cpm_range}\n\n"
            f"### 风险提示\n{ad.risk_notes}\n"
        )

    def to_crm_record(self, item: ContentItem, note_body: str) -> CRMRecord:
        return CRMRecord(
            person_name=item.author_name or item.author_id,
            person_handle=item.author_id,
            platform=item.platform,
            follower_count=item.author_followers,
            profile_url=item.url,
            note_body=note_body,
        )
