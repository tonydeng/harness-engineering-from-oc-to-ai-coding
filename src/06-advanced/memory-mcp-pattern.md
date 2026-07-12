# 记忆系统 MCP 模式：Mem0 + Cognee 双 MCP 方案

> **Agent（智能体）** 没有持久化记忆时，每个新会话都从零开始。本文聚焦 **Mem0 + Cognee 双 MCP（模型上下文协议）** 方案，用三层记忆架构 + 异步抽取管线，把"会话事实"和"代码结构"分别交给两个原生 MCP 服务器管理。这是 [记忆系统设计](memory-system.md) 的补充篇——前者讲插件选型，本文讲 MCP 服务器组合模式。

## 无持久化记忆的三个痛点

OpenCode + oh-my-openagent 生态在跨会话记忆上存在三组核心痛点：

**痛点一：重复加载项目结构。** 一个 70K Token 的项目上下文，若不做记忆抽取，每次新会话都要重新加载目录树、依赖关系、调用链。智能体花 3-5 分钟全量重读，成本叠加严重。

**痛点二：重复提问需求。** 上一次会话刚澄清过的用户偏好、架构决策、技术选型理由，下一个会话全部丢失。用户被迫反复回答同一组问题，协作体验断裂。

**痛点三：协作记忆断层。** Sisyphus 委派给 Oracle 的探索过程、Metis 澄清过的需求细节，汇总后即丢弃。下一个智能体无法继承前一个智能体的探索轨迹，导致重复探索同一份代码。

生产调研揭示一个关键反差：被动上下文（AGENTS.md 等启动时加载的文件）使用率 100%，但主动工具（MCP 记忆检索）使用率仅 44%——智能体不会主动调用记忆工具，除非规则强制路由。这一发现直接决定了本方案的设计取向：**记忆加载必须被动触发，记忆路由必须写入 AGENTS.md 钉死**。

## 三层记忆架构

借鉴人类认知科学，把智能体记忆划分为三层，每层用不同的存储引擎和读写策略：

| 层级 | 含义 | 存储引擎 | 写入时机 | 读取策略 |
|------|------|---------|---------|---------|
| **Episodic（情景）** | 会话事件 + 时间索引 | Mem0（向量 + fact） | 会话结束异步抽取 | 多因子加权检索 |
| **Semantic（语义）** | 实体关系 + 知识图谱 | Cognee（ECL 图 + 向量） | 代码变更触发批处理 | 图遍历 + 向量召回 |
| **Procedural（程序）** | 验证成功的工作流步骤 | JSON 文档 | 仅验证成功时写入 | 启动加载 importance≥7 |

Episodic 记"发生了什么"，Semantic 记"代码长什么样"，Procedural 记"怎么做才对"。三层互补——Episodic 提供时间线索，Semantic 提供结构线索，Procedural 提供可复用的工作模板。

## 六大记忆系统横评

选型前先看清主流方案的全貌。下表是六款记忆系统的横向对比，数据来自元宝记忆横评：

| 系统 | 许可证 | 架构 | LongMemEval | 适用层 |
|------|--------|------|------------|--------|
| **Mem0** | Apache-2.0 | 向量 + fact 扁平 | 94.8% | Episodic |
| **Cognee** | Apache-2.0 | ECL 图 + 向量，codebase-aware | — | Semantic |
| **Zep/Graphiti** | Apache-2.0 | 双时间轴图谱，需 Neo4j | 63.8% | Semantic |
| **Letta/MemGPT** | Apache-2.0 | OS 分层自管 | — | 方向不符（运行时） |
| **Mneme** | 核心闭源 | 14 种认知类型 | — | 全层（闭源风险） |
| **腾讯 TencentDB-Agent-Memory** | MIT | L0-L3 四层 + Mermaid 画布 | — | 全层（需开发） |

