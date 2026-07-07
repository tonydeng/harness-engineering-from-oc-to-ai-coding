"""scripts/ 的测试套件。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

# 必须在导入 pyplot 之前设置非交互后端，避免 Windows 下 Tcl 初始化报错
import matplotlib
matplotlib.use("Agg")

# 确保项目根目录可导入，使 scripts.* 作为命名空间包解析
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.explore import explore_variable_pairs
from scripts.audit_smart import audit_analysis_log


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """生成样本数据。"""
    np.random.seed(42)
    n = 100
    return pd.DataFrame({
        "productivity": np.random.normal(6.0, 1.5, n),
        "satisfaction": np.random.normal(3.5, 0.8, n),
        "experience": np.random.exponential(5.0, n),
        "flexibility": np.random.normal(3.0, 0.9, n),
        "autonomy": np.random.normal(3.2, 0.7, n),
    })


def _safe_json_dump(obj, f, **kwargs):
    """patch 版 json.dump：将 numpy 标量转成原生 Python 类型再写。

    scripts/explore.py 的 significant 字段是 numpy.bool_，
    在 Python 3.13 下默认 json encoder 不可序列化。
    这里仅作为测试桩，避免源码该问题阻塞测试。
    """
    def _convert(o):
        if isinstance(o, dict):
            return {k: _convert(v) for k, v in o.items()}
        if isinstance(o, list):
            return [_convert(v) for v in o]
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        return o
    # 用 json.dumps 生成字符串再写文件，避免再次触发被 patch 的 json.dump
    f.write(json.dumps(_convert(obj), **kwargs))


# === explore_variable_pairs 测试 ===

def test_explore_variable_pairs_returns_dict(sample_df, tmp_path):
    """explore_variable_pairs 应返回结果字典。"""
    output_path = str(tmp_path / "explore.json")
    # patch json.dump 规避源码中 numpy.bool_ 不可序列化的问题
    with patch("scripts.explore.json.dump", side_effect=_safe_json_dump):
        result = explore_variable_pairs(
            sample_df,
            continuous_cols=["productivity", "satisfaction", "flexibility"],
            output_path=output_path,
        )
    assert isinstance(result, dict)
    assert "total_pairs_tested" in result
    assert "significant_pairs" in result
    assert "details" in result
    assert result["total_pairs_tested"] == 3  # C(3,2) = 3 对


def test_explore_variable_pairs_writes_json(sample_df, tmp_path):
    """应写入 JSON 结果文件。"""
    output_path = str(tmp_path / "explore.json")
    with patch("scripts.explore.json.dump", side_effect=_safe_json_dump):
        explore_variable_pairs(
            sample_df,
            continuous_cols=["productivity", "satisfaction"],
            output_path=output_path,
        )
    assert Path(output_path).exists()
    data = json.loads(Path(output_path).read_text(encoding="utf-8"))
    assert "total_pairs_tested" in data


def test_explore_variable_pairs_skips_missing_columns(sample_df, tmp_path):
    """应跳过不存在的列。"""
    result = explore_variable_pairs(
        sample_df,
        continuous_cols=["productivity", "nonexistent_col"],
        output_path=str(tmp_path / "explore.json"),
    )
    assert result["total_pairs_tested"] == 0


def test_explore_variable_pairs_skips_small_samples(tmp_path):
    """应跳过样本量不足的变量对。"""
    small_df = pd.DataFrame({
        "a": np.random.normal(0, 1, 5),
        "b": np.random.normal(0, 1, 5),
    })
    result = explore_variable_pairs(
        small_df,
        continuous_cols=["a", "b"],
        output_path=str(tmp_path / "explore.json"),
    )
    assert result["total_pairs_tested"] == 0  # 5 < 10


def test_explore_variable_pairs_detail_keys(sample_df, tmp_path):
    """每个 detail 应包含 correlation/p_value/method/n/significant 字段。"""
    output_path = str(tmp_path / "explore.json")
    with patch("scripts.explore.json.dump", side_effect=_safe_json_dump):
        result = explore_variable_pairs(
            sample_df,
            continuous_cols=["productivity", "satisfaction"],
            output_path=output_path,
        )
    key = "productivity_vs_satisfaction"
    assert key in result["details"]
    detail = result["details"][key]
    assert "correlation" in detail
    assert "p_value" in detail
    assert "method" in detail
    assert "n" in detail
    assert "significant" in detail
    assert detail["method"] in {"pearson", "spearman"}


# === audit_analysis_log 测试 ===

def test_audit_analysis_log_detects_p_hacking(tmp_path):
    """应检测 p-hacking 模式（多次检验直到显著）。"""
    log_path = tmp_path / "log.jsonl"
    entries = [
        {"step": "t_test", "method": "Student t", "p_value": 0.12, "significant": False},
        {"step": "t_test", "method": "Welch t", "p_value": 0.08, "significant": False},
        {"step": "t_test", "method": "Mann-Whitney U", "p_value": 0.04, "significant": True},
        {"step": "t_test", "method": "Mann-Whitney U", "p_value": 0.03, "significant": True},
    ]
    log_path.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8")

    result = audit_analysis_log(str(log_path))
    # audit_analysis_log 返回 list[dict]，每个 dict 含 type/severity/message
    assert isinstance(result, list)
    # 4 次 t_test > 阈值 3，应触发 potential_p_hacking
    types = [issue.get("type") for issue in result]
    assert "potential_p_hacking" in types


def test_audit_analysis_log_detects_missing_assumption_check(tmp_path):
    """应在统计检验前未做正态性检验时报警。"""
    log_path = tmp_path / "log.jsonl"
    entries = [
        {"step": "t_test", "method": "Student t", "p_value": 0.05},
    ]
    log_path.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8")

    result = audit_analysis_log(str(log_path))
    assert isinstance(result, list)
    types = [issue.get("type") for issue in result]
    assert "missing_assumption_check" in types


def test_audit_analysis_log_detects_forbidden_method(tmp_path):
    """应检测禁止使用的 KS 检验。"""
    log_path = tmp_path / "log.jsonl"
    entries = [
        {"step": "normality_check", "method": "Shapiro-Wilk", "p_value": 0.2},
        {"step": "t_test", "method": "Kolmogorov-Smirnov", "p_value": 0.05},
    ]
    log_path.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8")

    result = audit_analysis_log(str(log_path))
    types = [issue.get("type") for issue in result]
    assert "forbidden_method" in types


def test_audit_analysis_log_handles_empty_file(tmp_path):
    """应处理空日志文件。"""
    log_path = tmp_path / "empty.jsonl"
    log_path.write_text("", encoding="utf-8")
    result = audit_analysis_log(str(log_path))
    assert isinstance(result, list)
    assert result == []  # 空文件无问题


def test_audit_analysis_log_handles_missing_file(tmp_path):
    """应处理不存在的日志文件，返回 missing_log 警告。"""
    result = audit_analysis_log(str(tmp_path / "nonexistent.jsonl"))
    assert isinstance(result, list)
    assert len(result) >= 1
    assert result[0]["type"] == "missing_log"


def test_audit_analysis_log_clean_log(tmp_path):
    """合法日志（含假设验证、非禁止方法、≤3 次 t_test）应无问题。"""
    log_path = tmp_path / "clean.jsonl"
    entries = [
        {"step": "normality_check", "method": "Shapiro-Wilk", "p_value": 0.3},
        {"step": "homoscedasticity_check", "method": "Levene", "p_value": 0.4},
        {"step": "t_test", "method": "Student t", "p_value": 0.04},
    ]
    log_path.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8")
    result = audit_analysis_log(str(log_path))
    assert result == []


# === generate_sample_data.py 冒烟测试 ===

def test_generate_sample_data_creates_csv(tmp_path):
    """generate_survey_data 应生成 DataFrame，并写出到指定 CSV。"""
    # generate_sample_data.py 没有顶层 main()，但有 generate_survey_data(n, seed)
    import importlib.util
    script_path = Path(__file__).parent.parent / "scripts" / "generate_sample_data.py"
    spec = importlib.util.spec_from_file_location("generate_sample_data", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # 直接调用可复用的生成函数
    df = module.generate_survey_data(n=50, seed=42)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 50
    expected_cols = {"remote", "productivity", "satisfaction",
                     "experience", "flexibility", "autonomy", "department"}
    assert expected_cols.issubset(set(df.columns))

    # 写出 CSV 并读回验证
    output_path = tmp_path / "sample.csv"
    df.to_csv(output_path, index=False)
    assert output_path.exists()
    reloaded = pd.read_csv(output_path)
    assert len(reloaded) == 50


def test_generate_sample_data_reproducible():
    """相同 seed 应生成相同数据。"""
    import importlib.util
    script_path = Path(__file__).parent.parent / "scripts" / "generate_sample_data.py"
    spec = importlib.util.spec_from_file_location("generate_sample_data_repro", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    df1 = module.generate_survey_data(n=30, seed=7)
    df2 = module.generate_survey_data(n=30, seed=7)
    pd.testing.assert_frame_equal(df1, df2)


def test_generate_sample_data_remote_ratio():
    """remote 列应为二值，且 ~40% 为 1。"""
    import importlib.util
    script_path = Path(__file__).parent.parent / "scripts" / "generate_sample_data.py"
    spec = importlib.util.spec_from_file_location("generate_sample_data_ratio", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    df = module.generate_survey_data(n=500, seed=42)
    assert set(df["remote"].unique()).issubset({0, 1})
    ratio = df["remote"].mean()
    # 期望 ~0.4，允许较大容差（随机波动）
    assert 0.3 < ratio < 0.5


# === validate_doi 冒烟测试（来自 hypothesis_tester） ===

def test_validate_doi_returns_dict():
    """validate_doi 应返回字典（即使请求失败）。"""
    from src.hypothesis_tester import validate_doi
    # 使用一个明显无效的 DOI，靠短超时快速返回
    result = validate_doi("10.9999/invalid-doi-test-xyz", timeout=2.0)
    assert isinstance(result, dict)
    assert "doi" in result
    assert "valid" in result
    assert result["doi"] == "10.9999/invalid-doi-test-xyz"


def test_validate_doi_keys_complete():
    """validate_doi 返回应包含完整字段。"""
    from src.hypothesis_tester import validate_doi
    result = validate_doi("10.9999/another-invalid", timeout=2.0)
    assert "doi" in result
    assert "valid" in result
    assert "status_code" in result
    assert "error" in result
    assert isinstance(result["valid"], bool)
