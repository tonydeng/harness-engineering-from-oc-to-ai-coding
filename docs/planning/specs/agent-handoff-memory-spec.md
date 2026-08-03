# AI 编码智能体 Handoff 机制与记忆系统设计规格

> 生成日期：2026-07-12
> 调研范围：4 个来源（元宝记忆横评、Scorpius Handoff、生产模式调研、OpenCode 生态现状）
> 适用对象：OpenCode + oh-my-openagent 生态的所有智能体（Sisyphus / Oracle / Metis / Momus / Hephaestus 等）

---

## 1. 问题陈述

当前 OpenCode + oh-my-openagent 生态在跨会话交接和长期记忆上存在三组核心痛点：

**痛点一：会话交接信息丢失。** OpenCode 已有 `/handoff` 命令和 `compress` 工具（DCP），但交接依赖智能体自觉输出摘要，无强制 schema 验证。新会话启动时，智能体要么全量读取历史（Token 爆炸），要么只读摘要（关键决策丢失）。Scorpius 的实践显示，文件式交接若缺少 JSON schema 验证、文件锁、自动回滚，`current.md` 会成为单点故障，并发会话还可能互相覆盖。

**痛点二：无持久化记忆，重复劳动。** 当前会话管理依赖文件式 AGENTS.md 和上下文压缩，所有上下文都是临时的。智能体每开一个新会话都要重新理解项目结构、用户偏好、历史决策。一个 70K Token 的项目上下文，若不做记忆抽取，每次会话都要重新加载，成本叠加严重。

**痛点三：上下文膨胀与检索效率矛盾。** 随着对话轮次增加，上下文窗口快速膨胀，智能体输出质量渐进退化。生产调研揭示一个关键反差：被动上下文（AGENTS.md / CLAUDE.md 等启动时加载的文件）使用率 100%，但主动工具（MCP 记忆检索）使用率仅 44%——意味着智能体不会主动调用记忆工具，除非规则强制路由。这一发现直接决定了本方案的设计取向：记忆加载必须被动触发，记忆路由必须写入 AGENTS.md 钉死，而非依赖智能体自觉。

**痛点四：多智能体协作记忆断层。** oh-my-openagent 注册了 Sisyphus（调度）、Oracle（架构决策）、Metis（需求澄清）、Momus（计划审查）、Hephaestus（深度执行）等多个智能体。当前各智能体之间通过 Sisyphus 汇总结果，但汇总后上下文即丢弃，下一个智能体无法继承前一个智能体的探索过程。这导致重复探索同一份代码、重复提问同一组需求，协作效率远低于预期。

## 2. 设计目标

| 指标 | 当前基线 | 目标值 | 验证方法 |
|------|---------|--------|---------|
| 上下文恢复 Token 占用 | 70K+ | ≤1.5K（启动加载） | 统计 `importance≥7` 的记忆条目 Token 总和 |
| 跨会话信息保真度 | 依赖人工摘要 | ≥95% 关键决策可追溯 | 对比 10 次交接的决策点丢失率 |
| 上下文恢复时间 | 全量重读 3-5 分钟 | ≤3 秒（选择性加载） | 从 SessionStart 到首个工具调用的时间差 |
| 记忆检索 Hit@1 | N/A（无记忆） | ≥0.50 | 多因子加权检索基准测试 |
| 记忆写入阻塞 | 同步阻塞 | 异步非阻塞 | 后台 worker 抽取，不阻塞 agent 主循环 |
| 交接文档验证 | 人工检查 | 100% JSON schema 校验 | schema validator 自动拦截格式错误 |

## 3. 方案调研综合

### 3.1 Handoff 机制对比

| 方案 | 核心机制 | Token 效率 | 可靠性 | OpenCode 集成度 |
|------|---------|-----------|--------|----------------|
| Scorpius 文件式（4 层） | current.md + archive + ThreadLocal + JWT | 中（全量读取） | 中（无 schema/锁） | 低（需改造） |
| OpenCode `/handoff` | DCP 压缩 + 新 session | 中 | 中（依赖 agent 合规） | 高（已内置） |
| AAHP 8 文件协议 | MANIFEST.json 选择性阅读 | 高（省 98%） | 高（结构化） | 中（需适配） |
| Claude Code Hook | SessionStart/PreCompact 被动触发 | 高（100% 使用率） | 高（自动触发） | 中（需 Hook 机制） |

