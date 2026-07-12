# Handoff 机制与记忆系统 — 书籍覆盖 Gap 分析记录

> **生成日期**：2026-07-12
> **分析对象**：`docs/planning/specs/agent-handoff-memory-spec.md`（Handoff + 记忆系统设计规格）
> **评估目标**：书籍现有内容是否覆盖规格文档提出的概念，识别 gap，决定是否新写文章和代码
> **评估方法**：2 个 explore agent 并行调研 + 5 个关键文件直读交叉验证

---

## 1. 现有覆盖深度评级

| 概念 | 覆盖 | 深度 | 位置 | Gap |
|------|------|------|------|-----|
| **记忆系统（插件层）** | 部分 | 中 | `src/06-advanced/memory-system.md` | ❌ 未提及 Mem0 或 Cognee（元宝推荐的双 MCP 方案核心） |
| **上下文压缩** | 完整 | 高 | `src/06-advanced/context-compression.md` | ❌ 未出现 "context epoch" 术语 |
| **Agent 间文件交接** | 完整 | 高 | `src/04-workflows/multi-agent-collab.md` | 无 gap（WORKFLOW_STATE.md 模式已覆盖） |
| **Teams 消息传递协作** | 完整 | 高 | `src/04-workflows/teams-collaboration.md` | 无 gap |
| **会话级 Handoff（命令）** | 部分 | 低 | `src/appendix-b/opencode/commands.md` | ❌ 只有 `/handoff` 命令用法，无概念性文章 |
| **DCP（Dynamic Context Pruning）** | 完整 | 高 | `src/06-advanced/context/dcp-advanced-plugins.md` | 无 gap |
| **上下文注入模式** | 完整 | 高 | `src/06-advanced/context/context-injection-patterns.md` | 无 gap |
| **上下文工程核心** | 完整 | 高 | `src/02-core-concepts/context-engineering-core.md` | 无 gap |

### 现有 memory-system.md 覆盖范围（已覆盖项）

- 5 个记忆插件：opencode-mem / opencode-supermemory / opencode-claude-memory / @loreai/opencode / true-mem
- 3 个 MCP 服务器：@modelcontextprotocol/server-memory / Kronvex / Memstate
- 记忆 vs 缓存的本质差异
- Auto-Dream 机制
- Compaction 与记忆的配合

### 现有 multi-agent-collab.md 覆盖范围（已覆盖项）

- WORKFLOW_STATE.md 文件交接模式（Agent 间状态传递）
- 7-Agent Pipeline 串行协作
- 文件式交接的 5 字段结构

---

## 2. 关键 Gap 清单

### Gap 1：无专门的 Handoff 架构文章 🔴

**现状**：规格文档提出"混合式四层 Handoff 架构"（L1 文件式 / L2 选择性阅读 / L3 Schema 验证 / L4 Hook 被动加载），但书中无对应概念性文章。

- `src/appendix-b/opencode/commands.md` 只有 `/handoff` 命令用法
- `src/04-workflows/multi-agent-collab.md` 覆盖 Agent 间文件交接，不覆盖会话级 Handoff
- 四层架构、MANIFEST.json、JSON schema 验证、Hook 被动加载 — 全部为零覆盖

### Gap 2：Mem0 + Cognee 双 MCP 方案未覆盖 🔴

**现状**：元宝横评推荐的最优方案（Mem0 管 Episodic + Cognee 管 Semantic）在书中零覆盖。

- `src/06-advanced/memory-system.md` 覆盖 5 插件 + 3 MCP 服务器，但**未提及 Mem0 或 Cognee**
- Mem0（Apache-2.0，LongMemEval 94.8%，token 省 90%）和 Cognee（Apache-2.0，codebase-aware，吃 38+ 种源码文件）是 2026 年记忆系统生态的核心选择
- 三层记忆架构（Episodic/Semantic/Procedural）+ 异步抽取管线 + 多因子加权检索 — 全部为零覆盖

### Gap 3："Context Epoch" 术语全书未出现 🟡

**现状**：规格文档的核心概念 "Context Epoch（上下文纪元）" — 不可变基线 + 安全转换边界 + 显式状态替换 — 在书中不存在。

- `src/06-advanced/context-compression.md` 覆盖 DCP compress 工具，但未引入 epoch 概念
- 生产调研揭示的 "context epochs" 模式（不可变基线 + 安全转换边界）在书中零覆盖

### Gap 4：会话级 Handoff 概念性文章缺失 🟡

**现状**：读者知道有 `/handoff` 命令，但不理解其在工作流中的定位、何时使用、与文件交接的区别。

- `src/appendix-b/opencode/commands.md` 是命令参考，非概念文章
- 无文章解释"会话级 Handoff vs Agent 间文件交接 vs Teams 消息传递"三种机制的适用场景

---

