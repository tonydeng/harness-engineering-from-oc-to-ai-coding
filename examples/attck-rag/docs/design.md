# 设计文档：Java ATT&CK RAG

> 版本：v1.0 · 日期：2026-07-12
> 配套需求：[requirements.md](requirements.md)
> 架构约束：[AGENTS.md](../AGENTS.md) Scorpius DDD 四层架构

---

## 一、系统架构

本项目遵循 Scorpius DDD 四层架构，每层职责严格隔离。domain 层零框架依赖，infrastructure 层封装 Spring AI 与 JDBC 细节。

```mermaid
flowchart TB
    subgraph API["API 层 (api.rest)"]
        QC[QueryController]
        AR[ApiResponse 统一响应]
    end
    subgraph APP["Application 层 (application)"]
        AQS[AttckQueryAppService]
        DTO[QueryRequest / QueryResponse]
        ARP[AttckRagProperties]
    end
    subgraph DOM["Domain 层 (domain) - 纯 POJO"]
        QT[QueryType 枚举]
        AC[AttckChunk 模型]
        QCS[QueryClassifierService 接口]
        HRS[HybridRetrieverService 接口]
        ACR[AttckChunkRepository 接口]
    end
    subgraph INF["Infrastructure 层 (infrastructure)"]
        RQC[RuleQueryClassifier]
        VRS[VectorRetrievalService]
        JAC[JdbcAttckChunkRepository]
    end
    subgraph EXT["外部依赖"]
        PG[(PostgreSQL + pgvector)]
        OLL[Ollama LLM]
        SA[Spring AI 1.1.8]
    end

    QC --> AQS
    AQS --> QCS
    AQS --> HRS
    AQS --> OLL
    QCS -.实现.-> RQC
    HRS -.实现.-> VRS
    ACR -.实现.-> JAC
    VRS --> SA
    VRS --> JAC
    JAC --> PG
    SA --> OLL

    classDef agent fill:#4A90D9,stroke:#333,color:#fff
    classDef skill fill:#50C878,stroke:#333,color:#fff
    classDef workflow fill:#FF9F43,stroke:#333,color:#fff
    classDef external fill:#A66CFF,stroke:#333,color:#fff

    class QC,AR agent
    class AQS,DTO,ARP skill
    class QT,AC,QCS,HRS,ACR skill
    class RQC,VRS,JAC workflow
    class PG,OLL,SA external
```

### 分层规则

| 层 | 包路径 | 职责 | 禁止行为 |
|----|--------|------|----------|
| API | `com.scorpius.knowledge.attck.api.rest` | `@RestController` + `ApiResponse` | 写业务逻辑 |
| Application | `com.scorpius.knowledge.attck.application` | DTO + AppService 编排用例 | 含领域模型；含业务规则 |
| Domain | `com.scorpius.knowledge.attck.domain` | 纯 POJO + 接口 + 枚举 | 框架注解（除 `@Override`）；基础设施依赖 |
| Infrastructure | `com.scorpius.knowledge.attck.infrastructure` | 实现 domain 接口 | 反向依赖 application/api |

**分层设计原则**：DDD 四层架构的核心价值在于依赖方向的单向性——外层依赖内层，内层不感知外层存在。domain 层是整个系统的核心，它定义了业务概念（QueryType、AttckChunk）与能力契约（三个接口），但不知道这些能力如何被实现。infrastructure 层负责把 domain 的抽象落地为具体的 Spring AI 调用与 JDBC 查询。application 层编排用例流程，把分类、检索、披露、生成四个步骤串联起来。api 层只做协议转换，把 HTTP 请求映射为 application 层调用，把 application 层返回映射为 HTTP 响应。

这种分层让每一层都可以独立测试：domain 层用纯单元测试，infrastructure 层用集成测试（连真实 PostgreSQL 与 Ollama），application 层用 mock 测试，api 层用 MockMvc 测试。教学示例中这种可测试性尤为重要——读者可以通过测试用例反推每层的职责边界。

---

## 二、技术栈

| 组件 | 选型 | 版本 | 说明 |
|------|------|------|------|
| 框架 | Spring Boot | 3.5.15 | 基础启动框架 |
| AI 框架 | Spring AI | 1.1.8 GA | 已发 Maven Central，无需 milestone 仓库 |
| 向量数据库 | pgvector | 0.7.x | PostgreSQL 扩展，单实例部署 |
| 关系数据库 | PostgreSQL | 16+ | 启用 pgvector 扩展 |
| JDK | OpenJDK | 17 | LTS 版本 |
| LLM 推理 | Ollama | latest | 兼容 OpenAI `/v1/chat/completions` 接口 |
| Embedding 模型 | nomic-embed-text | - | 768 维，通过 Ollama API 调用 |
| LLM 模型 | qwen2.5 | 3B / 7B 量化 | EXACT/FACTUAL 用 3B，ANALYSIS 用 7B |

