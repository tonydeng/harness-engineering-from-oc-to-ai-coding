# AI 辅助学术统计分析模板

> 可复现的 AI 辅助统计分析项目模板，集成假设检验、p-hacking 防护和分析日志追踪。

## 适用场景

- 学术研究数据分析（问卷调查、实验数据）
- 需要可复现分析流程的研究项目
- 希望使用 AI 辅助但保持统计严谨性的团队

## 目录结构

```
ai-ra-stat-template/
├── AGENTS.md              # OpenCode 智能体配置
├── pyproject.toml         # 项目配置和依赖
├── requirements.txt       # 依赖清单
├── Makefile              # 构建自动化
├── prereg.md             # 预注册分析计划
├── config.yaml           # 运行配置（覆盖默认值）
├── style_guide.md        # 图表视觉规范
├── opencode.json         # OpenCode 配置
├── src/
│   ├── __init__.py       # 包初始化
│   ├── config.py         # 配置管理（安全版本）
│   ├── hypothesis_tester.py  # 假设检验封装
│   ├── data_cleaner.py   # 数据清洗
│   ├── power_analysis.py # 功效分析
│   ├── analyze.py        # 主分析入口
│   ├── prereg_audit.py   # 预注册审计
│   └── analysis_graph.py # 分析流程图谱（STUB - 骨架实现，未来扩展）
├── tests/                # 单元测试（7 文件，覆盖率 60%+）
│   ├── test_config.py
│   ├── test_hypothesis_tester.py
│   ├── test_data_cleaner.py
│   ├── test_power_analysis.py
│   ├── test_prereg_audit.py
│   ├── test_analyze.py
│   └── test_scripts.py
├── scripts/
│   ├── run.py                    # 跨平台任务运行器（Windows 友好）
│   ├── generate_sample_data.py   # 合成数据生成器
│   ├── download_data.py          # 互联网数据下载
│   ├── explore.py                # 探索性分析
│   └── audit_smart.py            # 智能审计
├── data/                 # 数据目录（不提交）
│   └── survey_results.csv       # 样例数据（合成）
└── output/               # 分析输出（不提交）
```

## 数据流

```mermaid
flowchart TB
    A["📄 config.yaml"] --> B["🐍 src/config.py<br>load_config()"]
    
    subgraph Data["数据获取"]
        C1["⚙️ scripts/generate_sample_data.py<br>合成 500 行调查数据"] -->|"python generate_sample_data.py"| D["📊 data/survey_results.csv"]
        C2["🌐 scripts/download_data.py<br>Kaggle / 备用 URL"] -->|"python download_data.py"| D
    end

    D --> E["🐍 src/analyze.py :: main()"]
    B --> E

    subgraph Pipeline["分析管线"]
        F["1. load_data()<br>读取 CSV"] --> G["2. clean_survey_data()<br>缺失值 + IQR 异常值"]
        G --> H["3. run_descriptive_stats()<br>按 remote 分组描述统计"]
        H --> I["4. run_t_test_analysis()<br>H1: 远程 vs 办公效率"]
        I --> J["5. run_regression_analysis()<br>H2: 效率预测模型 (OLS)"]
        J --> K["6. run_moderation_analysis()<br>H3: 分层回归 + 交互项"]
        K --> L["7. generate_figures()<br>柱状图 + 箱线图 (300DPI)"]
        L --> M["8. write_analysis_log()<br>analysis_log.jsonl"]
    end

    E --> Pipeline
    
    L --> M["🔍 scripts/audit_smart.py<br>检测 p-hacking 模式"]
    L --> N["🐍 src/prereg_audit.py :: audit()<br>预注册 vs 实际分析对比"]
    M --> O["📋 审计报告"]
    N --> O
    
    style A fill:#FF9F43,color:#000
    style C1 fill:#50C878,color:#000
    style C2 fill:#50C878,color:#000
    style D fill:#A66CFF,color:#fff
    style E fill:#4A90D9,color:#fff
    style Pipeline fill:#f0f0f0,color:#000
    style M fill:#FF9F43,color:#000
    style N fill:#FF9F43,color:#000
```

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 运行测试

