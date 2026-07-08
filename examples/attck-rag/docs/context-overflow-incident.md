# 上下文超限事件记录：GLM-5.2 FP8 评估过程 400 错误

> **事件编号**：INC-2026-07-08-001
> **发生日期**：2026-07-08
> **影响范围**：ATT&CK RAG Zvec 替换评估过程中的单次推理调用
> **严重级别**：低（评估过程可恢复，未影响最终决策）
> **关联文档**：`tech-decision-zvec-evaluation.md`（本事件所在的评估任务产出）

---

## 一、事件概述

在对 `examples/attck-rag/` 进行 sqlite-vec → Zvec 替换评估的过程中，触发了一次模型上下文超限错误。模型 `glm-5.2-fp8` 拒绝了 204,062 tokens 的请求，超出其 200,000 tokens 的硬性上限。

本事件本身**不影响评估结论**——通过上下文压缩（compress 工具）已恢复并完成完整报告。但记录此事件有教学价值：展示了大型多 Agent 协作评估任务的上下文管理挑战，以及压缩策略作为缓解手段的实际效果。

---

## 二、错误原始信息

```
upstream 智谱-internal/glm-5.2-fp8 returned 400:
{
  "error": {
    "message": "litellm.BadRequestError: OpenAIException - data: {
      'error': {
        'message': {
          'object': 'error',
          'message': 'Requested token count exceeds the model's maximum context length of 200000 tokens. You requested a total of 204062 tokens: 172062 tokens from the input messages and 32000 tokens for the completion. Please reduce the number of tokens in the input messages or the completion to fit within the limit.',
          'type': 'BadRequestErro...
        }
      }
    }. Received Model Group=glm-5.2-fp8
    Available Model Group ...(truncated)
  }
}
```

### 关键数字

| 指标 | 数值 | 说明 |
|------|------|------|
| 模型上下文上限 | 200,000 tokens | GLM-5.2 FP8 的硬性限制 |
| 实际请求总量 | 204,062 tokens | 超出 2,062 tokens（约 1%） |
| Input messages | 172,062 tokens | 来自历史对话+工具输出 |
| Completion 预留 | 32,000 tokens | 模型生成的最大输出空间 |
| 超出比例 | 1.03% | 刚好越过阈值，非失控性膨胀 |

---

## 三、根因分析

### 3.1 上下文累积来源

本次评估任务调用了 3 个并行后台 Agent（2 explore + 1 librarian），产生了大量工具输出：

| 来源类型 | 估算 token 占用 | 说明 |
|----------|---------------|------|
| 元宝 4 轮对话 webfetch | ~15K | 4 次 webfetch 抓取的对话全文 |
| case-local-rag-knowledge.md | ~10K | 510 行案例文档完整内容 |
| 项目结构 glob + Read | ~5K | attck-rag 目录树 + 关键文件读取 |
| explore Python 审计输出 | ~30K | 7m32s 审计，含代码引用和落地矩阵 |
| explore Skill 审计输出 | ~25K | 5m44s 审计，含设计质量评分 |
| librarian Zvec 验证输出 | ~20K | 源码级 API 验证 + FTS tokenizer 分析 |
| deep-research skill 加载 | ~10K | skill 内容注入 |
| 历史对话+todo+compress | ~55K | 多轮交互累积 |
| **合计估算** | **~170K** | 与报错信息中的 172,062 一致 |

### 3.2 直接触发点

在三个后台任务全部完成后，尝试一次性汇总所有结果并输出最终 ADR 报告时触发。这是典型的"汇总阶段上下文峰值"——所有并行任务的输出需要同时存在于上下文中才能综合分析。

### 3.3 深层原因

1. **并行 Agent 输出未及时压缩**：3 个后台任务的结果在收集后直接进入主上下文，未在收集过程中分批压缩
2. **评估任务天然上下文密集**：技术决策需要同时持有多个候选方案的事实材料，无法通过简单裁剪减少
3. **deep-research skill 注入开销**：加载的 skill 内容本身占用约 10K tokens，在评估尾声成为固定开销

---

## 四、影响评估

### 4.1 直接影响

- **任务中断**：单次推理调用失败，需要触发恢复机制
- **延迟**：从触发错误到恢复输出，额外耗时约 2-3 分钟（含压缩+重新组织）