**关键洞察**：被动上下文（Hook 触发）使用率 100% vs 主动工具（MCP）使用率 44%。Handoff 必须设计为被动加载，而非依赖 agent 主动调用。

### 3.2 记忆系统对比

| 系统 | 许可证 | 架构 | LongMemEval | MCP 支持 | 适用层 |
|------|--------|------|------------|---------|--------|
| Mem0 | Apache-2.0 | 向量+fact 扁平 | 94.8% | 官方 mem0-mcp | Episodic |
| Cognee | Apache-2.0 | ECL 图+向量 | — | 原生 `cognee mcp` | Semantic |
| Zep/Graphiti | Apache-2.0 | 双时间轴图谱 | 63.8% | 需 Neo4j | Semantic |
| Letta (MemGPT) | Apache-2.0 | OS 分层自管 | — | — | 方向不符（是运行时） |
| Mneme | 核心闭源 | 14 认知类型 | — | mneme-mcp-stdio | 全层（闭源风险） |
| 腾讯 TencentDB | MIT | L0-L3 四层 | — | 无 MCP 需自桥 | 全层（需开发） |

**关键决策**：Mem0（94.8% 准确率，Token 省 90%）管会话事实，Cognee（codebase-aware，吃 38+ 种源码）管代码结构。两者均为 Apache-2.0 且原生 MCP，组合后覆盖 Episodic + Semantic 两层。

## 4. 推荐方案

### 4.1 Handoff 机制：混合式四层架构

**选型决策**：OpenCode `/handoff`（基础）+ AAHP MANIFEST.json（选择性阅读）+ JSON schema 验证（可靠性）+ Hook 被动加载（使用率）。

**理由**：OpenCode `/handoff` 已内置，无需重建；AAHP 的 MANIFEST.json 模式让 agent 按需选择文件读取（省 98% Token）；Scorpius 的弱点（无 schema、无锁、单点故障）通过 JSON schema + 文件锁 + archive 冗余弥补；Claude Code 的 Hook 模式解决"agent 不主动调用"的问题。

**四层设计**：

| 层级 | 机制 | 存储位置 | 解决的问题 |
|------|------|---------|-----------|
| L1 文件式交接 | `.handoff/MANIFEST.json` + `current.md` + `archive/` | Git 仓库 | 结构化交接、版本可追溯 |
| L2 选择性阅读 | MANIFEST.json 声明每文件摘要+Token 估算，agent 按需读取 | 同 L1 | Token 爆炸（从 70K→1.5K） |
| L3 Schema 验证 | JSON schema 强制校验 + 文件锁（flock）防并发 | pre-commit hook | 格式错误、并发覆盖 |
| L4 Hook 被动加载 | SessionStart 自动 cat MANIFEST + PreCompact 紧急 dump | OpenCode Hook | agent 不主动调用（44%→100%） |

**MANIFEST.json 核心结构**：

```jsonc
{
  "session_id": "uuid",
  "created_at": "ISO-8601",
  "goal": "本次会话目标一句话",
  "files": [
    { "path": "current.md", "summary": "当前进展", "tokens": 800, "priority": "required" },
    { "path": "decisions.md", "summary": "关键决策记录", "tokens": 300, "priority": "optional" },
    { "path": "next-actions.md", "summary": "下一步动作", "tokens": 200, "priority": "required" }
  ],
  "total_tokens": 1300,
  "schema_version": "1.0"
}
```

### 4.2 记忆系统：三层架构 + 异步抽取

**选型决策**：Mem0 + Cognee 双 MCP + 独立异步 worker + 多因子加权检索。

