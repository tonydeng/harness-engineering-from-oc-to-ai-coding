"""分析主入口。

整合数据清洗、假设检验、回归分析和可视化。
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

from .config import ProjectConfig, load_config
from .hypothesis_tester import HypothesisTester, compute_prompt_hash
from .data_cleaner import clean_survey_data, missing_value_report


def run_moderation_analysis(
    df: pd.DataFrame,
    dv: str = "productivity",
    iv: str = "satisfaction",
    moderator: str = "flexibility",
) -> dict[str, Any]:
    """H3: 分层回归 + 交互项检验调节效应。

    步骤：
    1. 中心化 iv 和 moderator（减去均值）
    2. 第一步：dv ~ iv_c + mod_c（主效应）
    3. 第二步：dv ~ iv_c + mod_c + iv_c:mod_c（加交互项）
    4. 检查 ΔR² 和交互项显著性
    """
    data = df[[dv, iv, moderator]].dropna().copy()
    # 中心化
    data[f"{iv}_c"] = data[iv] - data[iv].mean()
    data[f"{moderator}_c"] = data[moderator] - data[moderator].mean()
    data["interaction"] = data[f"{iv}_c"] * data[f"{moderator}_c"]

    # Step 1: 主效应模型
    X1 = sm.add_constant(data[[f"{iv}_c", f"{moderator}_c"]])
    model1 = sm.OLS(data[dv], X1).fit()

    # Step 2: 加交互项
    X2 = sm.add_constant(data[[f"{iv}_c", f"{moderator}_c", "interaction"]])
    model2 = sm.OLS(data[dv], X2).fit()

    delta_r2 = model2.rsquared - model1.rsquared

    return {
        "step1_r_squared": round(model1.rsquared, 4),
        "step2_r_squared": round(model2.rsquared, 4),
        "delta_r_squared": round(delta_r2, 4),
        "interaction_p_value": round(model2.pvalues["interaction"], 4),
        "interaction_coef": round(model2.params["interaction"], 4),
        "significant": model2.pvalues["interaction"] < 0.05,
        "n": len(data),
    }


def load_data(config: ProjectConfig) -> pd.DataFrame:
    """加载原始数据。"""
    data_path = Path(config.data_dir) / config.raw_data
    return pd.read_csv(data_path)


def run_descriptive_stats(df: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """按分组生成描述统计。"""
    return df.groupby(groups).describe()


def run_t_test_analysis(
    tester: HypothesisTester,
    df: pd.DataFrame,
    group_col: str = "remote",
    dv_col: str = "productivity",
) -> dict[str, Any]:
    """执行 t 检验分析。"""
    groups = df[group_col].unique()
    if len(groups) != 2:
        raise ValueError(f"期望 2 组，实际 {len(groups)} 组")

    g1 = df[df[group_col] == groups[0]][dv_col].dropna()
    g2 = df[df[group_col] == groups[1]][dv_col].dropna()

    result = tester.independent_t_test(
        g1, g2,
        name1=f"{group_col}={groups[0]}",
        name2=f"{group_col}={groups[1]}",
    )
    return result.to_dict()


def run_regression_analysis(
    df: pd.DataFrame,
    dv: str = "productivity",
    ivs: list[str] | None = None,
) -> dict[str, Any]:
    """执行多元线性回归分析。"""
    if ivs is None:
        ivs = ["experience", "satisfaction", "flexibility"]

    # 准备数据
    cols = [dv] + ivs
    data = df[cols].dropna()

    y = data[dv]
    X = data[ivs]
    X = sm.add_constant(X)

    # VIF 检查
    vif_data = {}
    for i, col in enumerate(X.columns):
        if col == "const":
            continue
        vif_data[col] = round(variance_inflation_factor(X.values, i), 2)

    # 拟合模型
    model = sm.OLS(y, X).fit()

    return {
        "r_squared": round(model.rsquared, 4),
        "adj_r_squared": round(model.rsquared_adj, 4),
        "aic": round(model.aic, 2),
        "bic": round(model.bic, 2),
        "coefficients": {
            col: {
                "coef": round(model.params[col], 4),
                "std_err": round(model.bse[col], 4),
                "p_value": round(model.pvalues[col], 4),
            }
            for col in X.columns
        },
        "vif": vif_data,
        "f_statistic": round(model.fvalue, 4),
        "f_pvalue": round(model.f_pvalue, 4),
    }


def generate_figures(
    df: pd.DataFrame,
    output_dir: str = "output",
    group_col: str = "department",
) -> list[str]:
    """生成论文图表。

    Args:
        df: 数据集。
        output_dir: 图表输出目录。
        group_col: 分组列名（用于 Figure 1 的分组柱状图），默认 "department"。
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    figures = []

    # 配置
    plt.rcParams["font.size"] = 10
    sns.set_palette("viridis")

    # Figure 1: 分组柱状图（按 group_col 分组对比 productivity 均值）
    fig, ax = plt.subplots(figsize=(6, 4))
    df.groupby(group_col)["productivity"].mean().plot(kind="bar", ax=ax)
    ax.set_ylabel("Productivity")
    ax.set_xlabel(group_col.capitalize())
    ax.set_title(f"{group_col.capitalize()} Productivity Comparison")
    plt.xticks(rotation=45)
    plt.tight_layout()
    path1 = output_path / "fig1_department_comparison.png"
    fig.savefig(path1, dpi=300, bbox_inches="tight")
    plt.close(fig)
    figures.append(str(path1))

    # Figure 2: 回归系数森林图
    # 屏蔽 seaborn 0.13 内部 ax.bxp(vert=True) 触发的 PendingDeprecationWarning
    # 该 warning 是 seaborn 库的已知问题（vert 参数即将被 orientation 替代），
    # 我们未显式传 vert，无法从调用侧消除，只能在函数内临时过滤
    fig, ax = plt.subplots(figsize=(6, 4))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", PendingDeprecationWarning)
        sns.boxplot(data=df, x="remote", y="productivity", ax=ax)
    ax.set_xlabel("Remote (0=On-site, 1=Remote)")
    ax.set_ylabel("Productivity")
    ax.set_title("Remote vs On-site Productivity")
    plt.tight_layout()
    path2 = output_path / "fig2_remote_comparison.png"
    fig.savefig(path2, dpi=300, bbox_inches="tight")
    plt.close(fig)
    figures.append(str(path2))

    return figures


