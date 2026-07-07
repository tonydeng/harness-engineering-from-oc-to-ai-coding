# 图表视觉规范

## 配色方案

- 主色：viridis（色盲友好）
- 备选：colorblind 调色板
- 禁止使用：jet、rainbow 等非色盲友好色板

## 字体规范

- 轴标签：10pt，Arial 或 Helvetica
- 刻度标签：8pt
- 标题：12pt，加粗
- 图例：8pt，放在图表内部右上角

## 尺寸规范

- 单栏图表：3.5 × 2.5 英寸
- 双栏图表：7 × 4 英寸
- DPI：300（印刷质量）

## 标注规范

- 显著性标注：*p < .05, **p < .01, ***p < .001
- 误差线：95% 置信区间
- 均值标注：圆点 + 数值

## 代码示例

```python:examples/ai-ra-stat-template/scripts/plot_example.py
import matplotlib.pyplot as plt
import seaborn as sns

# 配置
plt.rcParams["font.size"] = 10
sns.set_palette("viridis")

fig, ax = plt.subplots(figsize=(6, 4))
# ... 绑图代码
fig.savefig("output/figure.png", dpi=300, bbox_inches="tight")
```
