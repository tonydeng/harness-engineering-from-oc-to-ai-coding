# Java ATT&CK RAG 是否参考 Scorpius 知识库技术选型 — 架构决策记录（ADR）

> **版本**：v1.0
> **生成日期**：2026-07-12
> **评估范围**：`examples/attck-rag/java/`（Spring Boot + Spring AI + pgvector 教学示例）
> **评估对象**：是否将技术栈向 `D:/workspace/gitee/Scorpius` 知识库方案迁移
> **评估框架**：architecture-consultant Phase 1-4 + ADR（Architecture Decision Record）
> **关联文档**：`examples/attck-rag/docs/tech-decision-zvec-evaluation.md`（Python 侧 Zvec 评估 ADR）
> **项目定位**：开源书籍教学示例，**不是生产系统**。教学价值权重高于生产优化。

---

## 1. 决策上下文

### 1.1 当前实现现状

`examples/attck-rag/java/` 是本书第 7 章案例研究的配套教学示例，定位为"可运行、可讲解、可复现"的 RAG 知识库演示。

**技术栈**：

| 组件 | 版本 | 角色 |
|------|------|------|
| Spring Boot | 3.5.15 | 基础框架 |
| Spring AI | 1.1.8（已 GA，Maven Central） | RAG 抽象层 |
| pgvector | 0.7.x | 向量存储（PostgreSQL 扩展） |
| PostgreSQL | 16+ | 关系数据 + FTS5 全文检索 |
| JDK | 17 | 运行时 |
| Ollama | nomic-embed-text + qwen2.5 | 本地 Embedding + LLM |

**架构**：Scorpius DDD 四层（`api/rest` → `application` → `domain` → `infrastructure`），领域层零框架注解。

**检索策略**：混合检索（pgvector 向量检索 + PostgreSQL FTS5 全文检索）→ RRF 融合（`1/(60+rank)`）→ 应用层 `passesDisclosureGate(doc, depth)` 按 level 渐进披露过滤。

**选 pgvector 的理由**：部署简单（PG 扩展，无需额外服务）、统一管理（业务数据 + 向量同库）、成熟稳定、FTS 集成。

### 1.2 Scorpius 实现现状

Scorpius 是安全运营筹划平台**生产系统**（路径 `D:/workspace/gitee/Scorpius`），其知识库模块采用更现代的技术栈。

**技术栈**：

| 组件 | 版本 | 角色 |
|------|------|------|
| Spring Boot | 4.1.0 | 基础框架 |
| Spring AI | 2.0.0（**计划升级**，尚未 GA） | Modular RAG 抽象 |
| Qdrant | 1.18+（Docker 容器化） | 独立向量数据库 |
| PostgreSQL | 17 | 业务数据 |
| JDK | 21 | 运行时 |

**检索策略**：Spring AI 2.0 Modular RAG 四阶段流水线：

```
Pre-Retrieval（查询改写/扩展）
  → Retrieval（Qdrant 向量检索）
  → Post-Retrieval（重排序/过滤）
  → Generation（上下文增强）
```

通过 `RetrievalAugmentationAdvisor.builder().queryTransformers().queryExpander().documentRetriever().documentJoiner().build()` 组装。

**数据隔离**：Qdrant payload `target_id` 过滤，**向量级隔离**：

```java
Filter.newBuilder()
    .addShould(isNull target_id)         // 全局知识
    .addShould(match currentTargetId)    // 当前目标专属
    .setMinimumShouldMatch(1)
```

**选 Qdrant 的理由**（Scorpius ADR 记录）：ACID 事务、并发安全、payload 权限过滤、纯 Java gRPC 客户端、Spring AI 一等公民支持、从 FAISS 文件索引迁移。

---

## 2. 决策问题

**是否应该将 `examples/attck-rag/java/` 的技术栈（pgvector + Spring AI 1.1.8 + 应用层过滤）向 Scorpius 方案（Qdrant + Spring AI 2.0 + Modular RAG + payload 过滤）迁移？**

