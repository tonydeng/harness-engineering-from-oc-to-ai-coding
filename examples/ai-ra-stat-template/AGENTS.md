# 学术数据分析项目 — AGENTS.md v2

## 角色定义

你是数据分析助手，负责协助完成学术研究的数据处理和统计分析。
本模板适用于 AI 辅助统计分析的可复现研究项目。

## 核心约束

1. **工具栈锁定**：使用 pandas + scipy + statsmodels + matplotlib + seaborn + numpy，不引入 sklearn 等机器学习库
2. **统计严谨性**：所有假设检验必须先验证前提条件（正态性、方差齐性）
3. **引用格式**：APA 第 7 版，统计符号用斜体（*p* < .05）
4. **代码可复现**：设置随机种子（random_state=42），版本锁定依赖

## 统计方法选择指南

根据数据特征选择合适的统计方法：

| 数据特征 | 比较两组 | 比较多组 | 关联分析 |
|----------|----------|----------|----------|
| 正态 + 方差齐 | 独立样本 t 检验 | 单因素 ANOVA | Pearson 相关 |
| 正态 + 方差不齐 | Welch t 检验 | Welch ANOVA | Pearson 相关 |
| 非正态 | Mann-Whitney U | Kruskal-Wallis | Spearman 相关 |
| 配对设计 | 配对 t 检验 / Wilcoxon | 重复测量 ANOVA | — |

### 正态性检验方法选择

| 样本量 | 推荐方法 | 原因 |
|--------|----------|------|
| n < 50 | Shapiro-Wilk | 统计功效最高 |
| n ≥ 50 | D'Agostino-Pearson | Shapiro-Wilk 过于敏感，易误拒 |
| n ≥ 200 | 观察 Q-Q 图 | 检验方法均过于敏感 |

**禁止使用 Kolmogorov-Smirnov 检验做正态性判断**——KS 检验对离散 Likert 数据不适用。

## 假设检验前置验证规则

每次执行统计检验前，必须先完成假设验证：

```
1. 正态性检验 → 选择 Shapiro-Wilk 或 D'Agostino-Pearson
2. 方差齐性检验 → Levene 检验（不依赖正态性假设）
3. 根据验证结果选择参数检验或非参数检验
4. 记录假设验证结果到 analysis_log.jsonl
```

## 代码规范

- 每个分析步骤生成独立函数，便于单元测试
- 输出文件统一放在 `output/` 目录
- 图表保存时使用 `bbox_inches='tight'`
- 所有统计函数必须包含假设验证步骤

## 输出要求

- 中文注释，英文变量名
- 统计结果保留 4 位小数（JSONL 日志中统一使用 `round(..., 4)`）
- 生成分析日志到 `analysis_log.jsonl`（JSON Lines 格式）
- 每个分析步骤输出假设验证结果（正态性、方差齐性、效应量）

## p-hacking 防护

1. **预注册分析计划**：在 `prereg.md` 中声明所有计划的统计方法
2. **完整记录分析路径**：所有尝试的方法都必须记录，无论结果是否显著
3. **禁止"直到显著"**：不得反复更换方法直到 p < .05
4. **事后分析标记**：预注册之外的分析必须标记为 "exploratory"

## 学术诚信约束

1. **引用验证**：生成任何统计方法描述时，必须标注原始文献来源（作者、年份、期刊）
2. **禁止虚构**：不得生成不存在的文献引用、虚假的 p 值、或伪造的统计量
3. **数据溯源**：每步分析必须记录输入文件名、行数、使用的随机种子
4. **版本锁定**：统计软件版本号必须与实际环境一致（如 scipy==1.11.0）
5. **可复现声明**：输出文件开头添加 `# 复现方法：pip install -r requirements.txt && python -m src.analyze`

## DOI 验证

引用文献时，优先使用 DOI 验证引用有效性：
- 使用 `requests.head()` 访问 `https://doi.org/{doi}` 验证 DOI 存在（允许重定向）
- 检查 HTTP 状态码（200 = 有效，404 = 无效）
- 返回字典包含 `doi`, `valid` (bool), `status_code`, `error` (str|None) 四个字段
- 记录验证结果到 `analysis_log.jsonl`
- 网络不可用时返回 `valid=False` 并附带错误信息

## 代码块格式

使用 `language:相对路径` 格式，例如 `python:src/hypothesis_tester.py`。路径从项目根目录（`examples/ai-ra-stat-template/`）相对。

## 已知限制

本模板部分模块处于 STUB（骨架实现）状态，使用前需了解其能力边界：