### Spring AI 1.1.8 关键 API 注意事项

| 旧 API（已废弃） | 新 API（1.1.8） |
|------------------|-----------------|
| `spring-ai-ollama-spring-boot-starter` | `spring-ai-starter-model-ollama` |
| `spring-ai-pgvector-store-spring-boot-starter` | `spring-ai-starter-vector-store-pgvector` |
| `spring-ai-openai-spring-boot-starter` | `spring-ai-starter-model-openai` |
| `SearchRequest.query(String)` | `SearchRequest.builder().query(String).build()` |
| `Document.getContent()` | `Document.getText()` |

---

## 三、数据模型

### 表结构

```sql:examples/attck-rag/config/schema.sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS attck_chunks (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chunk_text  TEXT NOT NULL,
    embedding   vector(768) NOT NULL,
    metadata    JSONB NOT NULL DEFAULT '{}',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 向量索引（IVFFlat，余弦距离）
CREATE INDEX IF NOT EXISTS idx_attck_embedding
    ON attck_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- 全文检索索引（GIN）
CREATE INDEX IF NOT EXISTS idx_attck_fts
    ON attck_chunks USING gin (to_tsvector('simple', chunk_text));

-- 元数据索引（GIN，支持 @> 包含查询）
CREATE INDEX IF NOT EXISTS idx_attck_metadata
    ON attck_chunks USING gin (metadata);

-- level 过滤索引（渐进披露用）
CREATE INDEX IF NOT EXISTS idx_attck_level
    ON attck_chunks ((metadata ->> 'level'));
```

### metadata JSONB 字段结构

| 字段 | 类型 | 取值示例 | 说明 |
|------|------|----------|------|
| `level` | string | `tactic` / `technique` / `sub_technique` | 三级层级，渐进披露过滤用 |
| `ta_id` | string | `TA0001` ~ `TA0043` | 战术 ID |
| `ta_name` | string | `Initial Access` | 战术名 |
| `t_id` | string | `T1059` | 技术 ID |
| `t_name` | string | `Command and Scripting Interpreter` | 技术名 |
| `sub_id` | string | `T1059.001` | 子技术 ID |
| `difficulty` | string | `⭐⭐⭐` | 难度标识 |
| `section` | string | `攻击流程` / `检测建议` / `Sigma规则` | 文档章节 |

### 索引设计说明

| 索引 | 用途 | 设计理由 |
|------|------|----------|
| IVFFlat | 向量相似度检索 | `lists=100` 适配 3K-5K chunks 规模，召回率与速度平衡 |
| GIN FTS | 全文关键字检索 | `to_tsvector('simple', chunk_text)` 避免中文分词器依赖 |
| GIN metadata | 元数据包含查询 | 支持 `metadata @> '{"ta_id":"TA0001"}'` 精确过滤 |
| level 表达式索引 | 渐进披露过滤 | `(metadata ->> 'level')` 加速按层级过滤 |

---

## 四、查询流水线

查询从 API 进入到响应返回，经过 4 个步骤，每步职责单一、可独立测试。

```mermaid
flowchart TB
    REQ[POST /api/v1/attck/query] --> S1
    S1["Step 1: 查询分类<br/>RuleQueryClassifier"]
    S2["Step 2: 混合检索<br/>VectorRetrievalService"]
    S3["Step 3: 渐进披露<br/>passesDisclosureGate"]
    S4["Step 4: LLM 生成<br/>AttckQueryAppService"]
    S4 --> RESP[ApiResponse QueryResponse]

    S1 -->|EXACT| S1A[匹配 T\\d{4} 或 TA\\d{4}]
    S1 -->|FACTUAL| S1B[含 是什么/定义/包括哪些]
    S1 -->|ANALYSIS| S1C[默认兜底]

    S2 --> S2A[向量召回 Spring AI]
    S2 --> S2B[FTS 召回 JdbcAttckChunkRepository]
    S2A --> S2C[RRF 融合 1/(60+rank)]
    S2B --> S2C

    S3 -->|depth 1| S3A[仅 tactic]
    S3 -->|depth 2| S3B[tactic + technique]
    S3 -->|depth 3| S3C[全部]

    classDef agent fill:#4A90D9,stroke:#333,color:#fff
    classDef skill fill:#50C878,stroke:#333,color:#fff
    classDef workflow fill:#FF9F43,stroke:#333,color:#fff

    class REQ,RESP agent
    class S1,S2,S3,S4 skill
    class S1A,S1B,S1C,S2A,S2B,S2C,S3A,S3B,S3C workflow
```