此问题需拆解为 6 个子决策：

1. **核心决策**：保持现状 / 全面迁移 / 选择性借鉴 — 三选一
2. **向量数据库**：pgvector vs Qdrant（教学场景最优）
3. **Spring AI 版本**：是否升级到 2.0（注意尚未 GA 的风险）
4. **数据隔离**：应用层过滤 vs 向量级 payload 过滤
5. **检索策略**：RRF + 渐进披露 vs Modular RAG 查询改写
6. **教学价值 vs 生产就绪的权衡**：教学示例不是生产系统

---

## 3. 方案选项

### 3.1 方案 A：保持现状（pgvector + Spring AI 1.1.8）

**描述**：不做任何技术栈变更，继续使用当前已验证的实现。

**优势**：
- ✅ 已验证可用（与 Python 侧架构对齐，混合检索 + RRF + 渐进披露完整可运行）
- ✅ 部署简单（单一 PostgreSQL 实例，无额外服务）
- ✅ Spring AI 1.1.8 已 GA，API 稳定，Maven Central 可直接获取
- ✅ RRF `1/(60+rank)` 公式透明可讲解，读者一眼看懂融合原理
- ✅ 与 case study 文档完全匹配

**劣势**：
- ❌ 应用层 `passesDisclosureGate` 过滤在向量召回后才执行，存在"先召回后丢弃"的浪费
- ❌ 未使用 Spring AI 2.0 Modular RAG 抽象，无法演示查询改写/重排序模式
- ❌ JDK 17（Scorpius 已用 JDK 21）

### 3.2 方案 B：全面迁移 Scorpius（Qdrant + Spring AI 2.0）

**描述**：将 Java 侧技术栈完全对齐 Scorpius，包括 Qdrant 容器化、Spring AI 2.0 Modular RAG、payload 过滤。

**优势**：
- ✅ 向量级 payload 过滤，检索时即排除无权限文档，无"先召回后丢弃"
- ✅ Modular RAG 四阶段抽象更现代化，演示查询改写/扩展/重排序完整流水线
- ✅ Qdrant HNSW 索引 + gRPC 客户端性能更优
- ✅ 与 Scorpius 生产代码对齐，便于读者从教学示例过渡到生产实践

**劣势**：
- ❌ **Spring AI 2.0.0 尚在计划阶段**，API 可能变更，不适合写入书籍
- ❌ 部署复杂度倍增（PostgreSQL + Qdrant Docker 容器 + JDK 21）
- ❌ Modular RAG 是黑箱抽象，`RetrievalAugmentationAdvisor.builder()` 隐藏了 RRF 融合细节，教学价值降低
- ❌ 与 case study 文档全面分歧（文档描述 pgvector + RRF，代码用 Qdrant + Modular RAG）
- ❌ Qdrant payload 过滤语法对教学读者不友好，需额外学习 Qdrant 查询 DSL

### 3.3 方案 C：选择性借鉴（保持 pgvector + 借鉴 Scorpius 模式）

**描述**：保持 pgvector + Spring AI 1.1.8 技术栈不变，但在代码与文档中**借鉴** Scorpius 的设计模式：

1. **metadata filter 模式**：在 `VectorRetrievalService` 中增加类似 Qdrant payload 的元数据过滤，但用 PostgreSQL `WHERE` 实现（向量检索前预过滤 level/ta_id），消除"先召回后丢弃"
2. **Modular RAG 思想文档化**：在 case study 增加"生产演进路径"小节，介绍 Scorpius 的 Pre/Retrieval/Post/Generation 四阶段模式，标注"Spring AI 2.0 GA 后可评估"
3. **查询扩展演示**：在 `RuleQueryClassifier` 中增加可选的查询扩展逻辑（如 TID 同义词扩展），作为"高级模式"展示，但保持 RRF 主流程透明

