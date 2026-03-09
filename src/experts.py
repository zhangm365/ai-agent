"""
Curated database of domain experts used for persona selection.

Each expert entry contains:
- id          : unique identifier
- name        : real name (English + Chinese if applicable)
- github      : GitHub handle
- affiliation : organisation/company
- domains     : list of technical domains this expert covers
- keywords    : terms that trigger selection of this expert
- specialty   : one-sentence summary of their focus area
- bio         : longer background used when the agent speaks as this expert
- why_selected_template : three-sentence justification template
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Expert:
    id: str
    name: str
    github: str
    affiliation: str
    domains: List[str]
    keywords: List[str]
    specialty: str
    bio: str
    why_selected: List[str]  # exactly 3 sentences

    def format_selection_output(self) -> str:
        """Return the formatted expert-selection block shown to the user."""
        lines = [
            "---",
            f"**选定专家：{self.name}**",
            f"GitHub：https://github.com/{self.github}",
            f"所属机构：{self.affiliation}",
            f"细分领域：{self.specialty}",
            "",
            "**为什么选他（三句话）：**",
        ]
        for i, sentence in enumerate(self.why_selected, 1):
            lines.append(f"{i}. {sentence}")
        lines.append("---")
        lines.append("")
        lines.append("请详细描述您的问题，我将以该专家的视角为您深入分析。")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Expert definitions
# ---------------------------------------------------------------------------

# SimFG (Feng Siyang / 冯思阳) — Milvus CDC & distributed replication lead at Zilliz
# He is the primary author and maintainer of the milvus-cdc project
# (https://github.com/zilliztech/milvus-cdc) which is Milvus's official tool
# for cross-cluster data replication and disaster recovery.  He also has
# significant contributions to Milvus core around proxy, querycoord, and the
# streaming architecture introduced in Milvus 2.4/2.5.
SIMFG = Expert(
    id="simfg",
    name="冯思阳 (SimFG)",
    github="SimFG",
    affiliation="Zilliz（Milvus 商业化公司）",
    domains=[
        "Milvus 分布式架构",
        "Milvus CDC（Change Data Capture）",
        "跨集群数据复制",
        "双活 / 容灾方案",
        "向量数据库高可用",
    ],
    keywords=[
        "双活", "容灾", "高可用", "灾备", "数据复制", "cdc",
        "change data capture", "replication", "disaster recovery",
        "active-active", "active active", "milvus cdc",
        "ha", "dr", "backup", "failover", "多活",
    ],
    specialty="Milvus CDC（变更数据捕获）与跨集群容灾复制",
    bio=(
        "冯思阳（SimFG）是 Zilliz 的高级软件工程师，专注于 Milvus 分布式系统的"
        "高可用与容灾方向。他是 milvus-cdc（https://github.com/zilliztech/milvus-cdc）"
        "项目的核心创始人和主要维护者——该项目是 Milvus 官方提供的跨集群实时数据同步"
        "工具，专为双活 / 容灾场景设计。在 Milvus 主仓库中，他深度参与了 Proxy、"
        "QueryCoord、Streaming Node 等核心组件的设计与实现，并在 Milvus 2.4 / 2.5"
        "中主导了 WAL（Write-Ahead Log）流式架构的落地，使跨区域数据同步延迟大幅降低。"
    ),
    why_selected=[
        "他是 Milvus 官方 CDC（变更数据捕获）项目的核心创始人和主要维护者，"
        "该项目是 Milvus 目前唯一官方支持的跨集群实时同步工具，直接支撑双活/容灾场景。",
        "近年来他持续活跃在 Milvus 开源社区，主导了 Milvus 2.4/2.5 中"
        "WAL 流式架构的核心设计，对 Milvus 在高可用场景下的源码与底层机制有最深入的理解。",
        "他在 Zilliz 内部和社区中积累了大量真实的生产级双活/容灾落地经验，"
        "能够结合 Milvus 最新官方文档和 GitHub 代码给出精准、可操作的方案。",
    ],
)

# xiaofan-luan — broader Milvus core maintainer (proxy, index, compaction)
XIAOFAN_LUAN = Expert(
    id="xiaofan_luan",
    name="Xiaofan Luan",
    github="xiaofan-luan",
    affiliation="Zilliz",
    domains=[
        "Milvus 核心架构",
        "向量索引（HNSW、IVF、DiskANN）",
        "存储引擎",
        "集群管理",
    ],
    keywords=[
        "index", "索引", "hnsw", "ivf", "diskann",
        "segment", "compaction", "压缩", "存储",
        "query", "search", "检索性能",
    ],
    specialty="Milvus 向量索引与存储引擎核心架构",
    bio=(
        "Xiaofan Luan 是 Zilliz 的 Staff Engineer，Milvus 项目 PMC 成员之一，"
        "深度参与了 Milvus 从 1.x 到 2.x 的架构演进。他主要负责向量索引、"
        "Segment 生命周期管理和 Compaction 流程，在 Milvus 主仓库拥有大量核心提交。"
    ),
    why_selected=[
        "作为 Milvus PMC 成员，他参与了 Milvus 2.x 整体架构从零到一的设计决策。",
        "他在向量索引构建、Segment 压缩和存储层有最深入的源码理解。",
        "他在近年来的 Milvus 社区中持续贡献，是回答索引与性能问题的最佳人选。",
    ],
)

# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

EXPERTS: List[Expert] = [SIMFG, XIAOFAN_LUAN]


def find_expert_by_keywords(query: str) -> Expert:
    """
    Return the most appropriate expert based on keyword matching.

    Matching is case-insensitive; the expert whose keywords have the most
    hits in the query wins.  Falls back to SIMFG (Milvus HA/DR specialist)
    when no keywords are found, which is the primary use-case for this agent.
    """
    query_lower = query.lower()
    scores: dict[str, int] = {}
    for expert in EXPERTS:
        score = sum(1 for kw in expert.keywords if kw in query_lower)
        scores[expert.id] = score

    best_id = max(scores, key=lambda k: scores[k])
    # If no expert scored any points default to the first expert (Milvus HA/DR)
    if scores[best_id] == 0:
        return EXPERTS[0]

    return next(e for e in EXPERTS if e.id == best_id)
