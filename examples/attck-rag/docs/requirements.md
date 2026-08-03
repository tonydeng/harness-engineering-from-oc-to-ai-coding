# 需求规格文档：Java ATT&CK RAG

> 版本：v1.0 · 日期：2026-07-12
> 配套 ADR：[java-attck-rag-scorpius-reference-adr.md](../../../docs/planning/specs/java-attck-rag-scorpius-reference-adr.md)
> 配套案例：[case-local-rag-knowledge.md](../../../src/07-case-studies/case-local-rag-knowledge.md)

---

## 一、项目定位

本项目是书籍《驾驭工程：从 OpenCode 到 AI 编码智能体》第 7 章案例研究「本地 RAG 知识库」的配套教学示例，提供 Python 原型与 Java/Spring AI 工程实现两种形态。本文档仅针对 Java 侧（`examples/attck-rag/java/`）。

**关键定位**：

- **不是生产系统**，不追求极致吞吐量与多租户隔离
- **不是书籍正文**，不随 mdBook 发布，独立维护
- **教学价值优先**：透明性 > 工程优化，读者能看懂的实现 > 黑箱封装

读者对象：已读第 7 章案例、希望复现或迁移到企业场景的安全工程师与 Java 后端开发者。

**与书籍正文的关系**：第 7 章案例正文侧重需求分析与设计决策推演，本项目侧重可运行实现。读者读完案例后，可在本项目找到每一条设计决策对应的代码落点。本项目不重复案例正文的分析过程，仅提供工程实现与验证手段。

---

## 二、数据源特征

| 维度 | 说明 |
|------|------|
| 来源 | MITRE ATT&CK 中文知识库（attck-knowledge 仓库，mdBook 构建） |
| 规模 | 274 篇 Markdown 文件，约 3000-5000 chunks（按 `##` 小节切分） |
| ID 体系 | 三级：TA（Tactic，TA0001~TA0043）/ T（Technique，T1XXX）/ Sub-technique（T1XXX.NNN） |
| 目录结构 | `src/{NN}-{TacticName}/README.md` + `T{NNNN}-{Name}.md` + `T{NNNN}/` 子目录 |
| 典型查询模式 | 精确 TID 查询 / 战术聚合查询 / 语义模糊查询 / 跨技术交叉关联 |

**数据导入说明**：Python 侧 `index_builder.py` 输出 SQLite 格式向量库，Java 侧需独立的向量数据写入机制（数据迁移脚本待实现）。两侧共用同一份 ATT&CK 知识库源文件，但向量索引各自维护，不强制格式对齐。这一设计允许两侧独立验证各自的检索策略，便于教学对比。

---

## 三、硬件约束

| 资源 | 约束 | 设计影响 |
|------|------|----------|
| 内存 | 16GB RAM | LLM 与 embedding 模型必须常驻且不触发 swap |
| GPU | 无独显，纯 CPU 推理 | LLM 推理速度 8-12 tok/s；embedding 必须轻量 |
| 操作系统 | Windows 11 | PostgreSQL 与 pgvector 需原生支持 Windows |
| 存储 | SSD 充足 | 向量库与日志可本地化 |
| 网络 | 本地优先，可选远程 Ollama | 数据默认不出机 |

---

## 四、功能需求

### P0（核心必须）

| 编号 | 需求 | 验收标准 |
|------|------|----------|
| F-P0-1 | 本地运行，数据不出机 | 默认配置下所有数据流经 localhost，无任何外网调用 |
| F-P0-2 | 混合关键字检索（TID 精确 + 语义搜索双路） | 输入 `T1059` 走 FTS 精确命中；输入「脚本类攻击有哪些」走向量语义召回 |
| F-P0-3 | RRF 融合 | 向量与 FTS 结果按 `1/(60+rank)` 加权融合，消除单路漏召回 |
| F-P0-4 | 渐进披露 | 按 `QueryType.disclosureDepth` 过滤：depth 1 仅 tactic / 2 tactic+technique / 3 全部 |
| F-P0-5 | 查询分类 | `RuleQueryClassifier` 将输入分为 EXACT/FACTUAL/ANALYSIS 三类 |

### P1（重要应该）

| 编号 | 需求 | 验收标准 |
|------|------|----------|
| F-P1-1 | 团队可共享 | 同一 PostgreSQL 实例支持多客户端连接 |
| F-P1-2 | 支持数据更新 | `schema.sql` 含 `updated_at` 触发器，增量重建索引不阻塞查询 |
| F-P1-3 | 可扩展为 API | 提供 `POST /api/v1/attck/query` 与 `GET /api/v1/attck/health` |
| F-P1-4 | 模型降级链 | EXACT→3B / FACTUAL→3B / ANALYSIS→7B，环境变量可单独配置 |

### P2（可选可以）

| 编号 | 需求 | 验收标准 |
|------|------|----------|
| F-P2-1 | 质量度量 | 4 指标可观测：TID_HitRate ≥90% / Technical_Fact ≥95% / Citation_Gap ≤5% / Level_Match ≥85% |
| F-P2-2 | 安全控制 | API 请求限流与日志审计（演示级，非生产级） |

**优先级说明**：P0 是教学示例必须具备的核心能力，缺失则无法演示 RAG 完整流程；P1 是让示例具备团队复用价值的工程化能力；P2 是提升示例专业度的加分项，可后续迭代。读者复现时按 P0 → P1 → P2 顺序实现即可获得完整体验。

---

## 五、非功能需求

### 性能

