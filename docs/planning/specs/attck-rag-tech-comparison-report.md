# ATT&CK RAG 技术选型对比报告

> 生成日期：2026-07-08
> 调研范围：7 个主题，覆盖 Python/sqlite-vec、Java/Spring AI/pgvector、Python+Skill 三种方案

---

## 一、调研摘要

### 1.1 Spring AI 1.x RAG 能力成熟度

**来源**：
- Spring AI 1.0.0 GA（2025-05-20）官方发布公告
- Tanzu 生产级评估报告
- BestHub 企业级 RAG 案例（2026-03）

**关键发现**：
- Spring AI 1.0 GA 标志着 API 稳定，1.1.8 已进入成熟期
- 核心 RAG 抽象：VectorStore、DocumentReader、DocumentWriter、SearchRequest
- 支持 pgvector、Pinecone、Weaviate、Qdrant、Chroma、Milvus、Redis、Oracle 等 10+ 向量存储
- 通过 spring-ai-starter-vector-store-pgvector 一行依赖引入 pgvector
- 通过 spring-ai-starter-model-ollama 支持 Ollama 本地模型
- OpenAI-compatible client 协议可对接任何兼容 API（含 Ollama）

**对本案例的启示**：
- Spring AI 1.1.8 的 RAG 基础设施成熟，但缺少混合检索（Hybrid Search）的内置抽象
- 项目现有 VectorRetrievalService 已正确实现向量 + FTS5 双路召回 + RRF 融合
- 渐进披露和质量度量是业务层逻辑，框架不提供

### 1.2 sqlite-vec 2024-2025 发展状态

**来源**：
- GitHub: asg017/sqlite-vec（7828 stars）
- Mozilla Builders 赞助项目
- v0.1.10-alpha.4（2026-05-18）

**关键发现**：
- 纯 C 实现，零外部依赖，单文件部署
- 支持 float32、int8、binary 三种向量精度
- 当前使用 brute-force 扫描（无 ANN 索引），查询时间 O(N)
- 性能：SIFT1M（100 万 128 维向量）k=20 约 17ms
- 编译到 WASM，可在浏览器和 Cloudflare Workers 运行
- 二进制量化在 384 维数据集上 p99 仅 4ms
- 适合 <50 万向量的单用户/本地场景

**对本案例的启示**：
- attck_vec.db 现有 1060 chunks，远低于 sqlite-vec 的瓶颈线（50 万）
- 单用户本地场景是 sqlite-vec 的完美匹配
- 无需 ANN 索引，brute-force 已足够快
- 与 FTS5 同在一个 SQLite 文件，无需额外基础设施

### 1.3 LlamaIndex vs LangChain vs Spring AI RAG 抽象对比

**来源**：Respan 2026 对比文章 + 各框架官方文档

| 维度 | LlamaIndex | LangChain | Spring AI |
|------|-----------|-----------|-----------|
| 语言 | Python | Python/JS | Java |
| 混合检索 | 内置 HybridRetrievalPack | 需手动组合 | 需手动实现 |
| 查询路由 | QueryRouter 内置 | RunnableBranch | 需手动实现 |
| 渐进披露 | 无内置 | 无内置 | 无内置 |
| 质量度量 | 有（RAGAS 集成） | 有（LangSmith） | 无 |
| 企业级 | 弱 | 中 | 强（Spring 生态） |
| 学习曲线 | 中 | 中 | 低（对 Java 团队） |

**对本案例的启示**：
- 三个框架都不直接提供渐进披露和质量度量——这些是业务层逻辑
- LlamaIndex 的混合检索最开箱即用，但 Python 原型已移除（因过度抽象）
- Spring AI 的强项在 Java 生态集成，不是 RAG 抽象深度
- 对于 ATT&CK 这个特定领域，自定义实现比框架更灵活

### 1.4 MITRE ATT&CK RAG 公开实现

**来源**：secrag（GraphRAG over ATT&CK/NIST/CIS）

**关键发现**：
- secrag 使用 GraphRAG 方法，将 ATT&CK 技术映射为知识图谱节点
- 覆盖 ATT&CK + NIST 800-53 + CIS Controls 跨框架映射
- 使用 Neo4j 图数据库 + OpenAI embedding
- 复杂度高，适合企业级 GRC 场景

**对本案例的启示**：
- secrag 的 GraphRAG 方法对 ATT&CK 中文知识库过于重量级
- 本项目使用 mdBook 层级解析（TA→T→sub）已足够
- secrag 的跨框架映射思路值得参考，但非当前需求

### 1.5 OpenCode/Claude Code 生态 RAG as Skill 实践

**来源**：
- agent-god-mode（levalencia）：2300+ skill 的本地 RAG 检索系统
- opencode-memory（mathew-cf）：跨会话记忆 + 混合检索
- agent-knowledge（keshrath）：MCP 服务器 + 跨平台会话搜索
- doc-serve-skill（SpillwaveSolutions）：文档/代码 RAG Skill
- rlm-skill（lets7512）：MIT RLM 模式 + FTS5 知识库

