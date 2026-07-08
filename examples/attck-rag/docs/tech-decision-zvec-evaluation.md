# ATT&CK RAG 向量数据库替换评估：sqlite-vec → Zvec 技术决策报告

> **版本**：v1.0 初稿
> **生成日期**：2026-07-08
> **评估范围**：`examples/attck-rag/` 的 Python + Skill 实现（Java 生产侧不动）
> **评估依据**：元宝（Tencent Yuanbao）4 轮分析 + 项目代码审计 + Zvec SDK 源码验证 + case study 文档
> **评估框架**：architecture-consultant Phase 1-4 + ADR（Architecture Decision Record）
> **关联文档**：`docs/planning/specs/attck-rag-tech-comparison-report.md`（广角技术对比，本报告为其深度补充）

---

## 一、需求分析

### 1.1 决策问题

**是否需要将 `examples/attck-rag/` Python + Skill 侧的 sqlite-vec + FTS5 + 手写 RRF 实现替换为阿里开源 Zvec 向量数据库？**

### 1.2 上下文约束

| 约束 | 来源 | 影响 |
|------|------|------|
| **只动 Python + Skill，不动 Java** | 用户在元宝第 3 轮明确锁定 | Java 侧 Spring AI + pgvector 生产实现不在评估范围 |
| **这是书籍项目不是软件项目** | 顶层 AGENTS.md | 代码是教学示例，不是生产系统，教育价值 > 工程优化 |
| **case study 已做生产决策** | case study 3.1 节决策矩阵 | Python 原型 5.0 分 / Spring 7.3 分 / 混合 4.8 分 — 生产已选 Spring，Python 的角色是"原型验证 + 教学示例" |
| **当前实现已验证可用** | supermemory + explore 审计 | 1060 chunks / 100 条测试全 PASS / Python 3.13 可运行 |

### 1.3 评估对象现状

```
examples/attck-rag/
├── python/          ← sqlite-vec + FTS5 + 手写 RRF（6 .py，1708 行）
│   ├── index_builder.py  (252行) — 双索引构建（vec0 虚拟表 + FTS5 虚拟表）
│   ├── query.py          (521行) — 混合检索 + RRF + 渐进披露 + 模型降级
│   └── ...
├── skills/attck-rag/ ← 单一 Skill（非 case study 描述的两个），424 行 rag.py
│   └── scripts/rag.py    — python/ 的独立精简版，60% 代码重复
└── java/            ← 不动（Spring Boot 3.5 + Spring AI 1.1 + pgvector）
```

---

## 二、候选方案架构分析

### 2.1 方案 A：保持现状（sqlite-vec + FTS5 + 手写 RRF）

**架构**：

```
SQLite (attck_vec.db)
├── attck_chunks 表（metadata + content）
├── vec0 虚拟表（sqlite-vec 向量索引，L2 距离）
└── attck_chunks_fts 虚拟表（FTS5 全文索引）

query.py:
├── hybrid_search() → 向量召回 + FTS5 召回 → 手写 RRF sum(1/(60+rank)) → 融合
├── direct_tid_lookup() → exact 查询短路（绕过 RRF）
├── classify_query() → 三层分类（exact/factual/analysis）
├── disclosure_filter() → 渐进披露 depth=1/2/3
└── quality_report() → TID_HitRate + hallucination_count
```

**优势**：
- ✅ 已验证可用（1060 chunks / 100 测试 PASS / Python 3.13）
- ✅ 教育价值高（RRF 5 行代码透明展示融合逻辑，读者能看懂原理）
- ✅ SQLite 成熟度 20 年，WAL/崩溃恢复/事务完备
- ✅ sqlite-vec 是 SQLite 扩展，部署零依赖（一个 .db 文件）
- ✅ 与 case study 文档完全匹配（文档描述的就是这套架构）

**劣势**：
- ❌ 两套索引（vec0 + FTS5）需手动同步
- ❌ 手写 RRF 虽只有 5 行但需自行维护
- ❌ 无 SIMD 量化（bge-small-zh 384 维 L2 距离，3K chunks 够用但无优化）
- ❌ 实现存在 6 处偏差（见审计报告，主要是置信度阈值/Level_Match 未实现）

### 2.2 方案 B：替换为 Zvec