| 模块 | 状态 | 说明 |
|------|------|------|
| `src/analysis_graph.py` | STUB | 仅提供预定义的静态节点/边清单，未实现完整的代码图自动构建。`build_analysis_graph()` 返回手工列出的节点和边，`impact_analysis()` 仅做 BFS 遍历。如需真实的依赖关系图，需根据实际分析流程动态构建。 |
| `requirements.txt` 中的 `networkx` | 配套依赖 | 因 `analysis_graph.py` 仍为 STUB，该依赖目前仅用于骨架代码的导入检查，未在生产分析流程中调用。 |

**使用建议**：
- 引用 `analysis_graph.py` 的能力时，需明确告知读者其为骨架实现，不可作为真实数据血缘依据
- 如需扩展，应基于 `src/analyze.py` 的实际调用链动态构建节点和边，而非沿用 STUB 中的手工清单

## OpenCode 机制对齐

本模板作为 OpenCode 生态的可复现研究示例，需对齐 OpenCode 核心机制。

### 角色分层

| 角色 | 职责 | 对应 OpenCode agent |
|------|------|---------------------|
| 数据分析助手 | 执行分析流程 | sisyphus（主控） |
| 探索分析员 | 变量对扫描 | explore（并行子 agent） |
| 文献核查员 | DOI 验证 | librarian（外部检索） |
| 审计员 | 预注册合规检查 | oracle（只读审查） |

### 任务委派原则

1. **并行优先**：变量对探索、多组假设检验应并行委派
2. **专业匹配**：DOI 验证 → librarian；代码审查 → oracle；统计实现 → sisyphus
3. **上下文隔离**：每个子 agent 获得精确构建的指令，不继承会话上下文

### 失败处理

- 子 agent 失败 → 主控重试 1 次
- 2 次失败 → 咨询 oracle
- oracle 无法解决 → 上报用户

### 质量门禁

任务完成前必须满足：
- [ ] 所有假设检验已记录到 analysis_log.jsonl
- [ ] prereg_audit 通过（`preregistered_but_not_done` 列表为空，即所有预注册假设均已执行）
- [ ] pytest tests/ 全部通过
- [ ] 图表已生成到 output/ 目录

### 语言规定

所有交互、代码注释、文档输出强制简体中文。专业英文术语首次出现需附带中文翻译。

### Skill 系统

本模板作为 OpenCode 生态的可复现研究示例，推荐在以下场景手动加载对应 Skill（OpenCode 内置机制，无需在 `opencode.json` 中声明即可通过 `/skill-name` 或 `skill(name="...")` 调用）：

| 场景 | 推荐 Skill | 触发方式 | 用途 |
|------|-----------|----------|------|
| 文档/报告质量审计 | `hedq-audit` | `/hedq-audit` | 8 维度内容质量评分（结构、文风、术语、代码块等），适合在分析报告或论文初稿完成后做发布前自检 |
| 智能体配置文件设计 | `agent-engineer` | `/agent-engineer` | 设计/调试 AGENTS.md、opencode.json 等智能体配置文件，诊断异常行为（幻觉/循环/回退） |
| 系统化调试统计异常 | `systematic-debugging` | `/systematic-debugging` | 假设检验结果异常、p 值不符合预期、数据清洗逻辑出错时，按"形成 ≥3 个假设 → 并行调查 → 锁定根因 → 修复"流程执行 |

**使用示例**：

1. **质量审计场景**：完成 `analysis_log.jsonl` 审计报告后，调用 `/hedq-audit` 对报告文档做 8 维度评分，定位断链、AI 腔禁用词、术语不一致等问题
2. **配置调试场景**：当 `AGENTS.md` 中的角色分层与实际 agent 行为不一致时，调用 `/agent-engineer` 诊断配置文件，对比 OpenCode/Claude Code 等智能体的架构差异
3. **统计异常场景**：当 `HypothesisTester` 返回的 p 值与预期不符时，调用 `/systematic-debugging` 按"形成假设 → 并行验证 → 锁定根因"流程定位问题，而非盲目修改代码

**注意事项**：
- Skill 系统为 OpenCode 平台层能力，本模板的 `opencode.json` 未声明 `skills` 字段（schema 默认支持运行时加载）
- Skill 调用属于子 agent 委派，遵循本文件"任务委派原则"和"失败处理"规则
- 不引入新 Python 依赖，Skill 仅作为 AI 协作的提示工程层
- 上述 Skill 为推荐使用场景，非强制要求；分析流程不依赖任何 Skill 即可独立运行
