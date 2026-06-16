from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class ContentItem(BaseModel):
    """爬虫输出的标准化内容单元"""

    id: str  # f"{platform}_{author_id}_{post_id}"，用于去重
    platform: Literal["douyin", "xiaohongshu"]
    title: str
    content: str
    author_name: str
    author_id: str
    author_followers: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    tags: list[str] = Field(default_factory=list)
    url: str
    crawled_at: datetime = Field(default_factory=datetime.now)

    @property
    def engagement_rate(self) -> float:
        """互动率 = likes / followers，分母为 0 时返回 0"""
        if self.author_followers <= 0:
            return 0.0
        return self.likes / self.author_followers


class TopicAnalysis(BaseModel):
    """Claude 选题分析输出"""

    trending_topics: list[str] = Field(description="当前 TOP5 热门话题")
    sentiment: Literal["positive", "neutral", "negative", "mixed"]
    content_type_distribution: dict[str, float] = Field(
        description="内容类型分布，如 {'知识科普': 0.35, '生活记录': 0.25}"
    )
    viral_formula: str = Field(description="爆款内容规律总结，一句话")
    recommended_keywords: list[str] = Field(description="建议追热点的关键词，3-5个")


class AdAdvice(BaseModel):
    """Claude 投放建议输出"""

    creative_directions: list[str] = Field(description="广告素材创意方向，3-5条")
    target_audience: str = Field(description="目标人群画像，含年龄/性别/兴趣标签")
    bidding_strategy: str = Field(description="出价策略建议（OCPM/OCPC 及价格思路）")
    best_posting_time: str = Field(description="最佳投放时段")
    estimated_cpm_range: str = Field(description="预估 CPM 区间（文字描述）")
    risk_notes: str = Field(description="风险提示")


class AnalysisReport(BaseModel):
    """pipeline 完整输出报告"""

    items_analyzed: int
    platform: str
    keyword: str
    topic_analysis: TopicAnalysis
    ad_advice: AdAdvice
    top_creators: list[ContentItem] = Field(description="高潜力创作者，按互动率降序")
    generated_at: datetime = Field(default_factory=datetime.now)


class CRMRecord(BaseModel):
    """写入 Twenty CRM 的线索记录"""

    person_name: str
    person_handle: str  # 平台账号 ID
    platform: str
    follower_count: int
    profile_url: str
    note_body: str  # 投放建议摘要（Markdown）
    twenty_person_id: str | None = None