**理由**：元宝横评证实 Mem0（94.8%）+ Cognee（codebase-aware）组合最优；iEnable AI 的 12 层 SQLite 记忆 + 独立 cron 证明异步抽取可行（~1K Token vs 70K+，~$5/天）；多因子加权检索使 Hit@1 从 0.275→0.55。

**三层记忆架构**：

| 层级 | 存储 | 写入时机 | 读取策略 |
|------|------|---------|---------|
| Episodic（情景） | Mem0（向量+fact，时间索引） | 会话结束异步抽取 | 混合 0.7×cosine + 0.3×exp(-age/half-life) |
| Semantic（语义） | Cognee（ECL 图+向量，codebase 依赖图谱） | `cognee cognify` 批处理 | 图遍历 + 向量召回 |
| Procedural（程序） | JSON 文档 `.opencode/memory/procedural/` | 仅验证成功时写入 | 启动加载 `importance≥7` 的条目 |

**异步抽取管线**（参考 iEnable AI 模式）：

1. 会话进行中：agent 写原始事件到 `.opencode/memory/events/`（不阻塞）
2. 会话结束/定时触发：独立 worker（cron 每 30 分钟）抽取事实到 Mem0
3. 代码变更后：触发 `cognee cognify` 增量更新 codebase 图谱
4. 验证成功时：写入 Procedural JSON（importance 1-10 评分）

**多因子加权检索**：

```
score = 0.45 × vector_similarity + 0.25 × keyword_match + 0.20 × freshness(14天半衰期) + 0.10 × importance
```

**三道防干扰防线**（来自元宝建议）：
1. Tool 白名单 17→6（仅暴露 `mem0:add/search/get` + `cognee:cognify/recall/save_interaction`）
2. AGENTS.md 钉死路由规则（代码问题→cognee，偏好/决策→mem0）
3. Mem0 auto-dream（24h / 5 session / 20 memories 合并去重）

### 4.3 集成架构

```mermaid
flowchart TB
    subgraph Agent["智能体层"]
        S[Sisyphus]
        O[Oracle]
        M[Metis]
    end
    subgraph Handoff["Handoff 机制（被动加载）"]
        H1["/handoff 命令"]
        H2["MANIFEST.json"]
        H3["Hook: SessionStart/PreCompact"]
        H1 --> H2
        H3 --> H2
    end
    subgraph Memory["记忆系统（异步抽取）"]
        W["后台 Worker<br/>cron 30min"]
        M0["Mem0 MCP<br/>Episodic"]
        C["Cognee MCP<br/>Semantic"]
        P["Procedural JSON"]
        W --> M0
        W --> C
        W --> P
    end
    subgraph Storage["存储层"]
        V[("Qdrant<br/>向量")]
        G[("NetworkX<br/>图")]
        F[("文件系统<br/>JSON+MD")]
    end

    Agent -->|SessionStart| Handoff
    Agent -->|tool 调用| Memory
    M0 --> V
    C --> G
    P --> F
    H2 --> F

    classDef agent fill:#4A90D9,stroke:#333,color:#fff
    classDef workflow fill:#FF9F43,stroke:#333,color:#fff
    classDef mcp fill:#A66CFF,stroke:#333,color:#fff
    class S,O,M agent
    class H1,H2,H3,W workflow
    class M0,C,P,V,G,F mcp
```

**数据流说明**：
- **会话启动**：Hook 触发（SessionStart）→ 读取 MANIFEST.json → 按 priority 选择性加载 required 文件 → 从 Procedural JSON 加载 importance≥7 的条目 → agent 携带 ≤1.5K Token 的精简上下文开始工作
- **会话进行**：agent 通过 MCP 调用 Mem0（偏好/决策检索）或 Cognee（代码结构检索）→ 原始事件实时写入 `events/` 目录（不阻塞 agent 主循环）→ AGENTS.md 路由规则确保代码问题走 cognee、偏好问题走 mem0
- **会话结束**：`/handoff` 命令生成 MANIFEST.json + current.md → archive 归档旧文件 → 后台 worker 异步从 events/ 抽取事实写入 Mem0 → 代码变更触发 cognee cognify 增量更新
- **跨智能体协作**：Sisyphus 委派任务时附带 handoff 摘要 → 子智能体启动时从 Mem0 检索相关历史决策 → 避免重复探索

