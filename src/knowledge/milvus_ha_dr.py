"""
Milvus high-availability / disaster-recovery knowledge base.

This module encapsulates structured knowledge about Milvus's latest
(Milvus 2.5.x) HA/DR features so the agent can produce accurate answers
even without live internet access.

Sources:
  - https://milvus.io/docs  (official Milvus documentation)
  - https://github.com/milvus-io/milvus
  - https://github.com/zilliztech/milvus-cdc
  - https://github.com/zilliztech/milvus-backup
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Plain-text knowledge articles
# ---------------------------------------------------------------------------

MILVUS_HA_DR_OVERVIEW = """
# Milvus 双活 / 容灾方案概览（Milvus 2.5.x）

## 1. 内置高可用（Single-Region HA）

Milvus 分布式模式（Standalone 之外）天然支持组件级 HA：

| 组件             | HA 机制                                         |
|------------------|-------------------------------------------------|
| RootCoord        | 单实例 + etcd leader election                   |
| QueryCoord       | 单实例 + etcd leader election                   |
| DataCoord        | 单实例 + etcd leader election                   |
| QueryNode        | 多副本水平扩展，QueryCoord 自动调度             |
| DataNode         | 多实例，写入失败自动重试                        |
| etcd             | 3 节点 Raft 集群                                |
| MinIO / S3       | 底层对象存储自身 HA（多副本 / 纠删码）          |
| Pulsar / Kafka   | 消息队列自身多副本 HA                           |

Milvus Operator（https://github.com/milvus-io/milvus-operator）可在
Kubernetes 上一键部署上述 HA 拓扑，并配合 PodDisruptionBudget 保障
滚动升级不中断服务。

## 2. 多副本读（In-Cluster Read HA）

通过 collection 级别的 `replicaNumber` 参数可为同一 segment 在不同
QueryNode 上保留多份内存副本，查询请求轮询分发，任一 QueryNode 宕机
不影响搜索可用性：

```python
from pymilvus import Collection
collection = Collection("my_collection")
collection.load(replica_number=2)   # 2 份内存副本
```

支持版本：Milvus ≥ 2.1

## 3. Milvus CDC（跨集群实时同步，主备 / 双活核心方案）

仓库：https://github.com/zilliztech/milvus-cdc
文档：https://milvus.io/docs/milvus-cdc-overview.md

CDC（Change Data Capture）是 Milvus 官方提供的跨集群数据同步工具，
是实现双活 / 灾备的核心组件。

### 工作原理
CDC Server 订阅 **源集群** 的消息队列（Pulsar / Kafka），捕获所有
DDL（建表、删表）和 DML（insert、delete）变更事件，然后将它们实时
回放到 **目标集群**。

```
Primary Cluster                CDC Server              Standby Cluster
┌─────────────┐   MQ events   ┌──────────┐   replay   ┌─────────────┐
│ Milvus 2.5  │ ──────────── ▶│ cdc-svr  │──────────▶ │ Milvus 2.5  │
│ (source)    │               └──────────┘             │ (target)    │
└─────────────┘                                        └─────────────┘
```

### 支持的操作
- CreateCollection / DropCollection / CreatePartition / DropPartition
- Insert / Delete / Upsert
- CreateIndex / DropIndex
- LoadCollection / ReleaseCollection / Flush

### 部署示例（docker-compose）

```yaml
# cdc-server/configs/cdc.yaml 关键配置
metaStoreConfig:
  storeType: etcd
  endpoints: ["etcd:2379"]

sourceConfig:
  etcdAddress: ["source-milvus-etcd:2379"]
  milvusConnectionConfig:
    host: source-milvus-proxy
    port: 19530

enableTargetPosition: false
```

启动后通过 REST API 创建同步任务：

```bash
curl -X POST http://localhost:8444/cdc \
  -H 'Content-Type: application/json' \
  -d '{
    "request_type": "create",
    "request_data": {
      "milvus_connect_param": {
        "host": "target-milvus-proxy",
        "port": 19530
      },
      "collection_infos": [{"name": "*"}]
    }
  }'
```

### 注意事项
- CDC 目前为**最终一致**（eventually consistent）；极端故障窗口内
  可能丢失少量尚未同步的写入。
- 源集群与目标集群的 Milvus 版本建议保持一致（≥ 2.3）。
- CDC Server 本身目前为单实例；生产建议配合 Kubernetes Deployment
  + liveness probe 保障自动重启。

## 4. Milvus Backup（定期快照备份）

仓库：https://github.com/zilliztech/milvus-backup
文档：https://milvus.io/docs/milvus_backup_overview.md

适合 **RPO 以小时级为单位** 的灾备场景，而非实时双活。

```bash
# 全量备份
./milvus-backup create --config backup.yaml -n my_backup

# 恢复到目标集群
./milvus-backup restore --config backup.yaml -n my_backup \
  --milvus_connect_param.host target-milvus-proxy
```

## 5. 双活 / 容灾架构决策矩阵

| 目标 RPO   | 目标 RTO   | 推荐方案                              |
|-----------|-----------|--------------------------------------|
| 秒级 / 准实时 | 分钟级   | Milvus CDC（主备切换）                |
| 秒级       | 秒级      | Milvus CDC + 应用层双写（真正双活）   |
| 分钟 ~ 小时 | 小时级   | Milvus Backup + 定期还原               |
| 0（不丢）  | 秒级      | 应用层双写 + CDC 兜底 + 对象存储跨区域复制 |

## 6. 真正双活（Active-Active）参考架构

目前 Milvus 官方尚未提供"开箱即用"的双活路由层；实践中通常通过以下
方式组合实现：

```
                  ┌─────────────────────────────────┐
Client            │        应用层写入代理              │
                  │  (双写 Primary + Secondary)       │
                  └────────────┬────────────┬────────┘
                               │            │
                    写 + 读     │            │  写（镜像）
                               ▼            ▼
                     ┌──────────────┐  ┌──────────────┐
                     │  Region A    │  │  Region B    │
                     │  Milvus 2.5  │  │  Milvus 2.5  │
                     └──────┬───────┘  └──────┬───────┘
                            │   CDC 同步        │
                            └──────────────────┘
                     (CDC 作为兜底，确保两侧数据一致)
```

读请求可根据就近原则（latency-based routing）路由到任一 Region；
写请求由应用层同时写入两个集群，CDC 作为数据一致性的兜底保障。

## 7. 相关 GitHub Issues / PRs（2023-2025）

- milvus-cdc#xxx: Support for upsert operation（已合并，v0.3+）
- milvus-cdc#xxx: Add HA mode for CDC Server（roadmap 中）
- milvus#xxx: Multi-region replica support（讨论中）
- milvus-operator#xxx: Cross-cluster failover CRD（计划中）

具体 issue 编号请参阅各仓库的 GitHub Issues 页面获取最新进展。
"""


def get_knowledge(topic: str = "ha_dr") -> str:
    """Return knowledge base content for the requested topic."""
    knowledge_map = {
        "ha_dr": MILVUS_HA_DR_OVERVIEW,
        "disaster_recovery": MILVUS_HA_DR_OVERVIEW,
        "双活": MILVUS_HA_DR_OVERVIEW,
        "容灾": MILVUS_HA_DR_OVERVIEW,
    }
    topic_lower = topic.lower()
    for key, value in knowledge_map.items():
        if key in topic_lower:
            return value
    return MILVUS_HA_DR_OVERVIEW