**关键决策**：Mem0（94.8% 准确率，Token 省 90%）管会话事实，Cognee（codebase-aware，吃 38+ 种源码文件）管代码结构。两者均为 Apache-2.0 且原生 MCP，组合后覆盖 Episodic + Semantic 两层。Letta 方向反了——它是运行时自管记忆而非外挂存储；Mneme 核心闭源且仅 1 star，不推荐生产；腾讯方案 Token 省 61% 但无原生 MCP 需自桥。

## Mem0 + Cognee 双 MCP 方案

### 分工与配置

Mem0 管 Episodic：会话事实、用户偏好、决策复盘。Cognee 管 Semantic：codebase 结构、依赖关系、调用链。

```jsonc
// .opencode/opencode.json — 双 MCP 服务器配置
{
  "mcp": {
    "mem0": {
      "type": "remote",
      "url": "https://mcp.mem0.ai/mcp",
      "enabled": true,
      "headers": {
        "Authorization": "Bearer ${MEM0_API_KEY}"
      }
    },
    "cognee": {
      "type": "local",
      "command": ["cognee", "mcp"],
      "enabled": true,
      "environment": {
        "COGNEE_DATA_DIR": ".opencode/cognee"
      }
    }
  }
}
```

### Tool 白名单收紧

两个 MCP 服务器默认暴露 17 个工具，全部开放会让智能体在选择工具时产生歧义。把白名单收紧到 6 个核心工具：

| 服务器 | 保留工具 | 用途 |
|--------|---------|------|
| mem0 | `add` / `search` / `get` | 写入事实 / 检索事实 / 按 id 读取 |
| cognee | `cognify` / `recall` / `save_interaction` | 构建图谱 / 图谱检索 / 保存交互 |

### 三道防干扰防线

光配 MCP 不够，智能体仍可能乱调用。元宝建议的三道防线把"主动调用率 44%"拉到接近 100%：

1. **Tool 白名单 17→6**——只暴露上述 6 个工具，其余禁用，减少选择歧义。
2. **AGENTS.md 路由规则钉死**——在 AGENTS.md 中写入硬规则：代码结构问题→走 cognee，用户偏好/决策复盘→走 mem0。路由不依赖智能体自觉。
3. **Mem0 auto-dream**——配置 24 小时 / 5 个 session / 20 条 memories 触发合并去重，防止记忆库膨胀退化。

```text
// AGENTS.md 片段
- 检索代码结构、依赖、调用链 → 调用 cognee:recall
- 检索用户偏好、历史决策、会话事实 → 调用 mem0:search
- 禁止用 mem0 存代码结构，禁止用 cognee 存会话偏好
```

## 异步抽取管线

记忆写入若同步阻塞智能体主循环，会拖慢响应。参考 iEnable AI 的 12 层 SQLite 记忆 + 独立 cron 模式，把抽取放到后台 worker。

```mermaid
flowchart TB
    subgraph Agent["智能体层"]
        A["Agent 主循环"]
    end
    subgraph Async["异步抽取管线"]
        E["events/ 目录<br/>原始事件流"]
        W["后台 Worker<br/>cron 30min"]
        M0["Mem0<br/>Episodic"]
        C["Cognee<br/>Semantic"]
        P["Procedural JSON<br/>importance≥7"]
    end
    subgraph Trigger["触发源"]
        T1["会话结束"]
        T2["代码变更"]
        T3["验证成功"]
    end

    A -->|实时写入不阻塞| E
    T1 --> W
    W -->|抽取事实| M0
    T2 -->|增量 cognify| C
    T3 -->|写入工作流| P
    A -->|启动加载| P

    classDef agent fill:#4A90D9,stroke:#333,color:#fff
    classDef workflow fill:#FF9F43,stroke:#333,color:#fff
    classDef mcp fill:#A66CFF,stroke:#333,color:#fff
    class A agent
    class E,W,T1,T2,T3 workflow
    class M0,C,P mcp
```

**四步管线**：

