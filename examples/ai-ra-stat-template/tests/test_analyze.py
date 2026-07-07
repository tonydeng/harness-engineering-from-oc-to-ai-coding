"""analyze.py 的测试套件。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

# 必须在导入 pyplot 之前设置非交互后端，避免 Windows 下 Tcl 初始化报错
import matplotlib
matplotlib.use("Agg")

import numpy as np
import pandas as pd
import pytest

# 确保 src 可导入
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.analyze import (
    NumpyEncoder,
    generate_figures,
    load_data,
    main,
    run_descriptive_stats,
    run_moderation_analysis,
    run_regression_analysis,
    run_t_test_analysis,
    write_analysis_log,
)
from src.config import ProjectConfig
from src.hypothesis_tester import HypothesisTester


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """生成样本数据用于测试。"""
    np.random.seed(42)
    n = 200
    return pd.DataFrame({
        "productivity": np.random.normal(6.0, 1.5, n),
        "satisfaction": np.random.normal(3.5, 0.8, n),
        "experience": np.random.exponential(5.0, n),
        "flexibility": np.random.normal(3.0, 0.9, n),
        "autonomy": np.random.normal(3.2, 0.7, n),
        "remote": np.random.choice([0, 1], n),
        "department": np.random.choice(["Engineering", "Sales", "Marketing", "HR"], n),
    })


@pytest.fixture
def tester() -> HypothesisTester:
    return HypothesisTester({"significance_level": 0.05, "normality_threshold": 50})


@pytest.fixture
def temp_config(tmp_path) -> ProjectConfig:
    """创建临时配置。"""
    return ProjectConfig(
        data_dir=str(tmp_path),
        raw_data="test.csv",
        output_dir=str(tmp_path / "output"),
        analysis_log=str(tmp_path / "analysis_log.jsonl"),
        prereg_file="prereg.md",
        significance_level=0.05,
        normality_threshold=50,
        missing_threshold=0.3,
    )


# === load_data 测试 ===

def test_load_data_reads_csv(tmp_path, temp_config):
    """load_data 应正确读取 CSV 文件。"""
    df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
    df.to_csv(tmp_path / "test.csv", index=False)
    result = load_data(temp_config)
    assert len(result) == 3
    assert list(result.columns) == ["a", "b"]


def test_load_data_raises_on_missing_file(temp_config):
    """load_data 应在文件不存在时抛出 FileNotFoundError。"""
    with pytest.raises(FileNotFoundError):
        load_data(temp_config)


# === run_descriptive_stats 测试 ===

def test_run_descriptive_stats_returns_dataframe(sample_df):
    """run_descriptive_stats 应返回 DataFrame。"""
    result = run_descriptive_stats(sample_df, groups=["remote"])
    assert isinstance(result, pd.DataFrame)
    assert len(result) == 2  # 2 组 (0, 1)


def test_run_descriptive_stats_multiple_groups(sample_df):
    """run_descriptive_stats 应支持多分组。"""
    result = run_descriptive_stats(sample_df, groups=["department"])
    assert len(result) == 4  # 4 个部门


# === run_t_test_analysis 测试 ===

def test_run_t_test_analysis_returns_dict(sample_df, tester):
    """run_t_test_analysis 应返回包含 statistic 和 p_value 的 dict。"""
    result = run_t_test_analysis(tester, sample_df)
    assert "statistic" in result
    assert "p_value" in result
    assert "method_used" in result
    assert isinstance(result["p_value"], (int, float))


def test_run_t_test_analysis_raises_on_single_group(sample_df, tester):
    """单组数据应抛出 ValueError。"""
    df_single = sample_df[sample_df["remote"] == 0].copy()
    with pytest.raises(ValueError, match="期望 2 组"):
        run_t_test_analysis(tester, df_single)


# === run_regression_analysis 测试 ===

def test_run_regression_analysis_returns_dict(sample_df):
    """run_regression_analysis 应返回包含 r_squared 的 dict。"""
    result = run_regression_analysis(sample_df)
    assert "r_squared" in result
    assert "adj_r_squared" in result
    assert "coefficients" in result
    assert "vif" in result
    assert 0 <= result["r_squared"] <= 1


def test_run_regression_analysis_custom_ivs(sample_df):
    """应支持自定义自变量。"""
    result = run_regression_analysis(sample_df, ivs=["satisfaction", "experience"])
    assert "satisfaction" in result["coefficients"]
    assert "experience" in result["coefficients"]
    assert "flexibility" not in result["coefficients"]


# === run_moderation_analysis 测试 ===

def test_run_moderation_analysis_returns_dict(sample_df):
    """run_moderation_analysis 应返回调节效应结果。"""
    result = run_moderation_analysis(sample_df)
    assert "step1_r_squared" in result
    assert "step2_r_squared" in result
    assert "delta_r_squared" in result
    assert "interaction_p_value" in result
    assert "interaction_coef" in result
    assert "significant" in result
    assert isinstance(result["significant"], (bool, np.bool_))


def test_run_moderation_analysis_custom_vars(sample_df):
    """应支持自定义自变量和调节变量。"""
    result = run_moderation_analysis(sample_df, iv="experience", moderator="autonomy")
    assert "delta_r_squared" in result
    assert "interaction_p_value" in result


def test_run_moderation_analysis_handles_missing_data(sample_df):
    """应处理缺失值。"""
    df_missing = sample_df.copy()
    df_missing.loc[:20, "satisfaction"] = np.nan
    result = run_moderation_analysis(df_missing)
    assert result["n"] < len(sample_df)


# === generate_figures 测试 ===

def test_generate_figures_creates_pngs(sample_df, tmp_path):
    """generate_figures 应创建 PNG 文件。"""
    output_dir = str(tmp_path / "figures")
    figures = generate_figures(sample_df, output_dir=output_dir)
    assert len(figures) == 2
    for fig_path in figures:
        assert Path(fig_path).exists()
        assert fig_path.endswith(".png")


def test_generate_figures_custom_group_col(sample_df, tmp_path):
    """generate_figures 应支持自定义 group_col（P2-3：移除硬编码 department）。"""
    output_dir = str(tmp_path / "figures_custom")
    figures = generate_figures(sample_df, output_dir=output_dir, group_col="remote")
    assert len(figures) == 2
    for fig_path in figures:
        assert Path(fig_path).exists()


def test_project_config_has_group_col():
    """ProjectConfig 应包含 group_col 字段，默认值为 'department'（P2-3）。"""
    config = ProjectConfig()
    assert hasattr(config, "group_col")
    assert config.group_col == "department"


# === NumpyEncoder 测试 ===

def test_numpy_encoder_handles_integers():
    """NumpyEncoder 应正确序列化 numpy 整数。"""
    data = {"value": np.int64(42)}
    result = json.dumps(data, cls=NumpyEncoder)
    assert json.loads(result) == {"value": 42}


def test_numpy_encoder_handles_floats():
    """NumpyEncoder 应正确序列化 numpy 浮点数。"""
    data = {"value": np.float64(3.14)}
    result = json.dumps(data, cls=NumpyEncoder)
    assert json.loads(result)["value"] == pytest.approx(3.14)


def test_numpy_encoder_handles_arrays():
    """NumpyEncoder 应正确序列化 numpy 数组。"""
    data = {"values": np.array([1, 2, 3])}
    result = json.dumps(data, cls=NumpyEncoder)
    assert json.loads(result) == {"values": [1, 2, 3]}


def test_numpy_encoder_handles_bool():
    """NumpyEncoder 应正确序列化 numpy 布尔值。"""
    data = {"flag": np.bool_(True)}
    result = json.dumps(data, cls=NumpyEncoder)
    assert json.loads(result) == {"flag": True}


def test_numpy_encoder_handles_complex():
    """NumpyEncoder 应将 numpy 复数拆成 {real, imag} 字典。"""
    data = {"value": np.complex128(3 + 4j)}
    result = json.dumps(data, cls=NumpyEncoder)
    parsed = json.loads(result)["value"]
    assert parsed["real"] == pytest.approx(3.0)
    assert parsed["imag"] == pytest.approx(4.0)


def test_numpy_encoder_handles_datetime64():
    """NumpyEncoder 应将 numpy datetime64 转为 ISO 字符串。"""
    data = {"ts": np.datetime64("2024-01-15T10:30:00")}
    result = json.dumps(data, cls=NumpyEncoder)
    parsed = json.loads(result)["ts"]
    assert isinstance(parsed, str)
    assert "2024-01-15" in parsed


def test_numpy_encoder_handles_structured_void():
    """NumpyEncoder 应将 structured void 转为 dict。"""
    dt = np.dtype([("x", "i4"), ("y", "f8")])
    arr = np.array([(1, 2.5)], dtype=dt)
    data = {"record": arr[0]}
    result = json.dumps(data, cls=NumpyEncoder)
    parsed = json.loads(result)["record"]
    assert parsed == {"x": 1, "y": 2.5}


# === write_analysis_log 测试 ===

def test_write_analysis_log_creates_jsonl(tmp_path):
    """write_analysis_log 应创建 JSONL 文件。"""
    log_path = str(tmp_path / "test_log.jsonl")
    entries = [
        {"step": "load_data", "rows": 100},
        {"step": "t_test", "p_value": 0.05},
    ]
    write_analysis_log(entries, log_path)
    assert Path(log_path).exists()
    lines = Path(log_path).read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 2
    for line in lines:
        json.loads(line)  # 应能解析


def test_write_analysis_log_appends_existing(tmp_path):
    """write_analysis_log 应追加到现有文件。"""
    log_path = str(tmp_path / "test_log.jsonl")
    write_analysis_log([{"step": "first"}], log_path)
    write_analysis_log([{"step": "second"}], log_path)
    lines = Path(log_path).read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 2


def test_write_analysis_log_serializes_numpy(tmp_path):
    """write_analysis_log 应通过 NumpyEncoder 序列化 numpy 类型。"""
    log_path = str(tmp_path / "numpy_log.jsonl")
    entries = [{"step": "stats", "n": np.int64(50), "mean": np.float64(3.2)}]
    write_analysis_log(entries, log_path)
    parsed = json.loads(Path(log_path).read_text(encoding="utf-8").strip())
    assert parsed["n"] == 50
    assert parsed["mean"] == pytest.approx(3.2)


# === main() 管线测试 ===

def test_main_full_pipeline(tmp_path, monkeypatch):
    """main() 应执行完整分析流程。"""
    # 切换工作目录到临时目录，避免污染项目根目录的日志/输出
    monkeypatch.chdir(tmp_path)

    # 生成测试数据（n=400 保证清洗后仍有足够样本）
    np.random.seed(42)
    n = 400
    df = pd.DataFrame({
        "productivity": np.random.normal(6.0, 1.5, n),
        "satisfaction": np.random.normal(3.5, 0.8, n),
        "experience": np.random.exponential(5.0, n),
        "flexibility": np.random.normal(3.0, 0.9, n),
        "autonomy": np.random.normal(3.2, 0.7, n),
        "remote": np.random.choice([0, 1], n),
        "department": np.random.choice(["Eng", "Sales"], n),
    })
    data_path = tmp_path / "survey.csv"
    df.to_csv(data_path, index=False)

    # 创建配置
    config_path = tmp_path / "config.yaml"
    config_path.write_text(f"""