## 5. 实施路线图

```mermaid
gantt
    title Handoff + 记忆系统实施时间线
    dateFormat YYYY-MM-DD
    axisFormat %m-%d

    section Phase 1 - Handoff 基础
    MANIFEST.json schema 定义        :p1a, 2026-07-15, 5d
    /handoff 命令增强（schema 验证）  :p1b, after p1a, 5d
    SessionStart Hook 集成           :p1c, after p1b, 3d
    Phase 1 验收                     :milestone, after p1c, 0d

    section Phase 2 - 记忆 MCP
    Mem0 MCP 配置 + tool 白名单      :p2a, 2026-07-25, 4d
    Cognee MCP 配置 + cognify 调度   :p2b, after p2a, 4d
    AGENTS.md 路由规则写入           :p2c, after p2b, 2d
    Phase 2 验收                     :milestone, after p2c, 0d

    section Phase 3 - 异步与优化
    后台 worker（事件抽取）          :p3a, 2026-08-05, 5d
    多因子加权检索调优               :p3b, after p3a, 4d
    Procedural importance 评分       :p3c, after p3b, 3d
    auto-dream 去重配置              :p3d, after p3c, 2d
    Phase 3 验收                     :milestone, after p3d, 0d
```

### Phase 1：Handoff 基础（2 周，可独立交付）

- 定义 MANIFEST.json JSON schema（schema_version / files / priority / tokens）
- 增强 `/handoff` 命令：生成 MANIFEST.json + schema 验证 + archive 归档
- 集成 SessionStart Hook：自动 cat MANIFEST + 选择性加载 required 文件
- **交付物**：`.handoff/` 目录结构 + schema validator + Hook 脚本

### Phase 2：记忆 MCP 接入（1.5 周，依赖 Phase 1）

- 配置 Mem0 MCP（remote，`https://mcp.mem0.ai/mcp`）+ Cognee MCP（local，`cognee mcp`）
- Tool 白名单 17→6（仅 `mem0:add/search/get` + `cognee:cognify/recall/save_interaction`）
- AGENTS.md 写入路由规则：代码问题→cognee，偏好/决策→mem0
- **交付物**：OpenCode MCP 配置模板 + AGENTS.md 更新 + 路由规则文档

### Phase 3：异步抽取与检索优化（2 周，依赖 Phase 2）

- 实现后台 worker（cron 每 30 分钟）：从 `events/` 目录读取原始事件，调用 LLM 抽取结构化事实写入 Mem0。worker 独立于 agent 进程运行，故障不影响 agent 主循环
- 调优多因子加权检索（vector 0.45 + keyword 0.25 + freshness 0.20 + importance 0.10），通过基准测试验证 Hit@1 从基线 0.275 提升至 ≥0.50
- 实现 Procedural importance 评分（1-10，仅验证成功的工作流写入，启动加载 ≥7 的 15-20 条，参考 Moneylab AI 实践）
- 配置 Mem0 auto-dream（24h / 5 session / 20 memories 合并去重），防止记忆库膨胀退化
- **交付物**：worker 脚本 + 检索调参报告 + auto-dream 配置 + 基准测试结果

## 6. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| Cognee cognify 批处理阻塞（>5K 文件 10-30 分钟，期间 recall 搜不到） | 代码结构记忆不可用 | 增量 cognify（仅变更文件）+ 夜间全量重建 + 期间降级为 Mem0 兜底 |
| Mem0 + Cognee 双 MCP LLM 调用叠加成本 | Token 开翻倍 | tool 白名单收紧 + 路由规则减少误调用 + auto-dream 去重降低存储量 |
| 并发会话损坏 current.md | 交接信息丢失 | 文件锁（flock）+ archive 冗余 + schema 验证拦截损坏文件 |
| Mem0 project id 来自 git remote | 多项目混淆 | 显式配置 `MEM0_PROJECT_ID` 环境变量，不依赖 git remote 推断 |
| OpenCode context 压缩阈值不当 | 压缩过早/过晚 | 调到 0.7（元宝建议），配合 DCP `compress` 工具手动触发 |
| 异步 worker 故障 | 事件堆积不抽取 | worker 心跳监控 + 堆积告警 + 手动触发 `mem0:add` 兜底 |
| Procedural JSON 膨胀 | 启动加载变慢 | importance 评分 + 仅加载 ≥7 + 定期归档低分条目 |