class NumpyEncoder(json.JSONEncoder):
    """处理 numpy 类型的 JSON 序列化。

    覆盖以下 numpy 标量/结构类型：
    - np.bool_ / np.integer / np.floating / np.complexfloating
    - np.ndarray
    - np.datetime64
    - np.void（结构化 void）
    """

    def default(self, obj: Any) -> Any:
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.complexfloating):
            # JSON 不支持复数，拆成 {real, imag} 字典
            return {"real": float(obj.real), "imag": float(obj.imag)}
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.datetime64):
            return str(obj)
        if isinstance(obj, np.void):
            # structured void：有字段名转 dict，标量 void 转 None
            if obj.dtype.fields:
                return {name: obj[name].item() for name in obj.dtype.names}
            return None
        return super().default(obj)


def write_analysis_log(entries: list[dict[str, Any]], log_path: str = "analysis_log.jsonl") -> None:
    """将分析条目写入 JSONL 日志。"""
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for entry in entries:
            f.write(json.dumps(entry, ensure_ascii=False, cls=NumpyEncoder) + "\n")


def main(config_path: str = "config.yaml") -> None:
    """主分析流程。"""
    config = load_config(config_path)
    tester = HypothesisTester({
        "significance_level": config.significance_level,
        "normality_threshold": config.normality_threshold,
        "analysis_log": config.analysis_log,
    })

    log_entries: list[dict[str, Any]] = []
    results: dict[str, Any] = {}

    try:
        # 1. 加载数据
        print(f"加载数据: {config.data_dir}/{config.raw_data}")
        df = load_data(config)
        log_entries.append({
            "step": "load_data",
            "file": config.raw_data,
            "rows": len(df),
            "columns": list(df.columns),
        })
        results["raw_data"] = {"rows": len(df), "columns": list(df.columns)}

        # 2. 数据清洗
        print("执行数据清洗...")
        scale_items = ["satisfaction", "productivity", "flexibility", "autonomy"]
        continuous_cols = ["productivity", "satisfaction", "experience", "flexibility", "autonomy"]
        cleaning_result = clean_survey_data(
            df,
            missing_threshold=config.missing_threshold,
            scale_items=scale_items,
            continuous_cols=continuous_cols,
        )
        df = cleaning_result.data
        clean_report = cleaning_result.report
        log_entries.append({
            "step": "data_cleaning",
            "method": "IQR + missing_threshold",
            "original_shape": list(clean_report.original_shape),
            "final_shape": list(clean_report.final_shape),
            "outliers_removed": clean_report.outliers_removed,
            "rows_excluded_missing": clean_report.rows_excluded_missing,
        })
        results["cleaning"] = {
            "original_shape": clean_report.original_shape,
            "final_shape": clean_report.final_shape,
            "outliers_removed": clean_report.outliers_removed,
        }

        # 3. 描述性统计
        print("生成描述性统计...")
        desc_stats = run_descriptive_stats(df, groups=["remote"])
        # P2-7：将返回的 DataFrame 转 dict 写入日志（替代原本被丢弃的返回值）
        # desc_stats 是 MultiIndex 列 (variable, stat)，按 variable 拆成嵌套 dict 以保证 JSON 可序列化
        desc_stats_dict: dict[str, Any] = {}
        for var in desc_stats.columns.get_level_values(0).unique():
            desc_stats_dict[var] = desc_stats[var].to_dict()
        log_entries.append({
            "step": "descriptive_stats",
            "groups": ["remote"],
            "group_counts": df["remote"].value_counts().to_dict(),
            "stats": desc_stats_dict,
        })
        results["descriptive_stats"] = {
            "groups": ["remote"],
            "group_counts": df["remote"].value_counts().to_dict(),
        }

        # 3.5 正态性检验（假设检验前置验证）
        # audit_smart.py 要求 t_test/anova/regression 步骤之前必须出现 normality_check
        # 对关键连续变量做正态性检验并记录到日志
        print("执行正态性检验...")
        normality_results: dict[str, Any] = {}
        for var in ["productivity", "satisfaction"]:
            if var not in df.columns:
                continue
            try:
                norm_result = tester.check_normality(df[var], name=var)
                # TestResult 是 dataclass，转 dict 便于 JSON 序列化
                normality_results[var] = norm_result.to_dict()
            except ValueError:
                # 样本量不足时跳过该变量
                normality_results[var] = {"error": "样本量不足，无法检验"}
        log_entries.append({
            "step": "normality_check",
            "method": "auto",
            "variables": {
                k: {
                    "method": v.get("method_used") if isinstance(v, dict) else None,
                    "statistic": v.get("statistic") if isinstance(v, dict) else None,
                    "p_value": v.get("p_value") if isinstance(v, dict) else None,
                    "normal": v.get("assumption_met") if isinstance(v, dict) else None,
                }
                for k, v in normality_results.items()
            },
        })
        results["normality_check"] = normality_results

        # 4. 假设检验（H1: t-test）
        print("执行假设检验 (H1: t-test)...")
        t_test_result = run_t_test_analysis(
            tester, df, group_col="remote", dv_col="productivity",
        )
        log_entries.append({
            "step": "hypothesis_testing",
            "method": t_test_result.get("method_used", "t-test"),
            "statistic": t_test_result.get("statistic"),
            "p_value": t_test_result.get("p_value"),
            "effect_size": t_test_result.get("effect_size"),
            "significant": t_test_result.get("p_value", 1.0) < config.significance_level,
        })
        results["t_test"] = t_test_result

        # 5. 回归分析（H2: OLS）
        print("执行回归分析 (H2: OLS)...")
        reg_result = run_regression_analysis(df)
        log_entries.append({
            "step": "regression",
            "method": "OLS",
            "r_squared": reg_result.get("r_squared"),
            "adj_r_squared": reg_result.get("adj_r_squared"),
            "f_pvalue": reg_result.get("f_pvalue"),
        })
        results["regression"] = reg_result

        # 6. 调节效应分析（H3: 分层回归 + 交互项）
        print("执行调节效应分析 (H3: hierarchical regression)...")
        mod_result = run_moderation_analysis(df)
        log_entries.append({
            "step": "moderation",
            "method": "hierarchical_regression",
            "delta_r_squared": mod_result.get("delta_r_squared"),
            "interaction_p_value": mod_result.get("interaction_p_value"),
            "significant": mod_result.get("significant"),
        })
        results["moderation"] = mod_result

        # 7. 生成图表
        print("生成图表...")
        figures = generate_figures(df, output_dir=config.output_dir, group_col=config.group_col)
        log_entries.append({
            "step": "figures",
            "count": len(figures),
            "files": figures,
        })
        results["figures"] = figures

        # 7. 记录 prompt hash
        log_entries.append({
            "step": "prompt_hash",
            "hash": compute_prompt_hash("数据分析完整流程"),
        })

    except FileNotFoundError as e:
        print(f"\n错误：数据文件未找到 — {e}")
        log_entries.append({"step": "error", "error": str(e)})
    except Exception as e:
        print(f"\n错误：分析过程中发生异常 — {e}")
        log_entries.append({"step": "error", "error": str(e)})

    # 写入日志
    write_analysis_log(log_entries, config.analysis_log)
    print(f"\n分析完成，日志写入 {config.analysis_log}")

    # 打印结果摘要
    if results:
        print("\n=== 结果摘要 ===")
        if "t_test" in results:
            tt = results["t_test"]
            print(f"H1 (t-test): statistic={tt.get('statistic')}, "
                  f"p={tt.get('p_value')}, d={tt.get('effect_size')}")
        if "regression" in results:
            reg = results["regression"]
            print(f"H2 (OLS): R²={reg.get('r_squared')}, "
                  f"adj-R²={reg.get('adj_r_squared')}")
        if "moderation" in results:
            mod = results["moderation"]
            print(f"H3 (moderation): ΔR²={mod.get('delta_r_squared')}, "
                  f"p_interaction={mod.get('interaction_p_value')}")
        if "figures" in results:
            print(f"图表: {len(results['figures'])} 个文件")


if __name__ == "__main__":
    main()