### Step 1：查询分类

`RuleQueryClassifier` 按规则将输入分为三类：

| 类型 | 匹配规则 | disclosureDepth | 默认模型 |
|------|----------|-----------------|----------|
| EXACT | 正则 `T\d{4}(\.\d{3})?` 或 `TA\d{4}` | 1 | qwen2.5:3b-instruct-q4_K_M |
| FACTUAL | 含「是什么」「定义」「包括哪些」 | 2 | qwen2.5:3b-instruct-q4_K_M |
| ANALYSIS | 默认兜底 | 3 | qwen2.5:7b-instruct-q4_K_M |

### Step 2：混合检索

`VectorRetrievalService` 执行双路召回 + RRF 融合：

1. **向量召回**：Spring AI `VectorStore.similaritySearch(SearchRequest.builder().query(q).topK(n).build())`
2. **FTS 召回**：`JdbcAttckChunkRepository.fullTextSearch(query, limit)`，用 `to_tsvector @@ plainto_tsquery + ts_rank`
3. **RRF 融合**：`score = 1/(60+rank_vector) + 1/(60+rank_fts)`，应用层手写实现

### Step 3：渐进披露

`passesDisclosureGate` 按 `QueryType.disclosureDepth` 过滤 metadata.level：

| depth | 允许的 level | 场景 |
|-------|--------------|------|
| 1 | `tactic` | 精确 TID 查询，单篇文档正文 |
| 2 | `tactic` + `technique` | 战术聚合，同战术所有技术摘要 |
| 3 | `tactic` + `technique` + `sub_technique` | 语义分析，全库 Top-5 + 元数据聚合 |

### Step 4：LLM 生成

`AttckQueryAppService` 组装 Prompt 调用 Ollama：

- 通过 Spring AI OpenAI 客户端（`base-url` 指向 Ollama）
- 模型由 `QueryType.getDefaultModel()` 决定
- 响应包含 `queryType` / `disclosureDepth` / `answer` / `sources[]`

---

## 五、方案 C 借鉴设计

依据 ADR 推荐方案 C，从 Scorpius（Qdrant + Spring AI + Modular RAG）选择性借鉴，不照搬实现。Spring AI 2.0 尚未 GA，本项目使用 1.1.8 GA 版本。

### 5.1 metadata 预过滤（Phase 2）

**借鉴思想**：Scorpius 用 Qdrant payload 过滤实现向量级数据隔离，避免「先召回后丢弃」浪费。

**本项目实现**：用 SQL `WHERE` 子句在向量检索时同步过滤，效果等价于 Qdrant payload：

```sql:examples/attck-rag/config/schema.sql
-- 预过滤查询示例（Phase 2 引入）
SELECT id, chunk_text, metadata,
       1 - (embedding <=> :query_embedding) AS similarity
FROM attck_chunks
WHERE metadata ->> 'level' IN (:allowed_levels)
  AND metadata ->> 'ta_id' = :ta_id
ORDER BY embedding <=> :query_embedding
LIMIT :top_k;
```

**对比当前实现**：

| 维度 | 当前（Phase 1） | Phase 2 改进 |
|------|----------------|--------------|
| 过滤时机 | 召回后用 `passesDisclosureGate` 丢弃 | 向量检索时同步过滤 |
| 召回浪费 | 高（先全量召回再过滤） | 低（数据库层直接过滤） |
| 透明性 | 高（应用层逻辑可见） | 高（SQL 可见） |
| 性能 | 受限于全量召回 | 利用 `idx_attck_level` 索引加速 |

### 5.2 查询扩展示例（Phase 3）

**借鉴思想**：Scorpius 用查询扩展提升语义召回率。

**本项目实现**：`RuleQueryClassifier` 增加可选 TID 同义词扩展，作为「高级模式」显式开关：

| 原始查询 | 扩展后查询 |
|----------|------------|
| `T1059` | `T1059` + `Command and Scripting Interpreter` |
| `T1566` | `T1566` + `Phishing` |
| `T1059.001` | `T1059.001` + `PowerShell` |

**设计约束**：

- 默认关闭，主流程保持 RRF 透明
- 开启后查询扩展可见、可关闭、可审计
- 不引入外部同义词库，硬编码常见 TID 映射