1. **会话进行中**——智能体把原始事件写到 `.opencode/memory/events/` 目录，写文件不阻塞主循环。
2. **独立 worker（cron 每 30 分钟）**——从 events/ 读取原始事件，调用 LLM 抽取结构化事实写入 Mem0。worker 独立于智能体进程，故障不影响主循环。
3. **代码变更触发 cognee cognify**——git commit 后增量更新 codebase 图谱，只处理变更文件。
4. **验证成功时写入 Procedural JSON**——给工作流步骤打 importance 1-10 评分，启动时仅加载 importance≥7 的 15-20 条。低分条目定期归档，防止启动加载变慢。

## 多因子加权检索

单一向量检索的 Hit@1 基线只有 0.275——智能体问"上次怎么解决这个 bug 的"，召回的往往是无关记忆。引入多因子加权：

```text
score = 0.45 × vector_similarity
      + 0.25 × keyword_match
      + 0.20 × freshness(14天半衰期)
      + 0.10 × importance
```

- **vector_similarity（0.45）**——语义相似度，主召回信号
- **keyword_match（0.25）**——代码上下文（变量名、路径）的精确匹配
- **freshness（0.20）**——14 天半衰期，近期记忆权重更高
- **importance（0.10）**——Procedural 评分，验证成功的工作流加分

调参后 Hit@1 从 0.275 提升到 0.55，翻了一倍。freshness 因子解决了"三个月前的架构决策已被新方案取代"的过期记忆问题。

## 关键坑

### Cognee cognify 批处理阻塞

超过 5K 文件的项目，cognify 全量构建要 10-30 分钟，期间 recall 搜不到任何东西。**对策**：增量 cognify（仅变更文件）+ 夜间全量重建 + 阻塞期间降级为 Mem0 兜底。

### Mem0 project id 来自 git remote

Mem0 默认用 git remote URL 推断 project id，多项目共用同一 remote 时会混淆记忆。**对策**：显式配置 `MEM0_PROJECT_ID` 环境变量，不依赖推断。

### 双 MCP LLM 调用叠加成本

Mem0 和 Cognee 各自会调用 LLM 做抽取和摘要，两个 MCP 叠加 Token 开翻倍。**对策**：tool 白名单收紧 + AGENTS.md 路由规则减少误调用 + auto-dream 去重降低存储量。

## 常见反模式

### 手调启发式控制器

**现象**：为了"优化"记忆检索，手写一堆 if-else 规则决定何时查 Mem0、何时查 Cognee、何时跳过记忆。

**问题**：规则越调越复杂，最终变成一个无法维护的启发式怪兽，且每个项目都要重调。

**对策**：把路由规则固化到 AGENTS.md，用多因子加权检索替代手调阈值。智能体不该决定"怎么查"，只该决定"查什么"。

### 内联记忆写入阻塞 agent

**现象**：智能体每完成一步就同步调用 `mem0:add` 写记忆，主循环被 MCP 往返延迟拖慢。

**问题**：记忆写入成了性能瓶颈，智能体响应时间翻倍。

**对策**：所有记忆写入走 events/ 目录异步管线，worker 在后台抽取。智能体主循环只读不写。

### 单一通用存储不区分类型

**现象**：把会话事实、代码结构、工作流步骤全塞进一个记忆库，用同一个检索策略。

**问题**：代码结构需要图遍历，会话事实需要时间索引，工作流需要按 importance 过滤——混在一起哪种都查不准。

**对策**：三层记忆架构，Episodic / Semantic / Procedural 各自用合适的存储引擎，检索时按类型路由。

## 关联章节

- ← [记忆系统设计](memory-system.md)（本文的姊妹篇，讲插件选型视角）
- ← [上下文压缩与Token 预算](context-compression.md)（Compaction 与记忆的协同）
- → [DCP 与高级上下文管理插件](context/dcp-advanced-plugins.md)（上下文管理与记忆的边界）
- → [Handoff 架构](../04-workflows/handoff-architecture.md)（跨会话交接与记忆的集成）