**共同模式**：
1. Skill 作为入口：所有项目都提供 SKILL.md，Agent 通过 skill 工具加载
2. 本地优先：使用本地 embedding 模型，不依赖外部 API
3. 混合检索：关键词 + 语义双路召回是标配
4. SQLite 存储：FTS5 是本地知识库的事实标准
5. 插件增强：OpenCode 插件提供生命周期钩子

**对本案例的启示**：
- attck-rag 的 Skill 形态与这些项目完全一致
- 这是 OpenCode/Claude Code 生态中 RAG 的标准实践模式
- 可参考 opencode-memory 的插件钩子模式增强体验
- agent-knowledge 的 MCP 服务器模式适合多 Agent 共享知识库

### 1.6 生产级混合检索架构最佳实践

**来源**：
- AI Tech Connect 2026 生产 RAG 指南
- FRENXT Labs 生产 RAG 指南
- Prosigns 生产 RAG 参考架构
- DataStorage 2026 RAG 架构
- arXiv 2603.02153（RAG Fusion 生产评估）

**关键发现**：

混合检索是 2026 年生产基线：
- 纯向量检索 MRR 56.7%，混合检索 MRR 66.4%（+9 点提升）
- BM25 捕获精确关键词匹配，向量捕获语义相似度

RRF 是融合标准：
- k=60 是广泛接受的默认值
- arXiv 2603.02153 指出：RRF 提升 recall，但经 reranker 截断后收益可能被中和

条件式 Reranking：
- 仅在融合结果不确定时触发 reranker
- 节省计算成本，不影响质量

Chunking 是最被低估的杠杆：
- 256-512 tokens 是常见起点
- 沿文档自然边界（标题、列表项）分割
- Parent-child chunking：小块检索 + 父块生成

评估指标：
- Context Precision / Context Recall / Faithfulness / Answer Correctness

常见陷阱：
- 回答错误时先检查检索（retrieval-not-generation bug）
- 忠实度 < 0.9 时，先修检索再修生成

**对本案例的启示**：
- 项目已实现混合检索 + RRF + 渐进披露，符合 2026 生产标准
- 可增加条件式 reranking（当前未实现）
- 质量度量（TID 命中率、幻觉检测）已实现，与 RAGAS 的 faithfulness 理念一致
- 1060 chunks 的规模远不需要 ANN 索引

### 1.7 pgvector vs sqlite-vec 对比

**来源**：LLBBL Blog、Grokipedia、AI/TLDR、Ninad Pathak WASM 基准测试

| 维度 | sqlite-vec | pgvector |
|------|-----------|---------|
| 部署形态 | 嵌入式（库） | 服务器（进程/容器） |
| 配置 | 零配置 | 高（需 PostgreSQL 实例） |
| 可移植性 | 单文件 | 数据库 dump/restore |
| 并发 | 单写者 | 多用户 |
| 索引 | brute-force（无 ANN） | HNSW / IVFFlat |
| 适合规模 | <50 万向量 | <1000 万向量 |
| 内存占用 | 低（45MB/10万向量） | 高（180MB/10万向量） |
| 生态 | 专注向量 | 完整关系 SQL |
| WASM | 支持 | 支持（PGlite） |
| 召回率 | 100%（exact） | 近似（HNSW 可调） |

**选型建议**：
- <1 万向量：NumPy / 内存
- 1-50 万向量：sqlite-vec
- 50-1000 万向量：pgvector
- >1000 万向量：专用向量数据库（Qdrant/Pinecone）

**对本案例的启示**：
- 1060 chunks 远低于 sqlite-vec 瓶颈线
- sqlite-vec 的零配置、单文件部署完全匹配本地 RAG 场景
- pgvector 的 PostgreSQL 依赖对本地场景是过度工程
- 项目 Python 版选 sqlite-vec、Java 版选 pgvector 是合理的

---

## 二、评分合理性分析

### 2.1 Python 4/10 评分分析

**评分偏低的可能原因**：

| 维度 | 扣分项 | 合理性 |
|------|--------|--------|
| 可维护性 | 无类型注解（Python 动态类型） | 部分合理，可用 mypy 弥补 |
| 可扩展性 | 单文件 query.py 521 行 | 合理，应拆分为模块 |
| 可测试性 | 无单元测试 | 合理，应补充 |
| 部署 | 依赖 sentence-transformers（~2GB） | 部分合理，但本地 RAG 不可避免 |
| 并发 | 单线程 | 合理，但本地场景不需要 |
| 企业集成 | 无 REST API | 合理，但 Skill 形态不需要 |