**架构**（基于 v0.5.1 实际 API 验证）：

```
Zvec (attck_vec.db)
└── 单一 Collection
    ├── embedding 字段（VectorSchema, FP32, 384维, HNSW 索引）
    ├── content 字段（FieldSchema, STRING, FtsIndexParam, standard tokenizer, filters=[]）
    └── metadata 字段（level/ta_id/t_id/sub_id/ta_name 等）

rag.py:
├── collection.query(
│     topk=10,
│     queries=[Query(embedding, vec), Query(content, Fts(match_string))],
│     reranker=RrfReRanker(topn=5, rank_constant=60))  ← 替代手写 RRF
├── filter="level='technique' AND tactic_id='TA0002'"  ← 替代 SQL WHERE
└── ...
```

**迁移触点**（grep 确认仅 5 个 API 触点，影响 3 文件）：

| sqlite-vec API | Zvec API | 影响文件 |
|----------------|----------|----------|
| `sqlite_vec.load(conn)` | `zvec.create_and_open(path, schema)` | index_builder.py, rag.py |
| `sqlite_vec.serialize_float32()` | VectorSchema 自动序列化 | index_builder.py |
| `vec_distance_L2(embedding, ?)` | `Query(field_name='embedding', vector=?)` | query.py, rag.py |
| FTS5 虚拟表 `attck_chunks_fts` | `FtsIndexParam` 在 FieldSchema 中定义 | index_builder.py |
| 手写 RRF `sum(1/(60+rank))` | `RrfReRanker(rank_constant=60)` | query.py, rag.py |

**优势**：
- ✅ 单库单 schema（删 vec0 + FTS5 两虚拟表 → 一个 Collection）
- ✅ 原生 MultiQuery + RrfReRanker（删 5 行手写 RRF）
- ✅ RaBitQ 1-bit 量化 + 12 种 SIMD（性能领先，但 3K chunks 量级用不到）
- ✅ 引擎层 RRF 融合（C++ 实现，比 Python 循环快）
- ✅ 标量过滤下推（`filter="level='technique'"` 比 SQL WHERE 更声明式）
- ✅ P0 风险已消除：FTS tokenizer 保留 `T1059` 完整 token（源码验证 `is_word_start_char` 接受 LU+ND 类别）

**劣势**：
- ❌ **v0.5.0 有 breaking change**（移除独立 VectorQuery，统一为 Query + RrfReRanker），v0.5.1 仅 2 周龄
- ❌ **PyPI 标记 `3 - Alpha`**，API 仍在演进
- ❌ **FTS + Vector 字段互斥**（同一字段不能同时建 FTS 索引和 Vector 索引，需拆成两个字段）
- ❌ **与 case study 文档不匹配**（case study 详述 sqlite-vec + FTS5 + 手写 RRF 架构，替换后文档-代码分歧）
- ❌ **教育价值降低**（RrfReRanker 是黑箱，读者看不到 RRF 怎么算的）
- ❌ **WAL/崩溃恢复不如 SQLite 20 年成熟**
- ❌ **默认 `filters=['lowercase']` 会将 T1059→t1059**（需显式 `filters=[]`，踩坑风险）
- ❌ **两个 attck_vec.db 需各自重建索引**（python/ 和 skill/ 各一份）

### 2.3 方案 C：重构复用（不换 DB，消除 python/skill 代码重复）

**架构**：保持 sqlite-vec，但将 `skills/attck-rag/scripts/rag.py` 改为 import `python/` 模块，消除 60% 重复代码。

**优势**：
- ✅ 零 DB 迁移风险
- ✅ 消除代码重复（424 行 rag.py → ~100 行薄封装）
- ✅ 反向移植 Skill 改进（direct_tid_lookup / _sanitize_fts5_query / 输入验证）到 python/
- ✅ 与 case study 文档保持一致

**劣势**：
- ❌ 不获得 Zvec 的技术优势
- ❌ 两套索引问题依旧

### 2.4 方案 D：Java Spring AI 统一（case study 已决策的生产路径）

已排除——用户锁定只动 Python + Skill。

---

## 三、技术选型评分矩阵

### 3.1 评分维度与权重

