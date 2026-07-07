"""测试 data_cleaner.py 模块。"""

import numpy as np
import pandas as pd
import pytest
from src.data_cleaner import (
    CleaningResult,
    missing_value_report,
    detect_outliers_iqr,
    validate_scale_items,
    clean_survey_data,
)


def test_missing_value_report():
    """缺失值报告应正确计算缺失率。"""
    df = pd.DataFrame({
        "a": [1, 2, np.nan, 4],
        "b": [1, 2, 3, 4],
    })
    report = missing_value_report(df)
    assert "a" in report
    assert "b" not in report
    assert report["a"] == 0.25


def test_detect_outliers_iqr():
    """IQR 异常值检测应正确标记。"""
    data = pd.Series([1, 2, 3, 4, 5, 100])
    mask = detect_outliers_iqr(data)
    assert mask.iloc[-1] == True  # 100 是异常值
    assert mask.iloc[0] == False  # 1 不是异常值


def test_validate_scale_items():
    """量表验证应排除超出范围的行。"""
    df = pd.DataFrame({
        "item1": [1, 2, 6, 4],  # 6 超出 1-5 范围
        "item2": [1, 2, 3, 4],
    })
    result = validate_scale_items(df, ["item1", "item2"], expected_range=(1, 5))
    assert len(result) == 3  # 排除第 3 行


def test_clean_survey_data():
    """完整清洗流程应正常工作（P2-6：返回 CleaningResult dataclass）。"""
    df = pd.DataFrame({
        "missing_col": [np.nan, np.nan, np.nan, np.nan, 1],
        "continuous": [1, 2, 3, 4, 100],
        "normal": [1, 2, 3, 4, 5],
    })
    result = clean_survey_data(
        df,
        missing_threshold=0.3,
        continuous_cols=["continuous"],
    )
    # 验证返回类型是 CleaningResult dataclass
    assert isinstance(result, CleaningResult)
    assert hasattr(result, "data")
    assert hasattr(result, "report")
    assert isinstance(result.data, pd.DataFrame)
    assert result.report.original_shape[0] == 5
    assert result.report.final_shape[0] <= 5
