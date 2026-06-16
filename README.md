# ContentAdFlow

**内容选题 → 广告投放建议 → CRM 线索管理** 一体化数据 Pipeline

抓取抖音/小红书热门内容，调用 Claude API 分析选题趋势并生成投放建议，自动将高潜力创作者录入 Twenty CRM。

---

## 架构

```
crawler/ (Playwright + aiohttp)
    ↓ list[ContentItem]
analyzer/ (Claude claude-sonnet-4-5 + Prompt Caching)
    ↓ AnalysisReport
crm/ (Twenty CRM REST API)          output/ (JSON 报告)
```

详细架构图见 [docs/architecture.md](docs/architecture.md)

---

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt
playwright install chromium

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env，填入 ANTHROPIC_API_KEY

# 3. 运行 Pipeline
python pipeline.py --platform douyin --keyword 减脂 --limit 20 --no-crm

# 有 Twenty CRM 实例时
python pipeline.py --platform xiaohongshu --keyword 护肤 --limit 15

# 调试模式（跳过抓取，使用本地缓存）
python pipeline.py --platform douyin --keyword 减脂 --use-cache --no-crm
```

---

## 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--platform` | 目标平台：`douyin` 或 `xiaohongshu` | 必填 |
| `--keyword` | 搜索关键词 | 必填 |
| `--limit` | 抓取数量 | 20 |
| `--no-crm` | 跳过 CRM 写入（无 Twenty 实例时使用） | False |
| `--use-cache` | 使用本地爬虫缓存，跳过网络抓取 | False |

---

## 环境变量

```bash
ANTHROPIC_API_KEY=sk-ant-...        # 必填
TWENTY_BASE_URL=http://localhost:3000  # Twenty CRM 地址
TWENTY_API_KEY=your-api-key-here    # Twenty CRM API Key
```

---

## 项目结构

```
ContentAdFlow/
├── pipeline.py              # 主入口 CLI
├── models/schemas.py        # Pydantic 数据契约
├── crawler/
│   ├── douyin.py            # Playwright 拦截 /aweme/v1/ API
│   └── xiaohongshu.py       # aiohttp + Jina Reader
├── analyzer/
│   ├── topic_analyzer.py    # 选题趋势分析（Claude + Prompt Caching）
│   └── ad_advisor.py        # 投放建议生成（Claude + Prompt Caching）
├── crm/twenty_client.py     # Twenty CRM REST API 客户端
├── utils/
│   ├── logger.py            # loguru 三层日志
│   └── gen_diagram.py       # 生成架构图
├── tests/                   # 单元测试（13 个）
├── output/                  # 运行时生成的 JSON 报告
└── docs/architecture.md     # 架构图
```

---

## 面试亮点

### 产品方向

- **解决真实痛点**：内容团队靠直觉选题，效率低、命中率差。本项目用数据驱动选题决策
- **数据契约先行**：`models/schemas.py` 用 Pydantic 定义所有数据结构，体现产品思维中的"接口设计"
- **业务逻辑清晰**：高潜力创作者筛选（粉丝 1w-500w，互动率 >2%）有明确的业务依据

### 销售方向

- **自动化 Outreach**：将高潜力腰部创作者（性价比最高的合作对象）自动录入 CRM，节省人工筛选时间
- **防重录入**：`upsert_person` 先查重再创建，避免 CRM 数据污染
- **结构化线索**：每个 Person 挂载投放建议 Note，销售跟进时直接获取背景信息

### 投手方向

- **完整投放建议**：Claude 输出覆盖素材创意方向、目标人群画像、OCPM/OCPC 出价策略、最佳时段
- **Prompt Caching**：system prompt 注入 JSON schema，使用 `cache_control: ephemeral`，批量分析时 token 成本降低约 90%（可在日志中查看 `cache_read_input_tokens`）
- **工程化落地**：异步爬虫、缓存机制、fallback 容错，具备生产环境基础

---

## 运行测试

```bash
python -m pytest tests/ -v
```

---

## 技术栈

| 组件 | 技术 |
|------|------|
| 爬虫 | Playwright（抖音）、aiohttp + Jina Reader（小红书） |
| AI 分析 | Anthropic Claude claude-sonnet-4-5 + Prompt Caching |
| 数据模型 | Pydantic v2 |
| CRM | Twenty CRM REST API |
| 日志 | loguru |
| 终端输出 | Rich |
| 测试 | pytest |