| 维度 | 权重 | 评分依据 |
|------|:---:|----------|
| 教育价值（书籍项目首要目标） | 25% | 代码是否透明可读、是否展示原理、读者能否复现 |
| 实现成熟度 | 20% | 依赖稳定性、API 变更风险、崩溃恢复能力 |
| 文档一致性 | 20% | 与 case study 描述的匹配度 |
| 迁移成本 | 15% | 改动文件数、重建索引、测试重验 |
| 性能增益 | 10% | 3K-5K chunks 量级下的实际收益 |
| 代码质量 | 10% | 代码行数、抽象层次、可维护性 |

### 3.2 评分结果

| 维度 | 权重 | 方案A 保持现状 | 方案B 替换Zvec | 方案C 重构复用 |
|------|:---:|:---:|:---:|:---:|
| 教育价值 | 25% | **9** | 5 | **9** |
| 实现成熟度 | 20% | **9** | 5 | **9** |
| 文档一致性 | 20% | **10** | 3 | **10** |
| 迁移成本 | 15% | **10** | 5 | 7 |
| 性能增益 | 10% | 6 | **8** | 6 |
| 代码质量 | 10% | 6 | 7 | **9** |
| **加权总分** | 100% | **8.45** | 5.15 | **8.60** |

### 3.3 评分解读

- **方案 A（保持现状）8.45 分** — 教育/成熟度/文档一致性全满分，性能和代码质量有改进空间
- **方案 B（替换 Zvec）5.15 分** — 性能增益最高但 Alpha 阶段 + 文档分歧 + 教育价值降低三重打击
- **方案 C（重构复用）8.60 分** — 在保持现状基础上消除代码重复，反向移植 Skill 改进，ROI 最高

---

## 四、ADR：架构决策记录

### ADR-2026-07-08: 不替换 sqlite-vec，采用方案 C 重构复用

#### 状态

**已决策** — 不替换为 Zvec，执行方案 C（保持 sqlite-vec + 消除 python/skill 代码重复 + 反向移植 Skill 改进）

#### 决策依据

**1. 这是书籍项目，不是生产系统**

顶层 AGENTS.md 明确"这是开源书籍项目不是软件项目"。`examples/attck-rag/` 的角色是 case study 的**可运行教学示例**，不是生产 RAG 系统。教学示例的首要目标是**透明可读**，而非工程优化。

sqlite-vec + FTS5 + 手写 RRF 的 5 行代码 `sum(1/(60+rank))` 让读者一眼看懂 RRF 融合原理。Zvec 的 `RrfReRanker(rank_constant=60)` 是黑箱调用，读者看不到内部逻辑。**对于教学示例，透明性 > 简洁性。**

**2. 当前实现已验证可用，无痛点驱动替换**

explore 审计确认 5 大设计点全部落地，100 条测试全 PASS，1060 chunks 已验证。当前实现的 6 处偏差（置信度阈值/Level_Match 未实现等）是**实现完成度问题**，不是**向量数据库选择问题**——换 Zvec 不能解决这些问题。

**3. Zvec 处于 Alpha 阶段，不适合写入书籍**

- v0.5.0 有 breaking change（VectorQuery 被移除）
- v0.5.1 发布于 2026-06-24，仅 2 周龄
- PyPI 标记 `3 - Alpha`
- 书籍出版后 API 可能再变，读者复现时会踩坑

**4. 替换会制造文档-代码分歧**

case study 第 2-3 章详述了 sqlite-vec + FTS5 + 手写 RRF 架构，包括：
- 双虚拟表设计（vec0 + FTS5）的教学意图
- 手写 RRF 的公式推导
- SQLite WAL 崩溃恢复的讨论

替换 Zvec 后这些章节全部需要重写，或留下"文档说 sqlite-vec，代码用 Zvec"的分歧。**对于书籍，文档-代码一致性是硬约束。**

**5. 元宝分析结论被误读为"应该换"**

元宝第 2 轮说"Python 侧换 Zvec ✅ ROI 正"——但这是在**假设 Python 侧是生产系统**的前提下。实际上 Python 侧是教学示例，ROI 计算的分子不是"性能提升"而是"教学价值提升"，分母是"文档分歧 + Alpha 风险 + 读者复现成本"。在这个 ROI 框架下，替换是负的。

**6. 方案 C 获得方案 B 的全部代码质量收益，零风险**

