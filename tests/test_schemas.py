from datetime import datetime
from models.schemas import (
    ContentItem,
    TopicAnalysis,
    AdAdvice,
    AnalysisReport,
    CRMRecord,
)


def _make_item(**kwargs) -> ContentItem:
    defaults = dict(
        id="douyin_u001_v001",
        platform="douyin",
        title="测试视频标题",
        content="测试内容正文",
        author_name="测试用户",
        author_id="u001",
        author_followers=50_000,
        likes=2000,
        comments=100,
        shares=50,
        tags=["健身", "减脂"],
        url="https://www.douyin.com/video/v001",
        crawled_at=datetime.now(),
    )
    defaults.update(kwargs)
    return ContentItem(**defaults)


def test_content_item_engagement_rate():
    item = _make_item(author_followers=100_000, likes=3000)
    assert abs(item.engagement_rate - 0.03) < 1e-9


def test_content_item_engagement_rate_zero_followers():
    item = _make_item(author_followers=0, likes=999)
    assert item.engagement_rate == 0.0


def test_content_item_defaults():
    item = _make_item()
    assert item.shares == 50
    assert "健身" in item.tags


def test_topic_analysis_valid():
    ta = TopicAnalysis(
        trending_topics=["减脂", "健身"],
        sentiment="positive",
        content_type_distribution={"知识科普": 0.6, "生活记录": 0.4},
        viral_formula="真实故事 + 数据对比",
        recommended_keywords=["减脂餐", "有氧运动"],
    )
    assert ta.sentiment == "positive"
    assert len(ta.trending_topics) == 2


def test_ad_advice_valid():
    ad = AdAdvice(
        creative_directions=["对比前后效果", "专家测评"],
        target_audience="18-35岁女性，关注健康减重",
        bidding_strategy="OCPM，建议起投30元",
        best_posting_time="工作日晚20:00-22:00",
        estimated_cpm_range="30-60元",
        risk_notes="注意广告法用词，避免极端化表述",
    )
    assert len(ad.creative_directions) == 2


def test_analysis_report_serialization():
    item = _make_item()
    ta = TopicAnalysis(
        trending_topics=["减脂"],
        sentiment="positive",
        content_type_distribution={"知识科普": 1.0},
        viral_formula="真实故事",
        recommended_keywords=["减脂餐"],
    )
    ad = AdAdvice(
        creative_directions=["对比效果"],
        target_audience="18-35岁女性",
        bidding_strategy="OCPM 30元",
        best_posting_time="晚20:00",
        estimated_cpm_range="30-60元",
        risk_notes="注意合规",
    )
    report = AnalysisReport(
        items_analyzed=1,
        platform="douyin",
        keyword="减脂",
        topic_analysis=ta,
        ad_advice=ad,
        top_creators=[item],
    )
    dumped = report.model_dump_json()
    assert "减脂" in dumped
    assert "douyin" in dumped


def test_crm_record():
    rec = CRMRecord(
        person_name="测试用户",
        person_handle="u001",
        platform="douyin",
        follower_count=50_000,
        profile_url="https://www.douyin.com/user/u001",
        note_body="## 投放建议\n测试内容",
    )
    assert rec.twenty_person_id is None
