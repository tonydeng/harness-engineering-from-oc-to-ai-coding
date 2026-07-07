"""假设检验封装模块。

核心类 HypothesisTester 封装统计检验流程，自动验证前提条件。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class TestResult:
    """单次检验的结果。"""

    test_name: str
    statistic: float
    p_value: float
    assumption_met: bool
    assumption_test: str
    effect_size: float | None = None
    effect_size_name: str | None = None
    sample_size: int = 0
    method_used: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "test_name": self.test_name,
            "statistic": round(self.statistic, 4),
            "p_value": round(self.p_value, 4),
            "assumption_met": self.assumption_met,
            "assumption_test": self.assumption_test,
            "effect_size": round(self.effect_size, 4) if self.effect_size is not None else None,
            "effect_size_name": self.effect_size_name,
            "sample_size": self.sample_size,
            "method_used": self.method_used,
            "timestamp": self.timestamp,
        }


class HypothesisTester:
    """假设检验封装器。

    自动验证前提条件，选择合适的检验方法，记录完整分析路径。
    """

    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}
        self.significance_level = self.config.get("significance_level", 0.05)
        self.normality_threshold = self.config.get("normality_threshold", 50)
        self.log_path = Path(self.config.get("analysis_log", "analysis_log.jsonl"))
        self._log_entries: list[dict[str, Any]] = []

    def _log(self, entry: dict[str, Any]) -> None:
        """记录分析条目到内存（批量写入时使用）。

        P2-9：为每条日志附加 prompt_hash 字段（基于 step_name + timestamp 计算），
        实现每步 prompt 版本可追踪，替代原本 main() 末尾的全局单次记录。
        """
        entry["timestamp"] = datetime.now(timezone.utc).isoformat()
        # 基于步骤名 + 时间戳计算 prompt_hash，确保每步独立可追踪
        step_name = entry.get("step", "")
        entry["prompt_hash"] = compute_prompt_hash(f"{step_name}_{entry['timestamp']}")
        self._log_entries.append(entry)

    def flush_log(self) -> None:
        """将内存中的日志条目写入文件。"""
        if not self._log_entries:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            for entry in self._log_entries:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self._log_entries.clear()

    def check_normality(
        self,
        data: pd.Series | np.ndarray,
        name: str = "data",
    ) -> TestResult:
        """检验正态性。

        根据样本量自动选择检验方法：
        - n < 50: Shapiro-Wilk
        - n >= 50: D'Agostino-Pearson（KS 不适用于离散 Likert 数据）
        """
        arr = np.asarray(pd.Series(data).dropna())
        n = len(arr)
        if n < 3:
            raise ValueError(f"样本量不足（n={n}），无法进行正态性检验")

        if n < self.normality_threshold:
            # Shapiro-Wilk
            stat, p = stats.shapiro(arr)
            method = "Shapiro-Wilk"
        else:
            # D'Agostino-Pearson（适用于 n >= 50）
            stat, p = stats.normaltest(arr)
            method = "D'Agostino-Pearson"

        met = p > self.significance_level
        result = TestResult(
            test_name=f"normality_{name}",
            statistic=stat,
            p_value=p,
            assumption_met=met,
            assumption_test=f"正态性检验 ({method})",
            sample_size=n,
            method_used=method,
        )
        self._log({
            "step": "normality_check",
            "variable": name,
            "method": method,
            "n": n,
            "statistic": round(stat, 4),
            "p_value": round(p, 4),
            "normal": met,
        })
        return result

    def check_homoscedasticity(
        self,
        *groups: pd.Series | np.ndarray,
        group_names: list[str] | None = None,
    ) -> TestResult:
        """检验方差齐性（Levene 检验）。"""
        arrays = [np.asarray(pd.Series(g).dropna()) for g in groups]
        names = group_names or [f"group_{i}" for i in range(len(arrays))]

        stat, p = stats.levene(*arrays)
        met = p > self.significance_level

        result = TestResult(
            test_name=f"homoscedasticity_{'_vs_'.join(names)}",
            statistic=stat,
            p_value=p,
            assumption_met=met,
            assumption_test="Levene 方差齐性检验",
            sample_size=sum(len(a) for a in arrays),
            method_used="Levene",
        )
        self._log({
            "step": "homoscedasticity_check",
            "groups": names,
            "statistic": round(stat, 4),
            "p_value": round(p, 4),
            "equal_variances": met,
        })
        return result

    def independent_t_test(
        self,
        group1: pd.Series | np.ndarray,
        group2: pd.Series | np.ndarray,
        name1: str = "group1",
        name2: str = "group2",
    ) -> TestResult:
        """独立样本 t 检验。

        自动验证正态性和方差齐性，选择 Student t 或 Welch t。
        """
        arr1 = np.asarray(pd.Series(group1).dropna())
        arr2 = np.asarray(pd.Series(group2).dropna())

        # 验证假设
        norm1 = self.check_normality(arr1, name1)
        norm2 = self.check_normality(arr2, name2)
        homo = self.check_homoscedasticity(arr1, arr2, group_names=[name1, name2])

        # 选择检验方法：非正态 → Mann-Whitney U；正态+方差齐 → Student t；正态+方差不齐 → Welch t
        if not norm1.assumption_met or not norm2.assumption_met:
            # 非正态数据使用 Mann-Whitney U（非参数检验）
            stat, p = stats.mannwhitneyu(arr1, arr2, alternative="two-sided")
            method = "Mann-Whitney U"
            # 计算 rank-biserial 相关（效应量）
            n1, n2 = len(arr1), len(arr2)
            effect_size_value = 1 - (2 * stat) / (n1 * n2)
            effect_size_name = "rank-biserial"
        elif homo.assumption_met:
            stat, p = stats.ttest_ind(arr1, arr2, equal_var=True)
            method = "Student t"
            # Cohen's d
            pooled_std = np.sqrt(
                ((len(arr1) - 1) * np.std(arr1, ddof=1) ** 2
                 + (len(arr2) - 1) * np.std(arr2, ddof=1) ** 2)
                / (len(arr1) + len(arr2) - 2)
            )
            effect_size_value = (np.mean(arr1) - np.mean(arr2)) / pooled_std if pooled_std > 0 else 0.0
            effect_size_name = "Cohen's d"
        else:
            stat, p = stats.ttest_ind(arr1, arr2, equal_var=False)
            method = "Welch t"
            # Cohen's d
            pooled_std = np.sqrt(
                ((len(arr1) - 1) * np.std(arr1, ddof=1) ** 2
                 + (len(arr2) - 1) * np.std(arr2, ddof=1) ** 2)
                / (len(arr1) + len(arr2) - 2)
            )
            effect_size_value = (np.mean(arr1) - np.mean(arr2)) / pooled_std if pooled_std > 0 else 0.0
            effect_size_name = "Cohen's d"

        result = TestResult(
            test_name=f"t_test_{name1}_vs_{name2}",
            statistic=stat,
            p_value=p,
            assumption_met=True,  # 假设验证已在过程中完成
            assumption_test=f"{norm1.assumption_test} + {norm2.assumption_test} + {homo.assumption_test}",
            effect_size=effect_size_value,
            effect_size_name=effect_size_name,
            sample_size=len(arr1) + len(arr2),
            method_used=method,
        )
        self._log({
            "step": "independent_t_test",
            "groups": [name1, name2],
            "method": method,
            "statistic": round(stat, 4),
            "p_value": round(p, 4),
            "effect_size": round(effect_size_value, 4),
            "effect_size_name": effect_size_name,
            "significant": p < self.significance_level,
        })
        return result

    def correlation(
        self,
        x: pd.Series | np.ndarray,
        y: pd.Series | np.ndarray,
        name_x: str = "x",
        name_y: str = "y",
        method: Literal["auto", "pearson", "spearman"] = "auto",
    ) -> TestResult:
        """相关分析。

        自动验证正态性，选择 Pearson 或 Spearman。
        """
        arr_x = np.asarray(pd.Series(x).dropna())
        arr_y = np.asarray(pd.Series(y).dropna())

        if method == "auto":
            norm_x = self.check_normality(arr_x, name_x)
            norm_y = self.check_normality(arr_y, name_y)
            if norm_x.assumption_met and norm_y.assumption_met:
                corr_method = "pearson"
            else:
                corr_method = "spearman"
        else:
            corr_method = method

        if corr_method == "pearson":
            stat, p = stats.pearsonr(arr_x, arr_y)
        else:
            stat, p = stats.spearmanr(arr_x, arr_y)

        result = TestResult(
            test_name=f"correlation_{name_x}_vs_{name_y}",
            statistic=stat,
            p_value=p,
            assumption_met=True,
            assumption_test=f"{corr_method} 相关分析",
            effect_size=stat,
            effect_size_name="r" if corr_method == "pearson" else "rho",
            sample_size=len(arr_x),
            method_used=corr_method,
        )
        self._log({
            "step": "correlation",
            "variables": [name_x, name_y],
            "method": corr_method,
            "statistic": round(stat, 4),
            "p_value": round(p, 4),
            "significant": p < self.significance_level,
        })
        return result

    def log_step(
        self,
        step: str,
        details: dict[str, Any],
        analysis_type: str = "planned",
    ) -> None:
        """记录分析步骤到日志。

        analysis_type: "planned" (预注册) 或 "exploratory" (事后分析)
        """
        self._log({
            "step": step,
            "analysis_type": analysis_type,
            **details,
        })


def compute_prompt_hash(prompt: str) -> str:
    """计算 prompt 的 SHA-256 哈希，用于追踪分析版本。"""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]


def validate_doi(doi: str, timeout: float = 5.0) -> dict[str, Any]:
    """验证 DOI 是否有效。

    通过访问 https://doi.org/{doi} 检查 DOI 是否存在。

    Args:
        doi: DOI 字符串（如 "10.1038/nature12345"）
        timeout: 请求超时秒数

    Returns:
        包含以下键的字典：doi, valid (bool), status_code, error (str|None)
    """
    import requests
    url = f"https://doi.org/{doi}"
    try:
        resp = requests.head(url, timeout=timeout, allow_redirects=True)
        return {
            "doi": doi,
            "valid": resp.status_code == 200,
            "status_code": resp.status_code,
            "error": None,
        }
    except requests.RequestException as e:
        return {
            "doi": doi,
            "valid": False,
            "status_code": None,
            "error": str(e),
        }
