"""统计功效分析模块。

提供事后功效分析和样本量估算。
"""

from __future__ import annotations

import numpy as np
from scipy import stats


def compute_cohens_d(group1: np.ndarray, group2: np.ndarray) -> float:
    """计算 Cohen's d 效应量。"""
    n1, n2 = len(group1), len(group2)
    var1, var2 = np.var(group1, ddof=1), np.var(group2, ddof=1)
    pooled_std = np.sqrt(((n1 - 1) * var1 + (n2 - 1) * var2) / (n1 + n2 - 2))
    if pooled_std == 0:
        return 0.0
    return (np.mean(group1) - np.mean(group2)) / pooled_std


def compute_partial_eta_squared(ss_between: float, ss_within: float) -> float:
    """计算偏 eta 方（η²p）。"""
    if ss_between + ss_within == 0:
        return 0.0
    return ss_between / (ss_between + ss_within)


def post_hoc_power_ttest(
    effect_size: float,
    n1: int,
    n2: int,
    alpha: float = 0.05,
) -> float:
    """事后功效分析（独立样本 t 检验）。"""
    # 合并样本量
    n_total = n1 + n2
    # 非中心参数
    ncp = effect_size * np.sqrt(n1 * n2 / n_total)
    # 自由度
    df = n_total - 2
    # 临界值
    t_crit = stats.t.ppf(1 - alpha / 2, df)
    # 功效 = 1 - P(第二类错误) = 1 - P(|T| < t_crit | H1)
    power = 1 - stats.nct.cdf(t_crit, df, ncp) + stats.nct.cdf(-t_crit, df, ncp)
    return float(power)


def required_sample_size(
    effect_size: float,
    alpha: float = 0.05,
    power: float = 0.8,
) -> int:
    """估算达到指定功效所需的每组样本量。"""
    # 近似公式（基于正态近似）
    z_alpha = stats.norm.ppf(1 - alpha / 2)
    z_beta = stats.norm.ppf(power)
    n = 2 * ((z_alpha + z_beta) / effect_size) ** 2
    return int(np.ceil(n))