方案 C 通过消除 python/skill 60% 代码重复 + 反向移植 Skill 改进，获得代码质量提升（8.60 > 8.45），且不引入任何外部依赖风险。

#### 反向考虑（什么情况下应该重新评估）

| 触发条件 | 重新评估动作 |
|----------|-------------|
| Zvec 发布 v1.0 稳定版 + PyPI 移除 Alpha 标记 | 重新评估成熟度维度 |
| case study 重写为"生产演进"视角（不再以 sqlite-vec 教学为主） | 重新评估文档一致性维度 |
| sqlite-vec 项目停止维护 | 强制触发替换评估 |
| 数据量从 3K chunks 增长到 100K+（simd/量化成为刚需） | 重新评估性能维度 |

#### 建议的后续行动（方案 C 具体执行项）

**P0 — 消除文档-代码分歧**（书籍项目硬约束）：

1. **case study 2.2 节**：将"2 个 Skill（attck-index-builder + attck-rag-query）"改为"1 个 Skill（attck-rag）"，与实际结构对齐
2. **case study 提及 LlamaIndex 处**：更新为"原生 sqlite-vec"（代码已领先文档）
3. **case study 新增"生产演进路径"小节**：将 Zvec 作为生产演进选项介绍（RaBitQ 量化/MultiQuery/原生 FTS），标注"v0.5 Alpha，待稳定后评估"