## 3. 决策：采用方案 B — 新写专门文章

### 决策理由

1. **Gap 1+2 是实质性缺失**：Mem0/Cognee 是 2026 年记忆系统生态的核心选择，书中不覆盖会过时；混合四层 Handoff 架构是规格文档的核心产出，书中无对应内容
2. **Gap 3+4 是概念性缺失**：context epoch 和会话级 handoff 是规格文档的核心概念，现有文章无法通过局部增强覆盖
3. **现有文章无法承载**：memory-system.md 已有 5 插件对比，硬塞 Mem0/Cognee 会破坏结构；multi-agent-collab.md 聚焦 Agent 间协作，硬塞会话级 Handoff 会跑题

### 方案对比

| 方案 | 动作 | 工作量 | 风险 | 决策 |
|------|------|--------|------|------|
| A. 增强现有文章 | 更新 3 个现有文件 | 中 | 低 — 保持结构 | ❌ 未选 |
| **B. 新写专门文章** | 新建 2 篇文章 + 更新 SUMMARY.md | 高 | 中 — 需避免重复 | ✅ **选定** |
| C. 暂不写 | 规格文档存档，等实施后再决定 | 0 | 低 — 但内容脱节 | ❌ 未选 |

### 新建文件清单

| 文件 | 章节 | 主题 | 字数目标 |
|------|------|------|---------|
| `src/04-workflows/handoff-architecture.md` | 第 4 章工作流 | 会话级 Handoff 架构（四层混合式 + MANIFEST.json + Hook 被动加载 + Context Epoch） | 2500-4000 字 |
| `src/06-advanced/memory-mcp-pattern.md` | 第 6 章高级话题 | 记忆系统 MCP 模式（Mem0 + Cognee 双 MCP + 三层架构 + 异步抽取 + 多因子检索） | 2500-4000 字 |

### 配套代码决策

**暂不写配套代码**。理由：

1. 规格文档的 Phase 1-3 尚未实施，代码示例无处验证
2. Handoff 机制依赖 OpenCode Hook 机制，Hook 本身是配置而非代码
3. Mem0/Cognee 双 MCP 是配置示例（JSONC），已在规格文档中给出
4. 若未来需要，可作为 `examples/handoff-memory/` 目录的配置示例补充

---

## 4. 与现有文章的关系

### handoff-architecture.md（新建）

| 现有文章 | 关系 | 交叉引用点 |
|---------|------|-----------|
| `src/04-workflows/multi-agent-collab.md` | 互补 | Agent 间文件交接（WORKFLOW_STATE.md）vs 会话级 Handoff（MANIFEST.json） |
| `src/appendix-b/opencode/commands.md` | 引用 | `/handoff` 命令是 L1 层的基础实现 |
| `src/06-advanced/context-compression.md` | 互补 | DCP compress 是 Handoff 的前置工具 |
| `src/06-advanced/memory-mcp-pattern.md` | 互补 | 记忆系统是 Handoff 的持久化后端 |

### memory-mcp-pattern.md（新建）

| 现有文章 | 关系 | 交叉引用点 |
|---------|------|-----------|
| `src/06-advanced/memory-system.md` | 补充 | 本文聚焦 Mem0/Cognee 双 MCP，不重复 5 插件对比 |
| `src/06-advanced/context-compression.md` | 互补 | 上下文压缩是记忆系统的前置环节 |
| `src/04-workflows/handoff-architecture.md` | 互补 | 记忆系统是 Handoff 的持久化后端 |

---

## 5. SUMMARY.md 更新计划

新建 2 篇文章后需更新 `src/SUMMARY.md`：

```
第 4 章新增条目：
- [Handoff 架构与会话交接](04-workflows/handoff-architecture.md)

第 6 章新增条目：
- [记忆系统 MCP 模式](06-advanced/memory-mcp-pattern.md)
```

具体插入位置：
- 第 4 章：在 `multi-agent-collab.md` 之后（逻辑衔接 Agent 间交接 → 会话级交接）
- 第 6 章：在 `memory-system.md` 之后（逻辑衔接 记忆插件对比 → MCP 双方案模式）

---

## 6. 验证计划

文章写完后需执行：

1. **mdbook build** — 确认零警告零错误
2. **链接检查** — 确认 SUMMARY.md 新增条目指向的文件存在
3. **交叉引用检查** — 确认新文章的"关联章节"链接指向的文件存在
4. **HEDQ 快速模式** — `python .opencode/skills/hedq-audit/scripts/qa/run-hedq.py --quick`
5. **内容查重** — 确认与 memory-system.md / multi-agent-collab.md 无实质性重复

---

**文档版本**：v1.0
**分析依据**：2 个 explore agent 调研结果 + 5 个关键文件直读验证
**决策状态**：已决策 — 采用方案 B，新写 2 篇专门文章，暂不写配套代码