data_dir: {tmp_path}
raw_data: survey.csv
output_dir: {tmp_path / "output"}
analysis_log: {tmp_path / "analysis_log.jsonl"}
prereg_file: prereg.md
significance_level: 0.05
normality_threshold: 50
missing_threshold: 0.3
""".strip(), encoding="utf-8")

    # 运行 main（在临时目录上下文中）
    main(config_path=str(config_path))

    # 验证日志生成
    log_path = tmp_path / "analysis_log.jsonl"
    assert log_path.exists()
    log_entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").strip().split("\n")]
    steps = [e.get("step") for e in log_entries]
    assert "load_data" in steps
    assert "data_cleaning" in steps
    assert "hypothesis_testing" in steps  # H1
    assert "regression" in steps  # H2
    assert "moderation" in steps  # H3
    assert "figures" in steps

    # P2-7：descriptive_stats 节点应包含 stats 字段（run_descriptive_stats 返回值已集成）
    desc_entry = next((e for e in log_entries if e.get("step") == "descriptive_stats"), None)
    assert desc_entry is not None, "descriptive_stats 步骤应存在"
    assert "stats" in desc_entry, "descriptive_stats 日志应包含 stats 字段（P2-7）"
    assert isinstance(desc_entry["stats"], dict)
    assert len(desc_entry["stats"]) > 0  # 应包含至少一个变量的描述统计

    # 验证图表生成
    output_dir = tmp_path / "output"
    pngs = list(output_dir.glob("*.png"))
    assert len(pngs) >= 2


def test_main_handles_missing_data_file(tmp_path, monkeypatch):
    """main() 应在数据文件缺失时记录 error 步骤，不抛出异常。"""
    monkeypatch.chdir(tmp_path)

    config_path = tmp_path / "config.yaml"
    config_path.write_text(f"""
data_dir: {tmp_path}
raw_data: nonexistent.csv
output_dir: {tmp_path / "output"}
analysis_log: {tmp_path / "analysis_log.jsonl"}
prereg_file: prereg.md
significance_level: 0.05
normality_threshold: 50
missing_threshold: 0.3
""".strip(), encoding="utf-8")

    # 不应抛出异常
    main(config_path=str(config_path))

    log_path = tmp_path / "analysis_log.jsonl"
    assert log_path.exists()
    log_entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").strip().split("\n")]
    steps = [e.get("step") for e in log_entries]
    assert "error" in steps


def test_load_data_with_project_config_default(tmp_path):
    """load_data 应能处理 ProjectConfig 默认实例。"""
    config = ProjectConfig(data_dir=str(tmp_path), raw_data="d.csv")
    df = pd.DataFrame({"x": [1, 2], "y": [3, 4]})
    df.to_csv(tmp_path / "d.csv", index=False)
    result = load_data(config)
    assert list(result.columns) == ["x", "y"]
    assert len(result) == 2
