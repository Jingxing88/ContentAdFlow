import json
import os
import anthropic

from models.schemas import TopicAnalysis, AdAdvice
from utils.logger import get_logger

log = get_logger("analyzer")

_SYSTEM_PROMPT_TEMPLATE = """你是抖音/小红书广告投放专家，擅长根据内容趋势制定精准的投放策略。
根据提供的选题分析报告，输出结构化投放建议。

输出格式严格为 JSON，不要包含任何额外文字，必须符合以下 schema：
{schema}

字段说明：
- creative_directions: 广告素材创意方向，3-5 条，每条一句话描述
- target_audience: 目标人群画像，包含年龄范围/性别比例/兴趣标签
- bidding_strategy: 出价策略（OCPM/OCPC）及价格区间思路
- best_posting_time: 最佳投放时段，如"工作日晚 20:00-22:00"
- estimated_cpm_range: 预估 CPM 区间，如"30-60元（竞争中等赛道）"
- risk_notes: 风险提示，如内容合规、竞品情况等
"""

_FALLBACK = AdAdvice(
    creative_directions=["数据解析失败，请重试"],
    target_audience="未知",
    bidding_strategy="未知",
    best_posting_time="未知",
    estimated_cpm_range="未知",
    risk_notes="数据解析失败，请检查日志",
)


class AdAdvisor:
    def __init__(self):
        kwargs = {}
        if base_url := os.getenv("ANTHROPIC_BASE_URL"):
            kwargs["base_url"] = base_url
        self._client = anthropic.Anthropic(**kwargs)
        self._system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(
            schema=json.dumps(AdAdvice.model_json_schema(), ensure_ascii=False, indent=2)
        )

    def generate_advice(
        self, topic: TopicAnalysis, platform: str, keyword: str
    ) -> AdAdvice:
        topic_summary = (
            f"平台：{platform}\n"
            f"关键词：{keyword}\n"
            f"热门话题：{', '.join(topic.trending_topics)}\n"
            f"情感倾向：{topic.sentiment}\n"
            f"爆款规律：{topic.viral_formula}\n"
            f"内容类型分布：{json.dumps(topic.content_type_distribution, ensure_ascii=False)}\n"
            f"推荐关键词：{', '.join(topic.recommended_keywords)}"
        )
        user_msg = f"请根据以下选题分析报告，生成投放建议：\n\n{topic_summary}"

        try:
            response = self._client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=2048,
                system=[
                    {
                        "type": "text",
                        "text": self._system_prompt,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": user_msg}],
            )
        except anthropic.APIError as e:
            log.error(f"Claude API 调用失败: {e}")
            return _FALLBACK

        usage = response.usage
        log.info(
            f"AdAdvisor usage — input: {usage.input_tokens}, "
            f"cache_read: {getattr(usage, 'cache_read_input_tokens', 0)}, "
            f"cache_create: {getattr(usage, 'cache_creation_input_tokens', 0)}, "
            f"output: {usage.output_tokens}"
        )

        raw = next((b.text for b in response.content if b.type == "text"), "")
        return self._parse(raw)

    def _parse(self, raw: str) -> AdAdvice:
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
            text = text.rsplit("```", 1)[0].strip()
        try:
            data = json.loads(text)
            return AdAdvice(**data)
        except Exception as e:
            log.warning(f"AdAdvice JSON 解析失败: {e}\nraw={raw[:200]}")
            return _FALLBACK