| 指标 | 目标值 | 说明 |
|------|--------|------|
| LLM 推理速度 | 8-12 tok/s（CPU） | qwen2.5 3B/7B 量化模型 |
| Embedding 模型 | bge-small-zh-v1.5，约 2GB | 768 维，CPU 推理峰值可控 |
| 1K chunks 检索延迟 | <1s | 向量 + FTS 双路 + RRF 融合总耗时 |

### 可维护性

| 指标 | 要求 |
|------|------|
| 架构规范 | 遵循 Scorpius DDD 四层架构（api.rest / application / domain / infrastructure） |
| 框架稳定性 | Spring AI 1.1.8 GA，API 已发 Maven Central，不引入 milestone 仓库 |
| 代码透明 | 检索融合逻辑用应用层手写 RRF，不依赖框架黑箱 Advisor |

### 部署简单

| 指标 | 要求 |
|------|------|
| 数据库 | 单一 PostgreSQL 16+ 实例，启用 pgvector 扩展 |
| 启动步骤 | `createdb attck_rag` → 执行 `schema.sql` → `mvn spring-boot:run` |
| 外部依赖 | 仅 Ollama（可选远程），无需 Qdrant/Redis 等额外服务 |

**部署简单性原则**：教学示例的部署步骤数应控制在 5 步以内。当前流程为「安装 PostgreSQL → 启用 pgvector → 建库执行 schema.sql → 启动 Ollama 拉取模型 → mvn spring-boot:run」，每一步均可独立验证。引入 Qdrant 等额外服务会破坏这一原则，增加读者复现时的翻车点。

---

## 六、约束

### 技术约束（来自 ADR 决策）

1. **教学价值优先于生产优化**：透明性 > 简洁性，pgvector + 手写 RRF 让读者一眼看懂，不引入 `RetrievalAugmentationAdvisor` 黑箱
2. **保持 pgvector + Spring AI 1.1.8 技术栈**：不迁移到 Scorpius Qdrant + Spring AI 2.0（Spring AI 2.0 尚未 GA，书籍不应推荐未稳定版本）
3. **借鉴 Scorpius metadata 预过滤模式**：用 SQL `WHERE level <= ? AND ta_id = ?` 实现 Qdrant payload 过滤效果，而非照搬 Qdrant 实现
4. **Ollama 走 Spring AI OpenAI 客户端**：因 Ollama 兼容 `/v1/chat/completions` 与 `/v1/embeddings`，切换真实 OpenAI 仅需改 `base-url`

### 架构约束（来自 AGENTS.md）

| 层 | 规则 |
|----|------|
| domain | 纯 POJO + 接口 + 枚举；零框架注解（除 @Override），零基础设施依赖 |
| infrastructure | 实现 domain 接口；可依赖 Spring AI / JDBC / 框架注解 |
| application | DTO（不可含领域模型）+ AppService（编排用例，不含业务规则） |
| api.rest | 只放 `@RestController` + `ApiResponse`，不写业务逻辑 |
| 配置 | 禁止 `@Value`，全部 `@ConfigurationProperties`；禁止 `@PostConstruct` |

---

## 七、方案 C 借鉴路径引入的新需求

依据 ADR 推荐方案 C（选择性借鉴，综合评分 8.35），引入以下 4 个 Phase 的新需求：

### Phase 1：文档增补（1 周）

- **需求**：在第 7 章案例正文新增「生产演进路径」小节
- **内容**：介绍 Modular RAG 思想与 Qdrant payload 过滤模式
- **标注**：「Spring AI 2.0 GA 后评估迁移可行性」
- **验收**：读者读完能理解当前实现与生产方案的差异

### Phase 2：metadata 预过滤（1-2 周）

- **需求**：`VectorRetrievalService` 增加 metadata 预过滤能力
- **设计**：借鉴 Qdrant payload 过滤思想，用 SQL `WHERE level <= ? AND ta_id = ?` 实现向量级过滤
- **目的**：消除「先召回后丢弃」的浪费（当前实现先全量召回再用 `passesDisclosureGate` 过滤）
- **验收**：检索结果数量与 `disclosureDepth` 严格匹配，无浪费召回

### Phase 3：查询扩展示例（1 周）

- **需求**：`RuleQueryClassifier` 增加可选 TID 同义词扩展
- **示例**：`T1059` → `Command and Scripting Interpreter`
- **标注**：作为「高级模式」显式开关，主流程保持 RRF 透明
- **验收**：默认关闭，开启后查询扩展可见、可关闭、可审计

### Phase 4：持续监控（长期）

- **需求**：跟踪 Spring AI 2.0 GA 进度
- **触发重新评估的条件**：
  1. Spring AI 2.0 正式 GA 且 API 稳定 6 个月+
  2. 书籍定位调整为生产参考
  3. ATT&CK 规模增长到 100K+ chunks
  4. Scorpius 开源知识库模块
- **验收**：每季度更新一次评估记录

---

## 八、与 Python 侧的关系

Python 侧（`examples/attck-rag/python/`）使用 sqlite-vec + LlamaIndex 替代实现，独立遵循 [tech-decision-zvec-evaluation.md](tech-decision-zvec-evaluation.md) 决策。两侧共同确立「教学价值首要约束，生产演进文档化路径」原则，互不强制技术栈对齐。

---

## 参考资料

- [AGENTS.md](../AGENTS.md) — 项目约束与验证清单
- [README.md](../README.md) — 项目使用说明
- [java/README.md](../java/README.md) — Java 实现说明
- [ADR：方案 C 选择性借鉴决策](../../../docs/planning/specs/java-attck-rag-scorpius-reference-adr.md)
- [第 7 章案例：本地 RAG 知识库](../../../src/07-case-studies/case-local-rag-knowledge.md)