**优势**：
- ✅ 部署复杂度不变（仍是单一 PostgreSQL）
- ✅ 教学价值保持（RRF 主流程透明，借鉴模式作为"进阶"展示）
- ✅ 与 case study 文档一致（主架构不变，新增内容标注为演进路径）
- ✅ 消除"先召回后丢弃"浪费（metadata 预过滤）
- ✅ 零 Spring AI 2.0 风险

**劣势**：
- ❌ 不获得 Qdrant 的 HNSW 性能优势（但 1K chunks 量级 pgvector IVFFlat 已够用）
- ❌ 不获得 Spring AI 2.0 Modular RAG 的开箱即用抽象
- ❌ 需要额外编写"演进路径"文档，工作量略增

---

## 4. 方案评估矩阵

### 4.1 评分维度与权重

| 维度 | 权重 | 评分依据 |
|------|:---:|----------|
| 部署复杂度 | 25% | 教学示例需简单，依赖越少越好 |
| 检索性能 | 15% | 1K chunks 量级需够用 |
| 数据隔离 | 15% | ATT&CK 数据多级（tactic/technique/sub） |
| 运维成本 | 15% | 教学示例需低运维 |
| 教学价值 | 20% | 代码透明、可读、可讲解 |
| 生产就绪度 | 10% | 可演示完整流程 |

### 4.2 评分结果（1-10 分）

| 维度 | 权重 | 方案 A 保持现状 | 方案 B 全面迁移 | 方案 C 选择性借鉴 |
|------|:---:|:---:|:---:|:---:|
| 部署复杂度 | 25% | **9** | 4 | **9** |
| 检索性能 | 15% | 7 | **9** | 7 |
| 数据隔离 | 15% | 7 | **9** | 8 |
| 运维成本 | 15% | **9** | 5 | **9** |
| 教学价值 | 20% | **9** | 5 | **9** |
| 生产就绪度 | 10% | 7 | 8 | 7 |
| **加权总分** | 100% | **8.20** | 6.25 | **8.35** |

### 4.3 评分解读

- **方案 A（保持现状）8.20 分** — 部署/运维/教学三满分，但数据隔离与生产就绪度有改进空间
- **方案 B（全面迁移）6.25 分** — 检索性能与数据隔离满分，但 Spring AI 2.0 未 GA + 部署复杂度 + 教学价值降低三重打击
- **方案 C（选择性借鉴）8.35 分** — 在 A 基础上通过 metadata 预过滤提升数据隔离维度（7→8），其余维度持平，ROI 最高

---

## 5. 推荐方案与理由

### 推荐：方案 C — 选择性借鉴

**核心理由**：

**1. 这是书籍教学示例，不是生产系统**

顶层 AGENTS.md 明确"这是开源书籍项目不是软件项目"。`examples/attck-rag/java/` 的角色是 case study 的**可运行教学示例**，首要目标是**透明可读**，而非工程优化。

pgvector + 手写 RRF 的 `1/(60+rank)` 让读者一眼看懂融合原理。Scorpius 的 `RetrievalAugmentationAdvisor.builder().queryTransformers().queryExpander().documentRetriever().documentJoiner().build()` 是黑箱链式调用，读者看不到 RRF 怎么算的。**对教学示例，透明性 > 简洁性。**

**2. Spring AI 2.0 尚在计划阶段，不适合写入书籍**

上下文明确 Scorpius 的 Spring AI 2.0.0 是"计划升级"。书籍出版后若 2.0 API 变更，读者复现时会踩坑。Spring AI 1.1.8 已 GA 且在 Maven Central，API 稳定。**书籍不应推荐使用尚未发布或 alpha 阶段的库版本。**

**3. Qdrant 容器化部署违背教学示例的"低门槛"原则**

当前实现仅需一个 PostgreSQL 实例（pgvector 作为扩展）。迁移 Qdrant 需引入 Docker 容器 + Qdrant 服务 + 双数据源同步，部署复杂度从 9 分降至 4 分。对教学读者（可能初次接触 RAG），多一个服务即多一个翻车点。

