"""
Tests for the AI Expert Selector Agent.

These tests use only the deterministic (no-LLM) path so they can run
without an OpenAI API key in CI.
"""

from __future__ import annotations

import pytest

from src.experts import (
    Expert,
    find_expert_by_keywords,
    SIMFG,
    XIAOFAN_LUAN,
    EXPERTS,
)
from src.prompts import build_domain_expert_system_prompt, EXPERT_SELECTOR_SYSTEM
from src.agent import ExpertSelectorAgent, Phase
from src.knowledge.milvus_ha_dr import get_knowledge, MILVUS_HA_DR_OVERVIEW


# ---------------------------------------------------------------------------
# Expert database tests
# ---------------------------------------------------------------------------

class TestExpertDatabase:
    def test_all_experts_have_required_fields(self):
        for expert in EXPERTS:
            assert expert.id
            assert expert.name
            assert expert.github
            assert expert.affiliation
            assert len(expert.domains) >= 1
            assert len(expert.keywords) >= 1
            assert expert.specialty
            assert expert.bio
            assert len(expert.why_selected) == 3, f"{expert.id} must have exactly 3 why_selected sentences"

    def test_expert_format_selection_output_contains_name(self):
        output = SIMFG.format_selection_output()
        assert SIMFG.name in output

    def test_expert_format_selection_output_contains_github(self):
        output = SIMFG.format_selection_output()
        assert SIMFG.github in output

    def test_expert_format_selection_output_contains_three_reasons(self):
        output = SIMFG.format_selection_output()
        for sentence in SIMFG.why_selected:
            # At least the beginning of each sentence should appear
            assert sentence[:20] in output


# ---------------------------------------------------------------------------
# Keyword-based expert selection tests
# ---------------------------------------------------------------------------

class TestFindExpertByKeywords:
    def test_milvus_dr_query_selects_simfg(self):
        query = "我想了解 Milvus 向量数据库的双活容灾方案"
        expert = find_expert_by_keywords(query)
        assert expert.id == SIMFG.id

    def test_cdc_keyword_selects_simfg(self):
        expert = find_expert_by_keywords("Milvus CDC 跨集群复制")
        assert expert.id == SIMFG.id

    def test_disaster_recovery_english_selects_simfg(self):
        expert = find_expert_by_keywords("Milvus disaster recovery active-active")
        assert expert.id == SIMFG.id

    def test_ha_keyword_selects_simfg(self):
        expert = find_expert_by_keywords("Milvus HA 高可用部署")
        assert expert.id == SIMFG.id

    def test_index_keyword_selects_xiaofan(self):
        expert = find_expert_by_keywords("Milvus HNSW index build performance")
        assert expert.id == XIAOFAN_LUAN.id

    def test_empty_query_returns_first_expert(self):
        # No keywords match → fall back to first expert (SIMFG)
        expert = find_expert_by_keywords("")
        assert expert.id == EXPERTS[0].id

    def test_unrelated_query_returns_default(self):
        expert = find_expert_by_keywords("今天天气怎么样")
        assert expert.id == EXPERTS[0].id


# ---------------------------------------------------------------------------
# Prompt tests
# ---------------------------------------------------------------------------

class TestPrompts:
    def test_expert_selector_system_is_non_empty(self):
        assert len(EXPERT_SELECTOR_SYSTEM) > 100

    def test_domain_expert_system_prompt_contains_expert_name(self):
        prompt = build_domain_expert_system_prompt(SIMFG)
        assert SIMFG.name in prompt

    def test_domain_expert_system_prompt_contains_github(self):
        prompt = build_domain_expert_system_prompt(SIMFG)
        assert SIMFG.github in prompt

    def test_domain_expert_system_prompt_contains_specialty(self):
        prompt = build_domain_expert_system_prompt(SIMFG)
        assert SIMFG.specialty in prompt


