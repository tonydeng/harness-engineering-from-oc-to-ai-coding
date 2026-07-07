"""探索性分析脚本。

自动枚举变量对，生成相关性矩阵和探索性统计。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def explore_variable_pairs(
    df: pd.DataFrame,
    continuous_cols: list[str],
    output_path: str = "output/explore_results.json",
) -> dict[str, Any]:
    """探索连续变量对的相关性。"""
    results = {}
    pairs_tested = 0
    significant_pairs = 0

    for i, col1 in enumerate(continuous_cols):
        for col2 in continuous_cols[i + 1:]:
            if col1 not in df.columns or col2 not in df.columns:
                continue

            data1 = df[col1].dropna()
            data2 = df[col2].dropna()
            common_idx = data1.index.intersection(data2.index)
            data1, data2 = data1[common_idx], data2[common_idx]

            if len(data1) < 10:
                continue

            # 选择检验方法
            if len(data1) < 50:
                _, p1 = stats.shapiro(data1)
                _, p2 = stats.shapiro(data2)
                normal1 = p1 > 0.05
                normal2 = p2 > 0.05
            else:
                _, p1 = stats.normaltest(data1)
                _, p2 = stats.normaltest(data2)
                normal1 = p1 > 0.05
                normal2 = p2 > 0.05

            if normal1 and normal2:
                corr, p = stats.pearsonr(data1, data2)
                method = "pearson"
            else:
                corr, p = stats.spearmanr(data1, data2)
                method = "spearman"

            pairs_tested += 1
            if p < 0.05:
                significant_pairs += 1

            results[f"{col1}_vs_{col2}"] = {
                "correlation": round(corr, 4),
                "p_value": round(p, 4),
                "method": method,
                "n": len(data1),
                "significant": p < 0.05,
            }

    # 保存结果
    output = {
        "total_pairs_tested": pairs_tested,
        "significant_pairs": significant_pairs,
        "details": results,
    }

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    return output


if __name__ == "__main__":
    # 示例用法
    import sys

    data_file = sys.argv[1] if len(sys.argv) > 1 else "data/survey_results.csv"
    df = pd.read_csv(data_file)

    continuous_cols = [
        "productivity", "satisfaction", "experience",
        "flexibility", "autonomy",
    ]
    results = explore_variable_pairs(df, continuous_cols)
    print(f"测试了 {results['total_pairs_tested']} 对变量")
    print(f"其中 {results['significant_pairs']} 对显著相关")
