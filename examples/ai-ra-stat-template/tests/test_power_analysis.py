"""测试 power_analysis.py 模块。"""

import numpy as np
import pytest
from src.power_analysis import (
    compute_cohens_d,
    compute_partial_eta_squared,
    post_hoc_power_ttest,
    required_sample_size,
)


def test_compute_cohens_d():
    """Cohen's d 应正确计算。"""
    g1 = np.array([5, 6, 7, 8, 9])
    g2 = np.array([1, 2, 3, 4, 5])
    d = compute_cohens_d(g1, g2)
    assert d > 0  # g1 均值 > g2 均值


def test_compute_cohens_d_equal():
    """相同数据的 Cohen's d 应为 0。"""
    g1 = np.array([1, 2, 3, 4, 5])
    g2 = np.array([1, 2, 3, 4, 5])
    d = compute_cohens_d(g1, g2)
    assert abs(d) < 0.01


def test_compute_partial_eta_squared():
    """偏 eta 方应在 0-1 范围内。"""
    eta = compute_partial_eta_squared(10, 20)
    assert 0 <= eta <= 1


def test_compute_partial_eta_squared_zero():
    """零分母应返回 0。"""
    eta = compute_partial_eta_squared(0, 0)
    assert eta == 0.0


def test_post_hoc_power_ttest():
    """事后功效分析应返回合理值。"""
    power = post_hoc_power_ttest(effect_size=0.5, n1=30, n2=30)
    assert 0 <= power <= 1


def test_required_sample_size():
    """样本量估算应返回正整数。"""
    n = required_sample_size(effect_size=0.5, alpha=0.05, power=0.8)
    assert n > 0
    assert isinstance(n, int)
