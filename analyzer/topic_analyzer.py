import json
import os
import anthropic

from models.schemas import ContentItem, TopicAnalysis
from utils.logger import get_logger

log = get_logger("analyzer")

_SYSTEM_PROMPT_TEMPLATE = """你是一名资深内容运营分析师，专注于短视频平台内容趋势分析。
你的任务是分析一批内容数据，输出结构化的选题趋势报告。

输出格式严格为 JSON，不要包含任何额外文字，必须符合以下 schema：
{schema}

字段说明：
- trending_topics: 当前 TOP5 热门话题，字符串列表
- sentiment: 内容整体情感倾向，只能是 positive/neutral/negative/mixed 之一
- content_type_distribution: 内容类型占比，key 为类型名，value 为 0~1 的小数，总和约为 1
- viral_formula: 爆款内容规律，用一句话总结共同特征
- recommended_keywords: 建议追热点的关键词，3-5 个
"""

_FALLBACK = TopicAnalysis(
    trending_topics=["数据解析失败"],
    sentiment="neutral",
    content_type_distribution={"未知": 1.0},
    viral_formula="数据解析失败，请检查日志",
    recommended_keywords=["待补充"],
)


class TopicAnalyzer:
    def __init__(self):
        kwargs = {}
        if base_url := os.getenv("ANTHROPIC_BASE_URL"):
            kwargs["base_url"] = base_url
        self._client = anthropic.Anthropic(**kwargs)
        self._system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(
            schema=json.dumps(TopicAnalysis.model_json_schema(), ensure_ascii=False, indent=2)
        )

    def analyze_batch(self, items: list[ContentItem], platform: str) -> TopicAnalysis:
        if not items:
            log.warning("analyze_batch 收到空列表，返回 fallback")
            return _FALLBACK

        content_summary = self._format_items(items)
        user_msg = f"请分析以下来自{platform}的{len(items)}条内容：\n\n{content_summary}"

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
            f"TopicAnalyzer usage — input: {usage.input_tokens}, "
            f"cache_read: {getattr(usage, 'cache_read_input_tokens', 0)}, "
            f"cache_create: {getattr(usage, 'cache_creation_input_tokens', 0)}, "
            f"output: {usage.output_tokens}"
        )

        raw = next((b.text for b in response.content if b.type == "text"), "")
        return self._parse(raw)

    def _format_items(self, items: list[ContentItem]) -> str:
        lines = []
        for i, item in enumerate(items, 1):
            tags = " ".join(f"#{t}" for t in item.tags[:5])
            lines.append(
                f"{i}. 【{item.title[:60]}】"
                f" 赞{item.likes} 评{item.comments} 转{item.shares}"
                f" {tags}"
            )
        return "\n".join(lines)

    def _parse(self, raw: str) -> TopicAnalysis:
        # 去掉可能的 markdown 代码块包装
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
            text = text.rsplit("```", 1)[0].strip()
        try:
            data = json.loads(text)
            return TopicAnalysis(**data)
        except Exception as e:
            log.warning(f"TopicAnalysis JSON 解析失败: {e}\nraw={raw[:200]}")
            return _FALLBACK