**4. 数据隔离可借鉴模式而非照搬实现**

Scorpius 的 Qdrant payload `target_id` 过滤思想（向量级隔离）值得借鉴，但教学示例可通过 PostgreSQL `WHERE level = ? AND ta_id = ?` 在向量检索前预过滤实现同等效果（pgvector 支持 metadata filter）。方案 C 在 `VectorRetrievalService` 增加预过滤逻辑，消除"先召回后丢弃"浪费，同时保持 SQL 透明。

**5. Modular RAG 思想可文档化，无需依赖 Spring AI 2.0 API**

Scorpius 的 Pre-Retrieval（查询改写）/ Post-Retrieval（重排序）思想可在 case study 文档中作为"生产演进路径"介绍，并在代码中以可选模式演示（如 `RuleQueryClassifier` 增加 TID 同义词扩展），无需绑定 Spring AI 2.0 的 `RetrievalAugmentationAdvisor` API。

### 子决策汇总

| 子决策 | 结论 | 理由 |
|--------|------|------|
| 向量数据库 | **pgvector** | 教学场景 1K chunks，pgvector IVFFlat 足够；部署简单 |
| Spring AI 版本 | **保持 1.1.8** | 2.0 尚未 GA，书籍不推荐未稳定版本 |
| 数据隔离 | **应用层预过滤（借鉴 payload 思想）** | 用 SQL WHERE 实现向量级过滤效果，保持透明 |
| 检索策略 | **RRF + 渐进披露（主）+ 查询扩展（可选演示）** | RRF 透明，查询扩展作为进阶模式 |
| 教学 vs 生产 | **教学优先** | 这是书籍示例，不是 Scorpius 生产系统 |

---

## 6. 迁移路径（借鉴路径时间线）

方案 C 不是"迁移"而是"借鉴增强"，分 4 阶段执行：

```mermaid
gantt
    title 方案 C 借鉴路径时间线
    dateFormat YYYY-MM-DD
    axisFormat %m-%d

    section Phase 1 文档增补
    case study 增加生产演进路径小节      :p1a, 2026-07-13, 3d
    介绍 Modular RAG 四阶段模式          :p1b, after p1a, 2d

    section Phase 2 模式借鉴
    VectorRetrievalService 增加 metadata 预过滤 :p2a, 2026-07-18, 4d
    消除先召回后丢弃浪费                  :p2b, after p2a, 2d

    section Phase 3 查询扩展演示
    RuleQueryClassifier 增加 TID 同义词扩展 :p3a, 2026-07-24, 3d
    标注为可选高级模式                    :p3b, after p3a, 2d

    section Phase 4 持续监控
    监控 Spring AI 2.0 GA 进度           :p4a, 2026-07-29, 7d
    待 GA 后重新评估全面迁移              :p4b, after p4a, 7d
```

**Phase 1（1 周）文档增补**：在 case study 新增"生产演进路径"小节，介绍 Scorpius Modular RAG + Qdrant payload 过滤模式，标注"Spring AI 2.0 GA 后评估"。

**Phase 2（1-2 周）模式借鉴**：在 `VectorRetrievalService` 增加 metadata 预过滤（`WHERE level <= ? AND ta_id = ?`），借鉴 Qdrant payload 思想但用 SQL 实现。

**Phase 3（1 周）查询扩展演示**：在 `RuleQueryClassifier` 增加可选 TID 同义词扩展（如 `T1059` → `Command and Scripting Interpreter`），作为"高级模式"展示，主流程保持 RRF 透明。

**Phase 4（持续）监控**：跟踪 Spring AI 2.0 GA 进度，待稳定后重新评估全面迁移可行性。

---

## 7. 架构对比图