## 7. 验收标准

### Handoff 机制 DoD

- [ ] MANIFEST.json 通过 JSON schema 验证（schema_version / files / priority / tokens 字段齐全）
- [ ] `/handoff` 命令生成 MANIFEST.json + current.md + archive 旧文件
- [ ] SessionStart Hook 自动读取 MANIFEST.json 并选择性加载 required 文件
- [ ] 并发会话写入时文件锁生效（flock），不互相覆盖
- [ ] 交接后新会话 Token 占用 ≤1.5K（启动加载）
- [ ] 上下文恢复时间 ≤3 秒

### 记忆系统 DoD

- [ ] Mem0 MCP + Cognee MCP 配置成功，6 个 tool 在白名单内
- [ ] AGENTS.md 包含路由规则（代码问题→cognee，偏好→mem0）
- [ ] 后台 worker 每 30 分钟从 events/ 抽取事实到 Mem0
- [ ] 多因子加权检索 Hit@1 ≥0.50（基准测试）
- [ ] Procedural JSON 仅在验证成功时写入，启动加载 importance≥7 条目
- [ ] Mem0 auto-dream 配置生效（24h / 5 session / 20 memories 合并去重）
- [ ] 跨会话信息保真度 ≥95%（10 次交接决策点丢失率测试）

### 集成验收

- [ ] 完成一次完整闭环：会话 A → `/handoff` → 会话 B 启动 → Hook 加载 → MCP 检索 → worker 抽取
- [ ] 全流程不阻塞 agent 主循环（异步）
- [ ] 三个 Phase 可独立交付，每个 Phase 结束有可演示的功能

## 8. 参考资料

- **元宝记忆系统横评**：Mem0 / Cognee / Zep / Letta / Mneme / 腾讯 6 大系统对比，双 MCP 推荐方案，含 OpenCode 配置模板和三道防干扰防线
- **Scorpius Handoff 机制**：4 层架构（文件式交接 + ThreadLocal 运行时上下文 + Hibernate 数据隔离 + JWT 会话管理），AGENTS.md 219-318 行定义模板和验证协议
- **生产模式调研**：OpenCode DCP（compress 工具 + context epochs）/ Claude Code Hook（SessionStart/PreCompact/UserPromptSubmit + CLAUDE.md wake-up files）/ 三层记忆架构（Episodic 向量库 + Semantic 知识图谱 + Procedural JSON）/ AAHP 8 文件协议（MANIFEST.json 选择性阅读）/ iEnable AI（12 层 SQLite 记忆 + 独立 cron）/ Moneylab AI（pgvector + importance 1-10 评分）/ PostgreSQL Agent（500K embeddings / 10 并发 agent / p95=210ms）
- **OpenCode 生态现状**：`/handoff` 命令 + `compress` 工具（DCP）+ oh-my-openagent 智能体注册（Sisyphus / Oracle / Metis / Momus / Hephaestus 等）+ AGENTS.md 跨智能体协作规范
- **关键数据**：LongMemEval 94.8%（Mem0）/ Token 省 90%（Mem0）/ Token 省 61%（腾讯）/ SWE-bench 58.4%→64.2%（腾讯）/ Hit@1 0.275→0.55（多因子加权）/ Token 省 98%（AAHP）/ ~$5/天（iEnable AI）/ 被动上下文 100% vs 主动工具 44%（Claude Code 调研）

---

**文档版本**：v1.0
**作者**：agent-engineer + architecture-consultant（agile-coach 协调）
**评估维度**：跨会话交接可靠性 + 长期记忆检索效率 + OpenCode 生态集成度 + 生产可落地性