### 5.3 Modular RAG 演进路径（Phase 1 文档化 + Phase 4 监控）

**借鉴思想**：Scorpius 采用 Modular RAG 架构（检索-生成-评估模块解耦）。

**本项目处理**：文档化说明，不绑定 Spring AI 2.0 API：

- 当前实现已具备 Modular RAG 雏形（分类-检索-披露-生成四步解耦）
- 完整 Modular RAG（含评估回路、自适应检索）待 Spring AI 2.0 GA 后评估
- **不推荐当前迁移**：Spring AI 2.0 尚未 GA，API 不稳定

**重新评估迁移的触发条件**：

1. Spring AI 2.0 正式 GA 且 API 稳定 6 个月+
2. 书籍定位调整为生产参考
3. ATT&CK 规模增长到 100K+ chunks
4. Scorpius 开源知识库模块

---

## 六、关键接口定义

### Domain 层接口契约

```java:examples/attck-rag/java/src/main/java/com/scorpius/knowledge/attck/domain/service/QueryClassifierService.java
package com.scorpius.knowledge.attck.domain.service;

import com.scorpius.knowledge.attck.domain.model.QueryType;

/**
 * 查询分类服务接口。
 * 负责将用户原始查询分类为 EXACT / FACTUAL / ANALYSIS 三类，
 * 决定后续检索策略、渐进披露深度与 LLM 模型选择。
 */
public interface QueryClassifierService {

    /**
     * 对用户查询进行分类。
     *
     * @param query 用户原始查询字符串
     * @return 查询类型枚举，永不返回 null
     */
    QueryType classify(String query);
}
```

```java:examples/attck-rag/java/src/main/java/com/scorpius/knowledge/attck/domain/service/HybridRetrieverService.java
package com.scorpius.knowledge.attck.domain.service;

import com.scorpius.knowledge.attck.domain.model.AttckChunk;
import com.scorpius.knowledge.attck.domain.model.QueryType;
import java.util.List;

/**
 * 混合检索服务接口。
 * 负责融合向量召回与全文检索结果，应用 RRF 算法重排。
 */
public interface HybridRetrieverService {

    /**
     * 执行混合检索。
     *
     * @param query     用户原始查询
     * @param queryType 查询类型（影响检索策略与 topK）
     * @param topK      最终返回的 chunk 数量
     * @return 融合重排后的 chunk 列表，按相关性降序
     */
    List<AttckChunk> retrieve(String query, QueryType queryType, int topK);
}
```

```java:examples/attck-rag/java/src/main/java/com/scorpius/knowledge/attck/domain/repository/AttckChunkRepository.java
package com.scorpius.knowledge.attck.domain.repository;

import com.scorpius.knowledge.attck.domain.model.AttckChunk;
import java.util.List;

/**
 * ATT&CK chunk 仓储接口。
 * 封装全文检索与元数据查询能力，向量检索由 Spring AI VectorStore 负责。
 */
public interface AttckChunkRepository {

    /**
     * 全文检索（FTS）。
     *
     * @param query 查询字符串
     * @param limit 最大返回数量
     * @return 匹配的 chunk 列表，按 ts_rank 降序
     */
    List<AttckChunk> fullTextSearch(String query, int limit);
}
```

### Domain 层模型

```java:examples/attck-rag/java/src/main/java/com/scorpius/knowledge/attck/domain/model/QueryType.java
package com.scorpius.knowledge.attck.domain.model;

/**
 * 查询类型枚举。
 * 每个类型绑定渐进披露深度与默认 LLM 模型。
 */
public enum QueryType {

    EXACT(1, "qwen2.5:3b-instruct-q4_K_M"),
    FACTUAL(2, "qwen2.5:3b-instruct-q4_K_M"),
    ANALYSIS(3, "qwen2.5:7b-instruct-q4_K_M");

    private final int disclosureDepth;
    private final String defaultModel;

    QueryType(int disclosureDepth, String defaultModel) {
        this.disclosureDepth = disclosureDepth;
        this.defaultModel = defaultModel;
    }

    public int getDisclosureDepth() {
        return disclosureDepth;
    }

    public String getDefaultModel() {
        return defaultModel;
    }
}
```

---

## 七、API 契约

### POST /api/v1/attck/query

**请求体**：

```json
{
  "question": "T1059 是什么技术？",
  "topK": 5
}
```

**响应体**（`ApiResponse<QueryResponse>`）：