```mermaid
flowchart TB
    subgraph Current["当前实现（方案 A/C）· 教学示例"]
        direction TB
        CA["QueryController<br/>POST /api/v1/attck/query"]:::agentNode
        CQ["RuleQueryClassifier<br/>EXACT/FACTUAL/ANALYSIS"]:::agentNode
        CV["VectorRetrievalService<br/>pgvector 向量 + FTS5 + RRF 融合"]:::agentNode
        CG["passesDisclosureGate<br/>应用层渐进披露过滤"]:::skillNode
        CPG[("PostgreSQL 16+<br/>pgvector + FTS5")]:::externalNode
        CO["Ollama<br/>nomic-embed-text + qwen2.5"]:::externalNode

        CA --> CQ --> CV --> CG --> CO
        CV --> CPG
    end

    subgraph Scorpius["Scorpius 实现（方案 B）· 生产系统"]
        direction TB
        SA["KnowledgeController"]:::agentNode
        SP["Pre-Retrieval<br/>查询改写 + 查询扩展"]:::workflowNode
        SR["Retrieval<br/>Qdrant 向量检索 + payload 过滤"]:::workflowNode
        SO["Post-Retrieval<br/>重排序 + 过滤"]:::workflowNode
        SG["Generation<br/>上下文增强"]:::workflowNode
        SQ[("Qdrant 1.18+<br/>HNSW + payload target_id")]:::externalNode
        SPG[("PostgreSQL 17<br/>业务数据")]:::externalNode
        SO2["Ollama / OpenCode<br/>Embedding + LLM"]:::externalNode

        SA --> SP --> SR --> SO --> SG --> SO2
        SR --> SQ
        SA --> SPG
    end

    classDef agentNode fill:#4A90D9,stroke:#333,color:#fff
    classDef skillNode fill:#50C878,stroke:#333,color:#fff
    classDef workflowNode fill:#FF9F43,stroke:#333,color:#fff
    classDef externalNode fill:#A66CFF,stroke:#333,color:#fff
```

**对比要点**：

| 维度 | 当前实现（A/C） | Scorpius（B） |
|------|----------------|---------------|
| 数据存储 | 单一 PostgreSQL（pgvector + FTS5 同库） | PostgreSQL + Qdrant 双存储 |
| 检索流水线 | 双路召回 + RRF（透明公式） | Modular RAG 四阶段（框架抽象） |
| 数据隔离 | 应用层 `passesDisclosureGate`（召回后过滤） | Qdrant payload（向量级召回前过滤） |
| 部署依赖 | 1 个服务（PostgreSQL） | 3 个服务（PostgreSQL + Qdrant + Docker） |
| 代码可读性 | RRF `1/(60+rank)` 5 行可见 | `RetrievalAugmentationAdvisor.builder()` 链式黑箱 |

---

## 8. 风险与缓解

| 风险 | 等级 | 缓解措施 |
|------|:---:|----------|
| Spring AI 2.0 GA 后 API 与文档描述不一致 | 中 | Phase 4 持续监控，待 GA 后重新评估；当前文档标注"2.0 计划阶段" |
| 读者期待生产级实现，认为教学示例"不够工程化" | 低 | case study 明确"教学示例"定位，并指向 Scorpius 作为生产参考 |
| pgvector 在 10K+ chunks 场景性能不足 | 低 | ATT&CK 知识库约 1K chunks，远低于 pgvector 瓶颈；文档标注"50 万向量以内适用" |
| metadata 预过滤与现有 `passesDisclosureGate` 逻辑冲突 | 中 | Phase 2 实施时保留 `passesDisclosureGate` 作为兜底，预过滤作为优化层 |
| 查询扩展演示引入复杂度，降低教学价值 | 中 | Phase 3 标注为"可选高级模式"，主流程保持 RRF 透明 |
| case study 文档与 Scorpius 实践脱节 | 低 | Phase 1 文档增补"生产演进路径"小节，建立教学→生产的桥梁 |

---

## 9. 决策结论

### 是否应该将 Java ATT&CK RAG 的技术栈向 Scorpius 方案迁移？

