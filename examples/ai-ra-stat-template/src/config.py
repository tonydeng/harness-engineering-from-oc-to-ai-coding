"""配置管理模块 — 安全版本。

使用 ast 提取变量名，避免 exec_module 副作用。
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ProjectConfig:
    """项目配置，从 config.yaml 安全加载。"""

    # 数据路径
    data_dir: str = "data"
    output_dir: str = "output"
    raw_data: str = "survey_results.csv"

    # 分析参数
    random_seed: int = 42
    significance_level: float = 0.05
    missing_threshold: float = 0.3  # 缺失值 > 30% 时排除

    # 正态性检验
    normality_threshold: int = 50  # n >= 50 时使用 D'Agostino-Pearson

    # 输出格式
    decimal_places: int = 3
    figure_dpi: int = 300

    # 分组变量（用于描述统计和图表，避免硬编码列名）
    group_col: str = "department"

    # 元数据
    analysis_log: str = "analysis_log.jsonl"
    prereg_file: str = "prereg.md"


def load_config(config_path: str | Path = "config.yaml") -> ProjectConfig:
    """从 YAML 文件安全加载配置。

    使用 ast 提取变量名，不执行任意代码。
    如果配置文件不存在，返回默认配置。
    """
    config_path = Path(config_path)
    if not config_path.exists():
        return ProjectConfig()

    # 安全解析 YAML（仅提取简单赋值）
    import yaml

    with open(config_path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if not isinstance(raw, dict):
        return ProjectConfig()

    # 用 dataclass 字段过滤，忽略未知字段
    valid_fields = {f.name for f in ProjectConfig.__dataclass_fields__.values()}
    filtered = {k: v for k, v in raw.items() if k in valid_fields}
    return ProjectConfig(**filtered)


def extract_config_keys(config_path: str | Path) -> list[str]:
    """使用 ast 从 Python 配置文件中提取变量名（不执行代码）。

    这是一个安全的替代方案，用于检查配置文件中定义了哪些键。
    """
    config_path = Path(config_path)
    if not config_path.exists():
        return []

    try:
        tree = ast.parse(config_path.read_text(encoding="utf-8"))
    except SyntaxError:
        return []

    keys = []
    for node in ast.walk(tree):
        # 提取简单赋值的变量名
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    keys.append(target.id)
        # 提取 dataclass 字段
        if isinstance(node, ast.AnnAssign) and isinstance(target, ast.Name):
            keys.append(node.target.id)

    return keys


# 默认配置实例
DEFAULT_CONFIG = ProjectConfig()
