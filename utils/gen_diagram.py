#!/usr/bin/env python3
"""生成项目架构图，写入 docs/architecture.md"""
from pathlib import Path

MERMAID = """
```mermaid
flowchart LR
    CLI["🖥️ CLI 入口\\npipeline.py\\n--platform --keyword"]
    CLI --> CRAWLER

    subgraph CRAWLER["crawler/ — 数据采集层"]
        DY["DouyinCrawler\\nPlaywright 拦截\\n/aweme/v1/ API"]
        XHS["XiaohongshuCrawler\\naiohttp + Jina Reader"]
    end

    CRAWLER --> ITEMS["ContentItem 列表\\nPydantic 标准化"]
    ITEMS --> ANALYZER

    subgraph ANALYZER["analyzer/ — Claude 分析层"]
        TA["TopicAnalyzer\\nClaude claude-sonnet-4-5\\n+ Prompt Caching"]
        AA["AdAdvisor\\nClaude claude-sonnet-4-5\\n+ Prompt Caching"]
    end

    ANALYZER --> REPORT["AnalysisReport\\n选题趋势 + 投放建议\\n高潜力创作者"]

    REPORT --> OUTPUT["output/\\nreport_*.json"]
    REPORT --> CRM

    subgraph CRM["crm/ — CRM 集成层"]
        TC["TwentyClient\\nREST API\\nupsert_person + create_note"]
    end

    CRM --> TWENTY[("Twenty CRM\\nPeople + Notes")]

    style CLI fill:#4A9EFF,color:#fff
    style CRAWLER fill:#FF6B6B,color:#fff
    style ANALYZER fill:#6BCB77,color:#fff
    style CRM fill:#FFD93D,color:#333
    style REPORT fill:#845EC2,color:#fff
```
"""

ASCII_DIAGRAM = """
┌─────────────────────────────────────────────────────────────────────┐
│                    ContentAdFlow Pipeline                           │
└─────────────────────────────────────────────────────────────────────┘

  CLI (pipeline.py)
  --platform douyin/xiaohongshu  --keyword xxx  --limit N
       │
       ▼
  ┌─────────────────────────────────┐
  │        crawler/                 │
  │  ┌─────────────────────────┐   │
  │  │ DouyinCrawler           │   │
  │  │ Playwright → /aweme/v1/ │   │
  │  └─────────────────────────┘   │
  │  ┌─────────────────────────┐   │
  │  │ XiaohongshuCrawler      │   │
  │  │ aiohttp + Jina Reader   │   │
  │  └─────────────────────────┘   │
  └─────────────┬───────────────────┘
                │  list[ContentItem]
                ▼
  ┌─────────────────────────────────┐
  │        analyzer/                │
  │  ┌─────────────────────────┐   │
  │  │ TopicAnalyzer           │   │
  │  │ Claude + Prompt Cache   │   │
  │  │ → TopicAnalysis         │   │
  │  └─────────────────────────┘   │
  │  ┌─────────────────────────┐   │
  │  │ AdAdvisor               │   │
  │  │ Claude + Prompt Cache   │   │
  │  │ → AdAdvice              │   │
  │  └─────────────────────────┘   │
  └─────────────┬───────────────────┘
                │  AnalysisReport
        ┌───────┴────────┐
        ▼                ▼
  output/*.json    ┌──────────────────┐
  (本地存档)       │      crm/        │
                   │  TwentyClient    │
                   │  REST API        │
                   └────────┬─────────┘
                            │
                            ▼
                   Twenty CRM
                   People + Notes
"""

CONTENT = f"""# ContentAdFlow — 架构图

## Mermaid 流程图

{MERMAID}

## ASCII 架构图

```
{ASCII_DIAGRAM}
```

## 模块说明

| 模块 | 文件 | 职责 |
|------|------|------|
| 数据采集 | `crawler/douyin.py` | Playwright headless，拦截抖音 `/aweme/v1/` API 响应 |
| 数据采集 | `crawler/xiaohongshu.py` | aiohttp + Jina Reader，抓取小红书搜索结果 |
| 数据契约 | `models/schemas.py` | Pydantic 数据模型，ContentItem / AnalysisReport 等 |
| 选题分析 | `analyzer/topic_analyzer.py` | Claude API + Prompt Caching，输出 TopicAnalysis |
| 投放建议 | `analyzer/ad_advisor.py` | Claude API + Prompt Caching，输出 AdAdvice |
| CRM 集成 | `crm/twenty_client.py` | Twenty CRM REST API，upsert_person + create_note |
| 主入口 | `pipeline.py` | CLI 参数解析，串联三层，Rich 终端输出 |

## 面试亮点

| 方向 | 亮点 |
|------|------|
| **产品** | 用数据解决"靠直觉选题"痛点；Pydantic schema 体现产品思维（数据契约先行） |
| **销售** | CRM 自动录入腰部创作者（1w-500w粉丝、互动率>2%），节省人工 outreach 时间 |
| **投手** | Claude 输出覆盖素材方向+人群画像+出价策略；Prompt Caching 降低批量分析成本约 90% |
"""

if __name__ == "__main__":
    docs_dir = Path(__file__).parent.parent / "docs"
    docs_dir.mkdir(exist_ok=True)
    out = docs_dir / "architecture.md"
    out.write_text(CONTENT, encoding="utf-8")
    print(f"架构图已生成: {out}")
    print(ASCII_DIAGRAM)