### 4.2 未影响的部分

- ✅ **评估结论完整性**：所有后台任务结果已收集，未丢失数据
- ✅ **最终报告质量**：通过压缩策略恢复后，报告完整输出
- ✅ **后续文件写入**：`tech-decision-zvec-evaluation.md` 成功写入

### 4.3 隐性代价

- 压缩操作将原始工具输出转化为摘要，**部分细节粒度损失**（如 explore 输出中的代码行号引用被摘要化）
- 但关键决策所需的事实材料全部保留在摘要中

---

## 五、缓解措施

### 5.1 已采用：compress 工具

Sisyphus 的 `compress` 工具是上下文管理的核心手段。本事件中，通过将 3 个后台任务的原始输出压缩为结构化摘要，释放了约 60-80K tokens 的空间，使最终 ADR 报告得以完整输出。

**压缩策略的实际效果**：

| 压缩前 | 压缩后 | 释放 |
|--------|--------|------|
| ~75K（3 个 agent 原始输出） | ~15K（结构化摘要） | ~60K |

**保留的关键信息**：
- 5 大设计点落地矩阵（完整保留）
- 8 处差异清单（完整保留）
- Zvec API 验证结论（完整保留）
- sqlite-vec 迁移触点（完整保留）
- 评分依据（完整保留）

**损失的细节**：
- explore 输出中的逐行代码引用（摘要化为"文件名+行数"）
- librarian 输出中的部分源码片段（摘要化为"API 签名+行为结论"）

### 5.2 改进建议

| 改进项 | 优先级 | 说明 |
|--------|--------|------|
| 后台任务结果分批压缩 | P1 | 每收集 1-2 个后台结果就压缩一次，避免汇总阶段峰值 |
| 评估任务预算监控 | P2 | 在 todo 中标注每个阶段的预期 token 占用，接近 80% 时主动压缩 |
| skill 加载延迟 | P3 | deep-research skill 在 Phase 3 才真正需要，可延迟到整合阶段再加载 |
| 子 Agent 输出截断 | P3 | 在 explore/librarian 的 prompt 中要求"输出不超过 N 行"，从源头控制 |

---

## 六、教学价值

本事件对书籍项目有三重教学价值：

### 6.1 上下文工程（Context Engineering）的实战案例

书籍第 6 章讨论上下文工程，本事件是一个具体的"上下文超限"案例。展示了：
- 上下文不是免费资源，每一次工具调用都有累积成本
- 并行 Agent 的输出汇总阶段是上下文压力峰值点
- 压缩策略是实用的缓解手段，但有信息损失代价

### 6.2 Agent 编排的隐性成本

3 个并行后台 Agent 各自产出了高质量分析，但汇总这些分析需要将它们同时加载到上下文中。这是"编排成本"的一种具体表现——**Agent 数量越多、输出越详尽，汇总阶段的上下文压力越大**。

这与书籍第 4 章工作流设计中"并行度 vs 上下文预算"的权衡主题直接相关。

### 6.3 压缩策略的实战验证

本事件中 `compress` 工具成功将 ~75K 原始输出压缩为 ~15K 摘要，**保留了所有决策所需的关键事实**，仅损失了部分细节粒度。这验证了压缩策略作为上下文管理手段的有效性。

---

## 七、后续行动

| # | 行动项 | 负责人 | 状态 |
|---|--------|--------|------|
| 1 | 将本事件作为书籍第 6 章上下文工程章节的案例素材 | 作者 | 待评估 |
| 2 | 在 attck-rag AGENTS.md 中增加"多 Agent 评估任务的上下文预算建议" | Sisyphus | 待执行 |
| 3 | 优化 Sisyphus 的后台任务收集流程，支持分批压缩 | 平台 | 待评估 |

---

## 八、参考

- **关联报告**：`docs/tech-decision-zvec-evaluation.md`（本事件所在的评估任务最终产出）
- **书籍相关章节**：第 6 章高级话题 / 上下文工程 / 上下文压缩策略
- **工具文档**：Sisyphus `compress` 工具——"transforms conversation content into dense, high-fidelity summaries"
- **模型规格**：GLM-5.2 FP8，上下文窗口 200,000 tokens，由智谱 AI 提供