**不应该全面迁移。采用方案 C — 选择性借鉴。**

### 一句话理由

> 这是书籍教学示例不是生产系统，pgvector + 手写 RRF 的透明性比 Scorpius Modular RAG 黑箱抽象更有教育价值；Spring AI 2.0 尚未 GA + Qdrant 容器化部署复杂度倍增，远大于 1K chunks 量级下的边际性能收益；方案 C 通过借鉴 payload 预过滤思想 + 文档化 Modular RAG 演进路径，获得方案 B 的核心设计收益，零技术栈风险。

### 核心决策汇总

| 决策项 | 结论 |
|--------|------|
| 核心方案 | **方案 C 选择性借鉴**（加权评分 8.35，高于 A 的 8.20 和 B 的 6.25） |
| 向量数据库 | **pgvector**（教学场景最优，单一 PG 实例） |
| Spring AI 版本 | **保持 1.1.8**（2.0 未 GA，书籍不推荐未稳定版本） |
| 数据隔离 | **应用层预过滤（借鉴 payload 思想）**（SQL WHERE 实现向量级过滤效果） |
| 检索策略 | **RRF + 渐进披露为主 + 查询扩展可选演示**（主流程透明，进阶模式标注） |
| 教学价值 vs 生产就绪 | **教学优先**（这是书籍示例，Scorpius 是生产参考而非迁移目标） |

### 反向考虑（什么情况下应重新评估全面迁移）

| 触发条件 | 重新评估动作 |
|----------|-------------|
| Spring AI 2.0 正式 GA 且 API 稳定 6 个月以上 | 重新评估 Spring AI 版本维度 |
| 书籍定位从"教学示例"调整为"生产参考实现" | 重新评估教学价值权重 |
| ATT&CK 知识库规模增长到 100K+ chunks | 重新评估 Qdrant HNSW 性能优势 |
| Scorpius 开源其知识库模块代码 | 重新评估代码复用可能性 |

---

## 10. 参考资料

| # | 类型 | 来源 | 用途 |
|---|------|------|------|
| 1 | 项目文件 | `examples/attck-rag/java/pom.xml` | 确认 Spring Boot 3.5.15 + Spring AI 1.1.8 + pgvector 版本 |
| 2 | 项目文件 | `examples/attck-rag/AGENTS.md` | 确认 Scorpius DDD 四层架构约束与 Spring AI 1.1.x API 注意事项 |
| 3 | 项目文件 | `examples/attck-rag/docs/tech-decision-zvec-evaluation.md` | ADR 格式参考 + Python 侧 Zvec 评估结论（不替换） |
| 4 | 项目文件 | `docs/planning/specs/attck-rag-tech-comparison-report.md` | 广角技术对比报告，覆盖 7 主题包括 pgvector vs sqlite-vec |
| 5 | 外部参考 | `D:/workspace/gitee/Scorpius` 知识库模块 | Scorpius 生产实现技术栈（Spring AI 2.0 计划 + Qdrant + payload 过滤） |
| 6 | 外部参考 | Spring AI 1.0 GA 公告（2025-05-20）+ Maven Central | 确认 1.1.8 已 GA 且 API 稳定 |
| 7 | 评估框架 | architecture-consultant Phase 1-4 + ADR | 决策记录结构 |

### 与已有 ADR 的关系

- `tech-decision-zvec-evaluation.md`（2026-07-08）决策**Python 侧不替换 sqlite-vec 为 Zvec**，理由是"教学示例透明性 > 工程优化"
- 本 ADR 决策**Java 侧不迁移至 Scorpius 技术栈**，理由一致："教学示例透明性 > 生产优化"
- 两份 ADR 共同确立案例项目的核心原则：**教学价值是首要约束，生产演进作为文档化路径而非代码迁移目标**

---

**文档版本**：v1.0
**决策状态**：已决策 — 采用方案 C（选择性借鉴）
**下次评审触发**：Spring AI 2.0 正式 GA
