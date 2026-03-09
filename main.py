#!/usr/bin/env python3
"""
AI Agent — CLI entry point.

Usage:
    python main.py                  # interactive REPL
    python main.py --demo           # run the built-in Milvus HA/DR demo
    python main.py --help
"""

from __future__ import annotations

import argparse
import os
import sys

# Load .env if present (OPENAI_API_KEY, OPENAI_MODEL, etc.)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from src.agent import ExpertSelectorAgent


# ---------------------------------------------------------------------------
# Demo scenario — mirrors the problem statement exactly
# ---------------------------------------------------------------------------

DEMO_TURN_1 = (
    "我想探讨【milvus 向量数据库】里的【双活/容灾方案】。\n"
    "先别回答。\n\n"
    "请你先选一位最适合的领域顶尖大咖来思考它。\n"
    "该专家必须在该细分领域有很强的技术和源码理解能力，"
    " 最近几年一直活跃在开源社区 milvus，对 milvus 有核心贡献。"
    "请根据 milvus 官方文档和 github 仓库，给出 milvus 最新的双活容灾方案。\n"
    "如果你不确定该选谁，可以先反问我2个定位问题再选。\n\n"
    "先输出\n"
    "1.你选谁，他对应的细分领域\n"
    "2.为啥选他，三句话\n"
    "然后再让我描述详细的问题。"
)

DEMO_TURN_2 = (
    "请给出 Milvus 2.5 最新的双活容灾方案，"
    "包括架构图、核心组件 CDC 的工作原理、以及具体的部署步骤和注意事项。"
)


def run_demo(agent: ExpertSelectorAgent) -> None:
    separator = "\n" + "=" * 72 + "\n"

    print(separator)
    print("【用户】\n")
    print(DEMO_TURN_1)
    print(separator)
    response1 = agent.chat(DEMO_TURN_1)
    print("【Agent】\n")
    print(response1)

    print(separator)
    print("【用户】\n")
    print(DEMO_TURN_2)
    print(separator)
    response2 = agent.chat(DEMO_TURN_2)
    print("【Agent】\n")
    print(response2)
    print(separator)


def run_interactive(agent: ExpertSelectorAgent) -> None:
    print("AI Expert Selector Agent — 输入 'exit' 或 Ctrl-D 退出，'reset' 重置\n")
    while True:
        try:
            user_input = input("你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break

        if not user_input:
            continue
        if user_input.lower() == "exit":
            print("再见！")
            break
        if user_input.lower() == "reset":
            agent.reset()
            print("[Agent 已重置]\n")
            continue

        response = agent.chat(user_input)
        print(f"\nAgent: {response}\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI Expert Selector Agent for technical questions"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in Milvus HA/DR demonstration scenario",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Disable LLM and use deterministic fallback responses",
    )
    args = parser.parse_args()

    use_llm = not args.no_llm
    agent = ExpertSelectorAgent(use_llm=use_llm)

    if args.demo:
        run_demo(agent)
    else:
        run_interactive(agent)


if __name__ == "__main__":
    main()
