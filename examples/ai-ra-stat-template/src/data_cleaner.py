"""数据清洗模块。

处理缺失值、异常值和数据验证。
"""

from __future__ import annotations

import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import Any


@dataclass
class CleaningReport:
    """数据清洗报告。"""

    original_shape: tuple[int, int]
    final_shape: tuple[int, int]
    missing_by_column: dict[str, float]
    outliers_removed: int
    rows_excluded_missing: int
    rows_excluded_outliers: int

    def summary(self) -> str:
        return (
            f"原始数据: {self.original_shape[0]} 行 × {self.original_shape[1]} 列\n"
            f"清洗后: {self.final_shape[0]} 行 × {self.final_shape[1]} 列\n"
            f"因缺失值排除: {self.rows_excluded_missing} 行\n"
            f"因异常值排除: {self.rows_excluded_outliers} 行"
        )


@dataclass
class CleaningResult:
    """clean_survey_data 的返回结构（P2-6：替代原本的 tuple）。

    Attributes:
        data: 清洗后的 DataFrame。
        report: 清洗过程报告（原始/最终 shape、排除行数等）。
    """

    data: pd.DataFrame
    report: CleaningReport


def missing_value_report(df: pd.DataFrame) -> dict[str, float]:
    """生成缺失值报告（按列统计缺失率）。"""
    return {
        col: round(df[col].isna().mean(), 4)
        for col in df.columns
        if df[col].isna().any()
    }


def detect_outliers_iqr(
    series: pd.Series,
    factor: float = 1.5,
) -> pd.Series:
    """用 IQR 方法检测异常值，返回布尔 mask。"""
    q1 = series.quantile(0.25)
    q3 = series.quantile(0.75)
    iqr = q3 - q1
    lower = q1 - factor * iqr
    upper = q3 + factor * iqr
    return (series < lower) | (series > upper)


def validate_scale_items(
    df: pd.DataFrame,
    items: list[str],
    expected_range: tuple[int, int] = (1, 5),
) -> pd.DataFrame:
    """验证量表变量逻辑一致性。

    检查值是否在预期范围内，标记不一致的行。
    """
    mask = pd.Series(True, index=df.index)
    for item in items:
        if item in df.columns:
            in_range = df[item].between(expected_range[0], expected_range[1])
            mask &= in_range | df[item].isna()
    return df[mask]


def clean_survey_data(
    df: pd.DataFrame,
    missing_threshold: float = 0.3,
    scale_items: list[str] | None = None,
    continuous_cols: list[str] | None = None,
) -> CleaningResult:
    """完整清洗流程。

    1. 排除缺失值过高的行
    2. 量表一致性验证
    3. IQR 异常值检测
    4. 生成清洗报告

    Returns:
        CleaningResult：包含清洗后数据 (data) 和清洗报告 (report) 的 dataclass。
    """
    original_shape = df.shape
    missing_report = missing_value_report(df)

    # 排除缺失值过高的列（> threshold）
    cols_to_drop = [
        col for col, rate in missing_report.items()
        if rate > missing_threshold
    ]
    df = df.drop(columns=cols_to_drop, errors="ignore")

    # 排除缺失值过多的行
    max_missing = int(len(df.columns) * 0.5)
    rows_before = len(df)
    df = df.dropna(thresh=max_missing)
    rows_excluded_missing = rows_before - len(df)

    # 量表一致性验证
    if scale_items:
        df = validate_scale_items(df, scale_items)

    # IQR 异常值检测
    rows_excluded_outliers = 0
    if continuous_cols:
        outlier_mask = pd.Series(False, index=df.index)
        for col in continuous_cols:
            if col in df.columns:
                outlier_mask |= detect_outliers_iqr(df[col])
        rows_excluded_outliers = outlier_mask.sum()
        df = df[~outlier_mask]

    report = CleaningReport(
        original_shape=original_shape,
        final_shape=df.shape,
        missing_by_column=missing_report,
        outliers_removed=rows_excluded_outliers,
        rows_excluded_missing=rows_excluded_missing,
        rows_excluded_outliers=rows_excluded_outliers,
    )

    return CleaningResult(data=df.reset_index(drop=True), report=report)