| 平台 | 命令 |
|------|------|
| Linux / macOS | `make test` |
| Windows | `python scripts/run.py test` |
| 跨平台通用 | `python -m pytest tests/ -v --tb=short` |

其他常用命令（跨平台通用）：

```bash
# 运行测试（含覆盖率）
python -m pytest tests/ -v --tb=short --cov=src --cov-report=term-missing

# 代码检查
python -m ruff check src/ tests/

# 清理临时文件
python scripts/run.py clean

# 查看所有可用命令
python scripts/run.py
```

### 运行分析

```bash
# 1. 生成样例数据
python scripts/generate_sample_data.py

# 2. 运行分析
python -m src.analyze

# 3. 检查分析日志（Windows 用 type）
type analysis_log.jsonl

# 4. 审计预注册一致性
python scripts/audit_smart.py
```

## 核心特性

### 假设检验封装

`HypothesisTester` 自动验证前提条件，选择合适的检验方法：

```python
from src.hypothesis_tester import HypothesisTester

tester = HypothesisTester()
result = tester.independent_t_test(group1, group2, "remote", "onsite")
# 自动验证正态性、方差齐性，选择 Student t 或 Welch t
```

### p-hacking 防护

1. **预注册**：在 `prereg.md` 中声明所有计划的分析
2. **完整记录**：所有尝试的方法都记录到 `analysis_log.jsonl`
3. **审计追踪**：`prereg_audit.py` 检测预注册与实际分析的差异

### 分析日志（JSONL 格式）

每步分析自动记录：

```json
{"step": "normality_check", "method": "D'Agostino-Pearson", "n": 100, "p_value": 0.234, "normal": true}
{"step": "t_test", "method": "Welch t", "cohens_d": 0.45, "p_value": 0.003, "significant": true}
```

## 设计决策

| 决策 | 选择 | 原因 |
|------|------|------|
| 正态性检验（n≥50） | D'Agostino-Pearson | KS 不适用于离散 Likert 数据 |
| 配置加载（`load_config`） | YAML `safe_load` + dataclass 字段过滤 | 单一路径加载，文件缺失返回默认值，未知字段自动忽略，避免执行任意代码 |
| 配置键提取（`extract_config_keys`） | `ast` 解析 Python 配置文件 | 仅提取变量名不执行代码，用于检查 Python 配置文件定义了哪些键（与 `load_config` 的 YAML 加载流程独立） |
| 调节效应分析（H3） | 分层回归 + 交互项 | 中心化后分两步：主效应 → 加交互项，检查 ΔR² |
| 分析日志 | JSONL 格式 | 追加写入，流式解析 |
| 依赖管理 | pyproject.toml + requirements.txt | 兼容性和可复现性 |
| 数据生成 | 合成数据（joint normal） | 避免真实数据隐私问题，可控的效应量 |
| 数据下载 | kagglehub + 备用 URL | 优先官方 API，失败自动降级 |

### `load_config()` 行为说明

`src/config.py` 中的 `load_config(config_path="config.yaml")` 实际行为：

1. **单一路径加载**：仅检查传入的 `config_path`（默认 `config.yaml`），不搜索多个备选路径
2. **文件缺失回退**：若文件不存在，直接返回默认的 `ProjectConfig()` 实例（所有字段使用 dataclass 默认值）
3. **YAML 安全解析**：使用 `yaml.safe_load()` 读取，不执行任意代码
4. **字段过滤**：仅保留 `ProjectConfig` dataclass 中定义的字段，未知键自动忽略
5. **类型不强制**：传入的字段值类型由 YAML 决定，不做严格类型校验

> 注：`extract_config_keys()` 是独立的工具函数，使用 `ast` 模块从 **Python 配置文件**（如 `src/config.py`）中提取变量名（不执行代码），与 `load_config()` 的 YAML 加载流程相互独立。两者处理不同格式的文件，不可互换。

## 相关章节

- → [案例：学术数据分析辅助](../../src/07-case-studies/case-research-data-analysis.md)
- → [Skill 开发](../../src/05-skills/)（自定义数据分析 Skill）
- → [环境搭建](../../src/03-setup/)（Python 环境配置）
