import json
from datetime import datetime
from unittest.mock import MagicMock, patch

from models.schemas import ContentItem, TopicAnalysis, AdAdvice


def _make_item(followers=50_000, likes=2000) -> ContentItem:
    return ContentItem(
        id="douyin_u001_v001",
        platform="douyin",
        title="健身减脂必看",
        content="分享我的减脂心得",
        author_name="健身博主",
        author_id="u001",
        author_followers=followers,
        likes=likes,
        comments=100,
        shares=50,
        tags=["健身", "减脂"],
        url="https://www.douyin.com/video/v001",
        crawled_at=datetime.now(),
    )


def _make_mock_response(payload: dict) -> MagicMock:
    """构造一个模拟 anthropic messages.create 返回值。"""
    text_block = MagicMock()
    text_block.type = "text"
    text_block.text = json.dumps(payload, ensure_ascii=False)

    usage = MagicMock()
    usage.input_tokens = 500
    usage.output_tokens = 200
    usage.cache_read_input_tokens = 300
    usage.cache_creation_input_tokens = 0

    response = MagicMock()
    response.content = [text_block]
    response.usage = usage
    return response


class TestTopicAnalyzer:
    def test_analyze_batch_success(self):
        from analyzer.topic_analyzer import TopicAnalyzer

        payload = {
            "trending_topics": ["减脂", "健身", "饮食", "运动", "体重"],
            "sentiment": "positive",
            "content_type_distribution": {"知识科普": 0.6, "生活记录": 0.4},
            "viral_formula": "真实前后对比 + 数据量化",
            "recommended_keywords": ["减脂餐", "有氧运动", "健身打卡"],
        }
        mock_resp = _make_mock_response(payload)

        with patch("anthropic.Anthropic") as MockClient:
            MockClient.return_value.messages.create.return_value = mock_resp
            analyzer = TopicAnalyzer()
            result = analyzer.analyze_batch([_make_item()], "douyin")

        assert isinstance(result, TopicAnalysis)
        assert result.sentiment == "positive"
        assert len(result.trending_topics) == 5

    def test_analyze_batch_empty(self):
        from analyzer.topic_analyzer import TopicAnalyzer, _FALLBACK

        with patch("anthropic.Anthropic"):
            analyzer = TopicAnalyzer()
            result = analyzer.analyze_batch([], "douyin")

        assert result == _FALLBACK

    def test_analyze_batch_json_parse_failure(self):
        from analyzer.topic_analyzer import TopicAnalyzer, _FALLBACK

        bad_block = MagicMock()
        bad_block.type = "text"
        bad_block.text = "这不是 JSON"
        usage = MagicMock()
        usage.input_tokens = 100
        usage.output_tokens = 10
        bad_resp = MagicMock()
        bad_resp.content = [bad_block]
        bad_resp.usage = usage

        with patch("anthropic.Anthropic") as MockClient:
            MockClient.return_value.messages.create.return_value = bad_resp
            analyzer = TopicAnalyzer()
            result = analyzer.analyze_batch([_make_item()], "douyin")

        assert result == _FALLBACK

    def test_format_items(self):
        from analyzer.topic_analyzer import TopicAnalyzer

        with patch("anthropic.Anthropic"):
            analyzer = TopicAnalyzer()
        items = [_make_item() for _ in range(3)]
        formatted = analyzer._format_items(items)
        assert "健身减脂必看" in formatted
        assert "赞" in formatted


class TestAdAdvisor:
    def test_generate_advice_success(self):
        from analyzer.ad_advisor import AdAdvisor

        payload = {
            "creative_directions": ["对比前后效果图", "专家科普减脂误区"],
            "target_audience": "18-35岁女性，关注健康减重、体型管理",
            "bidding_strategy": "OCPM，建议起投 30-50 元，逐步放量",
            "best_posting_time": "工作日晚 20:00-22:00，周末午间 12:00-14:00",
            "estimated_cpm_range": "30-60元（中等竞争赛道）",
            "risk_notes": "避免极端化表述，注意广告法合规",
        }
        mock_resp = _make_mock_response(payload)

        topic = TopicAnalysis(
            trending_topics=["减脂"],
            sentiment="positive",
            content_type_distribution={"知识科普": 1.0},
            viral_formula="真实故事",
            recommended_keywords=["减脂餐"],
        )

        with patch("anthropic.Anthropic") as MockClient:
            MockClient.return_value.messages.create.return_value = mock_resp
            advisor = AdAdvisor()
            result = advisor.generate_advice(topic, "douyin", "减脂")

        assert isinstance(result, AdAdvice)
        assert len(result.creative_directions) == 2
        assert "OCPM" in result.bidding_strategy

    def test_generate_advice_json_failure(self):
        from analyzer.ad_advisor import AdAdvisor, _FALLBACK

        bad_block = MagicMock()
        bad_block.type = "text"
        bad_block.text = "invalid"
        usage = MagicMock()
        usage.input_tokens = 100
        usage.output_tokens = 10
        bad_resp = MagicMock()
        bad_resp.content = [bad_block]
        bad_resp.usage = usage

        topic = TopicAnalysis(
            trending_topics=["减脂"],
            sentiment="positive",
            content_type_distribution={"知识科普": 1.0},
            viral_formula="真实故事",
            recommended_keywords=["减脂餐"],
        )

        with patch("anthropic.Anthropic") as MockClient:
            MockClient.return_value.messages.create.return_value = bad_resp
            advisor = AdAdvisor()
            result = advisor.generate_advice(topic, "douyin", "减脂")

        assert result == _FALLBACK