```json
{
  "success": true,
  "message": "OK",
  "data": {
    "queryType": "EXACT",
    "disclosureDepth": 1,
    "answer": "T1059 是 Command and Scripting Interpreter...",
    "sources": [
      {
        "id": "uuid-...",
        "text": "T1059 - Command and Scripting Interpreter...",
        "metadata": {
          "level": "technique",
          "t_id": "T1059",
          "t_name": "Command and Scripting Interpreter"
        },
        "score": 0.95
      }
    ]
  },
  "errorCode": null,
  "timestamp": "2026-07-12T10:30:00Z"
}
```

### GET /api/v1/attck/health

返回 `ApiResponse<String>`，`data` 为 `"OK"`，用于健康检查。

---

## 八、配置设计

### application.yml 关键配置

```yaml:examples/attck-rag/java/src/main/resources/application.yml
server:
  port: 8000

spring:
  application:
    name: attck-rag

  # ---- PostgreSQL + pgvector ----
  datasource:
    url: jdbc:postgresql://localhost:5432/attck_rag
    username: postgres
    password: postgres
    driver-class-name: org.postgresql.Driver

  # ---- Spring AI (Scorpius: OpenAI-compatible client → Ollama) ----
  ai:
    # OpenAI-compatible client 指向 Ollama（Scorpius 标准配置风格）
    openai:
      base-url: http://localhost:11434/v1
      api-key: ollama  # Ollama API key 占位
      chat:
        options:
          model: qwen2.5:7b-instruct-q4_K_M
          temperature: 0.1
      embedding:
        options:
          model: nomic-embed-text  # Ollama 支持的 embed 模型

    vectorstore:
      pgvector:
        index-type: IVFFlat
        distance-type: COSINE_DISTANCE
        dimensions: 768

# ---- ATT&CK RAG 自定义配置 ----
attck:
  rag:
    # 模型降级链（按查询类型路由不同模型）
    models:
      exact: qwen2.5:3b-instruct-q4_K_M
      factual: qwen2.5:3b-instruct-q4_K_M
      analysis: qwen2.5:7b-instruct-q4_K_M
    # 检索参数
    retrieval:
      top-k: 5
      similarity-threshold: 0.3
      rrf-constant: 60
      over-retrieve-factor: 2
    # 数据源路径 (mdBook 源码)
    source-path: /path/to/attck-knowledge/src
```

### AttckRagProperties 配置绑定

`AttckRagProperties` 使用 `@ConfigurationProperties(prefix = "attck.rag")` 绑定，包含三个静态内部类：

| 字段 | 类型 | 说明 |
|------|------|------|
| `models` | `Models` | 三类查询对应的 LLM 模型名 |
| `retrieval` | `Retrieval` | 检索参数（topK / 阈值 / RRF 常量 / 过召回因子） |
| `sourcePath` | `String` | ATT&CK 知识库源路径（数据导入用） |

**配置规则**（来自 AGENTS.md）：

- 前缀 `attck.rag`，不使用 `spring.attck.rag`
- 禁止 `@Value`，全部走 `@ConfigurationProperties`
- 禁止 `@PostConstruct`，初始化逻辑用 `ApplicationRunner` 或 `InitializingBean`

---

## 九、设计决策摘要

| 决策点 | 选择 | 理由 |
|--------|------|------|
| 向量数据库 | pgvector | 单实例部署，教学门槛低，不引入 Qdrant |
| AI 框架 | Spring AI 1.1.8 GA | API 稳定，已发 Maven Central |
| Embedding 模型 | nomic-embed-text | Ollama 原生支持，无需额外 Python 依赖；768 维与 pgvector 索引匹配 |
| 检索融合 | 应用层手写 RRF | 透明可见，不依赖框架黑箱 Advisor |
| LLM 客户端 | Spring AI OpenAI 客户端指向 Ollama | 兼容 `/v1/chat/completions`，切换真实 OpenAI 仅改 `base-url` |
| metadata 过滤 | SQL `WHERE` 子句（Phase 2） | 借鉴 Qdrant payload 思想，用 SQL 实现等价效果 |
| Modular RAG | 文档化说明，不迁移 | Spring AI 2.0 未 GA，教学优先 |

---

## 参考资料

- [AGENTS.md](../AGENTS.md) — 项目约束与验证清单
- [README.md](../README.md) — 项目使用说明
- [java/README.md](../java/README.md) — Java 实现说明
- [ADR：方案 C 选择性借鉴决策](../../../docs/planning/specs/java-attck-rag-scorpius-reference-adr.md)
- [requirements.md](requirements.md) — 需求规格文档
- [第 7 章案例：本地 RAG 知识库](../../../src/07-case-studies/case-local-rag-knowledge.md)
