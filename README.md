# AI Expert Selector Agent

A conversational AI agent that **selects the most suitable domain expert** for a
technical question and then answers subsequent questions as that expert.

The primary use-case that motivated this project is exploring Milvus vector
database **高可用 / 双活 / 容灾（HA / Active-Active / Disaster Recovery）**
solutions, but the architecture is generic and easily extended to other domains.

---

## Architecture

```
User query
    │
    ▼
┌──────────────────────────┐
│  ExpertSelectorAgent      │  Phase 1: keyword-based expert routing
│  (src/agent.py)           │  Phase 2: answers as the selected expert
└──────────┬───────────────┘
           │
    ┌──────┴─────────────────────────────┐
    │                                    │
    ▼                                    ▼
src/experts.py                src/knowledge/
(expert database)             milvus_ha_dr.py
                              (built-in knowledge base)
    │
    ▼
src/prompts.py
(system prompt templates)
```

When `OPENAI_API_KEY` is set the agent uses the OpenAI Chat Completions API
for natural-language generation.  Without a key it falls back to a deterministic
response built from the built-in knowledge base — useful for testing and CI.

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) configure your API key
cp .env.example .env
# edit .env and set OPENAI_API_KEY=sk-...

# 3a. Interactive REPL
python main.py

# 3b. Built-in demo (mirrors the Milvus HA/DR problem statement)
python main.py --demo

# 3c. Demo without API key (deterministic fallback)
python main.py --demo --no-llm
```

---

## Demo Output (excerpt)

```
【Agent】

---
**选定专家：冯思阳 (SimFG)**
GitHub：https://github.com/SimFG
所属机构：Zilliz（Milvus 商业化公司）
细分领域：Milvus CDC（变更数据捕获）与跨集群容灾复制

**为什么选他（三句话）：**
1. 他是 Milvus 官方 CDC 项目的核心创始人和主要维护者，该项目是
   Milvus 目前唯一官方支持的跨集群实时同步工具，直接支撑双活/容灾场景。
2. 近年来他持续活跃在 Milvus 开源社区，主导了 Milvus 2.4/2.5 中
   WAL 流式架构的核心设计。
3. 他积累了大量真实的生产级双活/容灾落地经验，能给出精准、可操作的方案。
---

请详细描述您的问题，我将以该专家的视角为您深入分析。
```

---

## Running Tests

```bash
pytest tests/ -v
```

All 30 tests run without an API key.

---

## Project Structure

```
ai-agent/
├── main.py                        # CLI entry point
├── requirements.txt
├── src/
│   ├── agent.py                   # ExpertSelectorAgent class
│   ├── experts.py                 # Expert database & keyword routing
│   ├── prompts.py                 # System prompt templates
│   └── knowledge/
│       └── milvus_ha_dr.py        # Milvus HA/DR knowledge base
└── tests/
    └── test_agent.py              # 30 unit / integration tests
```

---

## Adding New Experts

Edit `src/experts.py` and add a new `Expert` instance to the `EXPERTS` list.
The keyword-routing in `find_expert_by_keywords()` will automatically consider
it for future queries.

---

## Environment Variables

| Variable        | Default   | Description                        |
|-----------------|-----------|------------------------------------|
| `OPENAI_API_KEY`| *(unset)* | Enables LLM-based responses        |
| `OPENAI_MODEL`  | `gpt-4o`  | Model used for chat completions    |

