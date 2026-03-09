"""
ExpertSelectorAgent — core agent class.

The agent runs a two-phase conversation:

  Phase 1 (SELECTING):
    The user's initial message is analysed.  The best-matching expert is
    chosen from the experts database and presented to the user.

  Phase 2 (ANSWERING):
    Once an expert has been selected, every subsequent user message is
    answered with the agent speaking *as* that expert, drawing on both
    the LLM and the built-in knowledge base.

When an OpenAI API key is available the LLM is used for natural-language
generation.  When no key is configured the agent falls back to a
deterministic, rule-based response so the system can be demonstrated and
tested without API access.
"""

from __future__ import annotations

import os
from enum import Enum, auto
from typing import List, Optional

from src.experts import Expert, find_expert_by_keywords
from src.prompts import EXPERT_SELECTOR_SYSTEM, build_domain_expert_system_prompt
from src.knowledge.milvus_ha_dr import get_knowledge


# ---------------------------------------------------------------------------
# Internal state
# ---------------------------------------------------------------------------

class Phase(Enum):
    SELECTING = auto()   # waiting to select an expert
    ANSWERING = auto()   # expert selected; now answering as that expert


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class ExpertSelectorAgent:
    """
    A stateful conversational agent that:
    1. Selects the best domain expert for the user's question.
    2. Answers subsequent questions by embodying that expert.
    """

    def __init__(self, use_llm: bool = True):
        self._phase = Phase.SELECTING
        self._selected_expert: Optional[Expert] = None
        self._history: List[dict] = []
        self._use_llm = use_llm and self._llm_available()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def chat(self, user_message: str) -> str:
        """Process a user message and return the agent's response."""
        self._history.append({"role": "user", "content": user_message})

        if self._phase == Phase.SELECTING:
            response = self._handle_selection(user_message)
        else:
            response = self._handle_answering(user_message)

        self._history.append({"role": "assistant", "content": response})
        return response

    def reset(self) -> None:
        """Reset the agent to its initial state."""
        self._phase = Phase.SELECTING
        self._selected_expert = None
        self._history = []

    @property
    def selected_expert(self) -> Optional[Expert]:
        return self._selected_expert

    @property
    def phase(self) -> Phase:
        return self._phase

    # ------------------------------------------------------------------
    # Phase handlers
    # ------------------------------------------------------------------

    def _handle_selection(self, user_message: str) -> str:
        expert = find_expert_by_keywords(user_message)
        self._selected_expert = expert
        self._phase = Phase.ANSWERING

        if self._use_llm:
            return self._llm_selection_response(user_message, expert)
        return expert.format_selection_output()

    def _handle_answering(self, user_message: str) -> str:
        assert self._selected_expert is not None

        if self._use_llm:
            return self._llm_answer_response(user_message)
        return self._fallback_answer(user_message)

    # ------------------------------------------------------------------
    # LLM-based responses
    # ------------------------------------------------------------------

    @staticmethod
    def _llm_available() -> bool:
        return bool(os.getenv("OPENAI_API_KEY"))

    def _llm_selection_response(self, user_message: str, expert: Expert) -> str:
        try:
            import openai  # lazy import — not required for fallback mode
            client = openai.OpenAI()
            messages = [
                {"role": "system", "content": EXPERT_SELECTOR_SYSTEM},
                {"role": "user", "content": user_message},
            ]
            completion = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o"),
                messages=messages,
                temperature=0.3,
            )
            return completion.choices[0].message.content or expert.format_selection_output()
        except Exception:
            return expert.format_selection_output()

    def _llm_answer_response(self, user_message: str) -> str:
        try:
            import openai
            expert = self._selected_expert
            assert expert is not None

            system_prompt = build_domain_expert_system_prompt(expert)
            kb = get_knowledge(user_message)
            system_prompt += f"\n\n## 参考知识库\n\n{kb}"

            messages = [{"role": "system", "content": system_prompt}]
            # Include recent conversation history (last 10 turns)
            for msg in self._history[-10:]:
                messages.append(msg)

            client = openai.OpenAI()
            completion = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o"),
                messages=messages,
                temperature=0.5,
            )
            return completion.choices[0].message.content or self._fallback_answer(user_message)
        except Exception:
            return self._fallback_answer(user_message)

    # ------------------------------------------------------------------
    # Deterministic fallback (no API key required)
    # ------------------------------------------------------------------

    def _fallback_answer(self, user_message: str) -> str:
        expert = self._selected_expert
        assert expert is not None

        kb = get_knowledge(user_message)
        header = (
            f"**[以 {expert.name} 的视角回答]**\n\n"
            f"以下是基于 Milvus 官方文档与 GitHub 仓库整理的"
            f"最新方案（Milvus 2.5.x）：\n\n"
        )
        return header + kb
