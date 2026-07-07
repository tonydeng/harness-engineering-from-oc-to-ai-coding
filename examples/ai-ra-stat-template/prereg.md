---
title: "远程办公效率研究 — 预注册分析计划"
authors: ["研究团队"]
registration_date: "2025-01-15"
hypotheses:
  - id: H1
    description: "远程办公组的 productivity 显著高于现场办公组"
    method: "独立样本 t 检验（或 Welch t / Mann-Whitney U，取决于假设验证）"
    iv: "remote"
    dv: "productivity"
  - id: H2
    description: "工作满意度对生产力有显著正向预测作用"
    method: "多元线性回归"
    iv: "satisfaction, experience, flexibility"
    dv: "productivity"
  - id: H3
    description: "flexibility 调节 satisfaction 对 productivity 的影响"
    method: "分层回归 + 交互项"
    iv: "satisfaction × flexibility"
    dv: "productivity"
exclusions:
  - "缺失值 > 30% 的样本排除"
  - "IQR 方法检测到的异常值排除"
variables:
  continuous: ["productivity", "satisfaction", "experience", "flexibility", "autonomy"]
  categorical: ["department", "remote"]
  scale: ["satisfaction_items", "productivity_items"]
analysis_plan:
  h1:
    type: "t-test"
    variables: ["productivity", "remote"]
    assumptions: ["normality", "homoscedasticity"]
  h2:
    type: "regression"
    dependent: "productivity"
    independents: ["experience", "satisfaction", "flexibility"]
  h3:
    type: "moderation"
    dependent: "productivity"
    moderator: "autonomy"
    independents: ["satisfaction"]
analysis_log: "analysis_log.jsonl"
---

# 预注册分析计划

## 研究问题

远程办公是否影响员工生产力？工作满意度和灵活性在其中扮演什么角色？

## 假设

### H1: 远程办公与生产力

**假设**：远程办公组的 productivity 显著高于现场办公组。

**分析方法**：
1. 检验正态性（n ≥ 50 时使用 D'Agostino-Pearson）
2. 检验方差齐性（Levene 检验）
3. 根据假设验证结果选择 Student t / Welch t / Mann-Whitney U
4. 计算 Cohen's d 效应量

### H2: 满意度预测生产力

**假设**：工作满意度对生产力有显著正向预测作用。

**分析方法**：
1. 多元线性回归：productivity ~ satisfaction + experience + flexibility
2. 检查 VIF（共线性诊断）
3. 残差诊断（正态性、同方差性）
4. 报告标准化和非标准化系数

### H3: 灵活性的调节效应

**假设**：flexibility 调节 satisfaction 对 productivity 的影响。

**分析方法**：
1. 中心化处理（减去均值）
2. 分层回归：第一步放主效应，第二步加交互项
3. 检查交互项的 ΔR² 和显著性
4. 简单斜率图（flexibility 高/低各一条线）

## 数据排除标准

- 缺失值 > 30% 的样本排除
- IQR 方法检测到的异常值排除

## 分析透明度

- 所有分析步骤记录到 `analysis_log.jsonl`
- 预注册之外的分析标记为 "exploratory"
- 禁止"直到显著"的迭代方法选择

## 预注册 vs 实际分析差异追踪

本文件的 YAML front matter 定义了预注册的分析计划。
`src/prereg_audit.py` 中的 `audit()` 函数会读取 YAML 并与实际分析日志做 set diff，
生成差异报告。

```python
# 使用示例
from src.prereg_audit import audit
diff = audit("prereg.md", "analysis_log.jsonl")
print(diff)  # 返回预注册但未执行的分析、以及未预注册但执行的分析
```