**P1 — 反向移植 Skill 改进到 python/**：

4. `python/query.py` 增加 `direct_tid_lookup()`（精确元数据匹配，保证子技术 T1059.009 召回）
5. `python/query.py` 增加 `_sanitize_fts5_query()`（转义 `.` 和 `:` 防 FTS5 列引用解析错误）
6. `python/query.py` 增加输入验证层（空/纯空格/单字符/孤立 T/TA 前缀拒绝）

**P2 — 消除 python/skill 代码重复**：

7. `skills/attck-rag/scripts/rag.py` 改为 `from python import index_builder, query` 薄封装（424 行 → ~100 行）
8. 统一 attck_vec.db 路径（python/ 和 skill/ 共用一份索引）

**P3 — 补齐实现缺口**（case study 描述但未实现）：

9. `python/query.py` `classify_query()` 增加置信度阈值（分类错误安全网）
10. `python/query.py` `quality_report()` 增加 Level_Match / Technical_Fact 指标 + 阈值断言

---

## 五、明确回答

### 是否需要替换 sqlite-vec 为 Zvec？

**不需要。**

### 理由一句话

> 这是书籍教学示例不是生产系统，sqlite-vec + 手写 RRF 的透明性比 Zvec 黑箱封装更有教育价值；Zvec v0.5 Alpha 阶段的 API 不稳定性 + 替换导致的文档-代码分歧风险，远大于 3K chunks 量级下的边际性能收益。

### 推荐替代方案

**方案 C：保持 sqlite-vec，执行重构复用**——消除 python/skill 60% 代码重复，反向移植 Skill 的 3 项改进，补齐 case study 描述的 2 项实现缺口。ROI 最高，零外部依赖风险。

### 给元宝分析的反馈

元宝的"Python 侧换 Zvec ✅ ROI 正"结论在**生产系统前提**下成立，但本项目 Python 侧是**教学示例**，ROI 框架不同。元宝分析的技术事实（Zvec 特性/API/FTS tokenizer/横向对比）全部准确且有价值——这些应作为 case study "生产演进路径"小节的内容，而非驱动代码替换。

---

## 六、研究说明

### 信息来源

| 类型 | 来源 | 数量 |
|------|------|------|
| 互联网 ⓘ | 元宝 4 轮对话（webfetch） | 1 |
| 互联网 ⓘ | Zvec GitHub + PyPI + 源码（librarian） | 1 |
| 项目文件 📦 | case-local-rag-knowledge.md（510 行 Read） | 1 |
| 项目文件 📦 | attck-rag 项目结构（glob + Read） | 1 |
| 项目文件 📦 | Python 实现 7 文件（explore 审计） | 1 |
| 项目文件 📦 | Skill 实现 6 文件（explore 审计） | 1 |
| 项目文件 📦 | sqlite-vec API 触点（grep） | 1 |

### 可信度评估

**高** — 决策基于：
- 元宝 4 轮深度分析（技术事实经 librarian 源码验证，P0 FTS tokenizer 风险已消除）
- 项目代码完整审计（explore 7m32s Python + 5m44s Skill，5 大设计点逐条验证）
- case study 文档完整阅读（510 行，含决策矩阵 + 4 反模式 + 3 陷阱）
- Zvec SDK v0.5.1 实际 API 源码级验证（非文档级）

### 未完成项

- `bg_2e6cefd3`（Spring AI vs Python RAG 生产案例调研）超时失败——非关键路径，case study 已有详尽决策矩阵，不影响本结论
- 本报告为**评估报告**，未执行任何代码修改。如需执行方案 C 的 10 项行动，请明确指示。

---

## 附录：评估过程关键发现

### A.1 Python 实现审计摘要（explore 7m32s）

**5 大设计点落地矩阵**：

| 设计点 | 状态 | 证据 |
|---|:---:|---|
| mdBook 三级层级解析 | ✅ 完整 | `parse_mdbook()` 遍历 `{NN}-{Tactic}/README.md` + `T{NNNN}-{Name}.md` + `T{NNNN}/` 子目录 |
| 混合检索（向量+FTS5+RRF） | ✅ 完整 | `hybrid_search()` 双路召回 + `sum(1/(60+rank))` 5 行 RRF 融合 + over-retrieve 2x |
| QueryClassifier 三层分类 | ✅ 完整 | `classify_query()` 返回 (type, depth)，但无置信度阈值 |
| Model Cascade 模型降级 | ✅ 完整 | `model_map` 按 exact/factual/analysis 路由 3 个可配模型 |
| Progressive Disclosure | ✅ 完整 | `disclosure_filter()` depth=1/2/3 三级过滤 |
| 质量度量 | ⚠️ 基本 | `quality_report()` 报告 TID_HitRate + hallucination_count 但无阈值断言 |

### A.2 Skill 实现审计摘要（explore 5m44s）

- 目录结构：单一 `attck-rag` Skill（非 case study 描述的两个）
- 设计质量评分 38/50 (76%)
- `scripts/rag.py` 是 `python/` 的独立精简版，60% 代码重复
- Skill 版优于 python 版的 3 项改进（需反向移植）：`direct_tid_lookup` / `_sanitize_fts5_query` / 输入验证层

### A.3 Zvec SDK 验证摘要（librarian 5m0s）

- 项目：`alibaba/zvec`，14K+ stars，Apache-2.0，v0.5.1（2026-06-24）
- **P0 风险消除**：FTS tokenizer 源码验证 `T1059` 保留为完整 token（`is_word_start_char` 接受 LU+ND 类别）
- **API 适配**：v0.5.0 breaking change，移除独立 VectorQuery，统一为 `Query` + `RrfReRanker`
- **成熟度**：✅ READY for 3K-5K chunks，Windows 原生支持，Python 3.10-3.14
- **风险**：PyPI Alpha 标记，API 仍在演进，FTS+Vector 字段互斥

### A.4 sqlite-vec 迁移触点（grep 确认）

仅 5 个 API 触点，影响 3 文件：
1. `sqlite_vec.load(conn)` → Zvec `create_and_open(path, schema)`
2. `sqlite_vec.serialize_float32()` → Zvec VectorSchema 自动序列化
3. `vec_distance_L2(embedding, ?)` → Zvec `Query(field_name='embedding', vector=?)`
4. FTS5 虚拟表 → Zvec `FtsIndexParam` 在 FieldSchema 中定义
5. 手写 RRF `sum(1/(60+rank))` → Zvec `RrfReRanker(rank_constant=60)`

影响文件：`python/index_builder.py` / `python/query.py` / `skills/attck-rag/scripts/rag.py`

### A.5 与已有报告的关系

`docs/planning/specs/attck-rag-tech-comparison-report.md`（2026-07-08）是广角技术对比报告，覆盖 7 主题（Spring AI/sqlite-vec/LlamaIndex/ATT&CK RAG 公开实现/RAG as Skill 实践/生产混合检索/pgvector 对比），提出"Python + Skill 7.5/10 才是主推方案"的结论。

本报告为其**深度补充**——聚焦"Python + Skill 内部的向量数据库要不要从 sqlite-vec 换成 Zvec"这一具体决策，与广角报告不冲突、不重叠。