# ---------------------------------------------------------------------------
# Knowledge base tests
# ---------------------------------------------------------------------------

class TestKnowledgeBase:
    def test_get_knowledge_returns_string(self):
        kb = get_knowledge("ha_dr")
        assert isinstance(kb, str)
        assert len(kb) > 200

    def test_get_knowledge_milvus_ha_overview_not_empty(self):
        assert len(MILVUS_HA_DR_OVERVIEW) > 500

    def test_get_knowledge_chinese_keyword_双活(self):
        kb = get_knowledge("双活")
        assert "Milvus" in kb

    def test_get_knowledge_unknown_topic_returns_ha_dr(self):
        kb = get_knowledge("something_unknown")
        # Should fall back to HA/DR knowledge
        assert "Milvus" in kb

    def test_ha_dr_knowledge_mentions_cdc(self):
        assert "CDC" in MILVUS_HA_DR_OVERVIEW

    def test_ha_dr_knowledge_mentions_backup(self):
        assert "Backup" in MILVUS_HA_DR_OVERVIEW or "backup" in MILVUS_HA_DR_OVERVIEW

    def test_ha_dr_knowledge_mentions_version(self):
        assert "2.5" in MILVUS_HA_DR_OVERVIEW


# ---------------------------------------------------------------------------
# Agent (deterministic / no-LLM) tests
# ---------------------------------------------------------------------------

class TestExpertSelectorAgent:
    def _make_agent(self) -> ExpertSelectorAgent:
        return ExpertSelectorAgent(use_llm=False)

    def test_initial_phase_is_selecting(self):
        agent = self._make_agent()
        assert agent.phase == Phase.SELECTING
        assert agent.selected_expert is None

    def test_first_message_transitions_to_answering(self):
        agent = self._make_agent()
        agent.chat("我想了解 Milvus 双活容灾方案")
        assert agent.phase == Phase.ANSWERING

    def test_first_message_sets_selected_expert(self):
        agent = self._make_agent()
        agent.chat("Milvus 双活 CDC 容灾")
        assert agent.selected_expert is not None
        assert agent.selected_expert.id == SIMFG.id

    def test_first_response_contains_expert_name(self):
        agent = self._make_agent()
        response = agent.chat("Milvus 双活容灾")
        assert SIMFG.name in response

    def test_first_response_contains_github(self):
        agent = self._make_agent()
        response = agent.chat("Milvus 双活容灾")
        assert SIMFG.github in response

    def test_second_response_contains_knowledge_base(self):
        agent = self._make_agent()
        agent.chat("Milvus CDC 双活容灾")
        answer = agent.chat("请详细介绍 Milvus 2.5 的双活容灾方案")
        assert "CDC" in answer or "Milvus" in answer

    def test_reset_returns_to_initial_state(self):
        agent = self._make_agent()
        agent.chat("Milvus 双活容灾")
        assert agent.phase == Phase.ANSWERING
        agent.reset()
        assert agent.phase == Phase.SELECTING
        assert agent.selected_expert is None

    def test_problem_statement_scenario(self):
        """End-to-end smoke test that mirrors the exact problem statement."""
        agent = self._make_agent()
        turn1 = (
            "我想探讨【milvus 向量数据库】里的【双活/容灾方案】。"
            "请你先选一位最适合的领域顶尖大咖来思考它。"
            "先输出 1.你选谁，他对应的细分领域 2.为啥选他，三句话"
        )
        response1 = agent.chat(turn1)
        # Must present the expert
        assert agent.selected_expert is not None
        assert agent.selected_expert.id == SIMFG.id
        assert SIMFG.name in response1

        turn2 = (
            "请给出 Milvus 2.5 最新的双活容灾方案，"
            "包括架构图、CDC 工作原理和部署步骤。"
        )
        response2 = agent.chat(turn2)
        # Must provide substantive technical content
        assert len(response2) > 100
        assert "Milvus" in response2
