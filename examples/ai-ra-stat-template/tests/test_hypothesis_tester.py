"""测试 hypothesis_tester.py 模块。"""

import numpy as np
import pandas as pd
import pytest
from src.hypothesis_tester import HypothesisTester, compute_prompt_hash


@pytest.fixture
def tester():
    return HypothesisTester({"significance_level": 0.05, "normality_threshold": 50})


def test_normality_small_sample(tester):
    """小样本应使用 Shapiro-Wilk。"""
    data = np.random.normal(0, 1, 30)
    result = tester.check_normality(data, "test_var")
    assert result.method_used == "Shapiro-Wilk"
    assert result.sample_size == 30


def test_normality_large_sample(tester):
    """大样本应使用 D'Agostino-Pearson。"""
    data = np.random.normal(0, 1, 100)
    result = tester.check_normality(data, "test_var")
    assert result.method_used == "D'Agostino-Pearson"
    assert result.sample_size == 100


def test_normality_insufficient_data(tester):
    """样本量不足应抛出异常。"""
    data = np.array([1.0, 2.0])
    with pytest.raises(ValueError, match="样本量不足"):
        tester.check_normality(data, "test_var")


def test_homoscedasticity(tester):
    """方差齐性检验应正常工作。"""
    g1 = np.random.normal(0, 1, 50)
    g2 = np.random.normal(0, 1, 50)
    result = tester.check_homoscedasticity(g1, g2, group_names=["g1", "g2"])
    assert result.test_name == "homoscedasticity_g1_vs_g2"
    assert 0 <= result.p_value <= 1


def test_independent_t_test(tester):
    """t 检验应自动选择方法并计算 Cohen's d。"""
    g1 = np.random.normal(0.5, 1, 30)
    g2 = np.random.normal(0, 1, 30)
    result = tester.independent_t_test(g1, g2, "remote", "onsite")
    assert result.effect_size_name == "Cohen's d"
    assert result.sample_size == 60


def test_correlation_pearson(tester):
    """正态数据应使用 Pearson 相关。"""
    x = np.random.normal(0, 1, 100)
    y = x * 0.5 + np.random.normal(0, 0.5, 100)
    result = tester.correlation(x, y, "x", "y")
    assert result.method_used == "pearson"


def test_log_step(tester):
    """日志记录应正常工作。"""
    tester.log_step("test_step", {"key": "value"}, "planned")
    assert len(tester._log_entries) == 1
    assert tester._log_entries[0]["step"] == "test_step"
    assert tester._log_entries[0]["analysis_type"] == "planned"


def test_compute_prompt_hash():
    """Prompt hash 应返回固定长度的十六进制字符串。"""
    h = compute_prompt_hash("test prompt")
    assert len(h) == 12
    assert all(c in "0123456789abcdef" for c in h)