**不应扣分的维度**：
- 检索质量：混合检索 + RRF + 渐进披露 + 质量度量，与 Java 版完全一致
- 本地优先：sqlite-vec 零配置，比 pgvector 更适合本地场景
- Skill 生态：已有 45/45 评分的 SKILL.md，这是 Java 版没有的

**结论**：4/10 偏低。如果考虑 Skill 生态 + 本地部署优势，Python 版应在 5-6/10。

### 2.2 Spring 7.3/10 评分分析

**评分较高的原因**：

| 维度 | 加分项 | 合理性 |
|------|--------|--------|
| 架构 | Scorpius DDD 四层架构 | 合理 |
| 可测试性 | 接口分离（domain/infrastructure） | 合理 |
| 企业集成 | REST API + Spring Boot | 合理 |
| 类型安全 | Java 静态类型 | 合理 |
| 生态 | Spring AI + pgvector 成熟 | 合理 |
| 可扩展性 | 构造器注入 + @ConfigurationProperties | 合理 |

**不应加分的维度**：
- 检索质量：与 Python 版完全一致（RRF + 渐进披露）
- 部署复杂度：需要 PostgreSQL + pgvector，比 Python 版更重
- 缺少 Skill 封装：没有 SKILL.md，Agent 无法直接使用

**结论**：7.3/10 基本合理，但 Java 版缺少 Skill 封装是明显短板。

### 2.3 综合评分建议

| 方案 | 建议评分 | 说明 |
|------|---------|------|
| Python（独立） | 5.5/10 | 检索质量好，但缺少工程化（测试、模块化、类型） |
| Java/Spring AI | 7.0/10 | 架构好，但太重（PostgreSQL）且无 Skill |
| Python + Skill | 7.5/10 | 检索质量 + Skill 生态 + 本地部署，三者兼备 |

---

## 三、第三种方案：Python + Skill 形态评估

### 3.1 当前状态

项目已实现 Python + Skill 形态：
- python/query.py：混合检索 + 模型降级 + 渐进披露 + 质量度量
- skills/attck-rag/SKILL.md：45/45 评分的 Skill 定义
- skills/attck-rag/scripts/rag.py：CLI 入口（构建 + 查询 + JSON 输出）
- skills/attck-rag/scripts/run_tests.py：100 条回归测试
- skills/attck-rag/test-prompts.json：100 条测试用例

### 3.2 与生态对标

| 能力 | attck-rag Skill | agent-god-mode | opencode-memory | agent-knowledge |
|------|----------------|----------------|-----------------|-----------------|
| 混合检索 | sqlite-vec + FTS5 | xenova | ripgrep + rag-cli | TF-IDF + 语义 |
| 渐进披露 | 三级深度 | - | - | - |
| 质量度量 | TID 命中率 + 幻觉检测 | - | - | - |
| 模型降级 | 按查询类型路由 | - | - | - |
| 回归测试 | 100 条 | - | - | - |
| 插件钩子 | - | 有 | 有 | 有 |
| 跨会话 | - | - | 有 | 有 |
| 多 Agent | - | - | - | MCP |

### 3.3 增强建议

1. OpenCode 插件：参考 opencode-memory 添加生命周期钩子
2. MCP 服务器：参考 agent-knowledge 将 RAG 查询暴露为 MCP 工具
3. 跨会话缓存：缓存 embedding 模型加载结果
4. 增量索引：监听 attck-knowledge 仓库更新

### 3.4 结论

Python + Skill 形态不是被忽略的方案——它已经存在，且是当前最完整的实现。

| 方案 | 评分 | 最佳场景 |
|------|------|---------|
| Python（独立） | 5.5/10 | 快速原型、个人使用 |
| Java/Spring AI | 7.0/10 | 企业部署、需要 REST API |
| Python + Skill | 7.5/10 | Agent 集成、本地 RAG、书籍案例演示 |

Python 4/10 vs Spring 7.3/10 的评分差距被夸大——Python + Skill 形态才是本项目的主推方案，它在检索质量上与 Java 版持平，在 Skill 生态和本地部署上更优。

---

## 四、参考资料

| # | 主题 | 来源 |
|---|------|------|
| 1 | Spring AI 1.x | Spring AI 1.0.0 GA 公告、Tanzu 评估、BestHub 案例 |
| 2 | sqlite-vec | GitHub asg017/sqlite-vec、Mozilla Builders |
| 3 | 框架对比 | Respan 2026 对比文章 |
| 4 | ATT&CK RAG | secrag（GraphRAG） |
| 5 | RAG as Skill | agent-god-mode、opencode-memory、agent-knowledge、doc-serve-skill、rlm-skill |
| 6 | 生产 RAG 架构 | AI Tech Connect、FRENXT Labs、Prosigns、DataStorage、arXiv 2603.02153 |
| 7 | 向量数据库对比 | LLBBL Blog、Grokipedia、AI/TLDR、Ninad Pathak |
