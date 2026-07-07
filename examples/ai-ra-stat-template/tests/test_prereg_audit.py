"""测试 prereg_audit.py 模块。"""

import json
import tempfile
from pathlib import Path

import pytest
from src.prereg_audit import parse_prereg, parse_analysis_log, audit


def test_parse_prereg():
    """应能解析 prereg.md 的 YAML front matter。"""
    prereg = parse_prereg("prereg.md")
    assert "hypotheses" in prereg
    assert len(prereg["hypotheses"]) >= 1


def test_parse_prereg_nonexistent():
    """不存在的文件应返回空结构。"""
    prereg = parse_prereg("nonexistent.md")
    assert prereg == {"hypotheses": []}


def test_parse_analysis_log_empty():
    """空日志应返回空列表。"""
    entries = parse_analysis_log("nonexistent.jsonl")
    assert entries == []


def test_parse_analysis_log(tmp_path):
    """应能解析 JSONL 日志。"""
    log_path = tmp_path / "test.jsonl"
    entries = [
        {"step": "normality_check", "p_value": 0.05},
        {"step": "t_test", "p_value": 0.01},
    ]
    with open(log_path, "w") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")

    result = parse_analysis_log(str(log_path))
    assert len(result) == 2
    assert result[0]["step"] == "normality_check"


def test_audit(tmp_path):
    """审计应识别预注册与实际分析的差异。

    P0-2 修复后 audit() 返回结构化结果：
    - preregistered_but_not_done: [{"hypothesis_id": "Hx", "missing_steps": [...]}]
    - matched: [{"hypothesis_id": "Hx", "matched_steps": [...]}]
    """
    # 创建 prereg.md（使用 HYPOTHESIS_STEP_MAP 中定义的假设 ID）
    prereg_content = """---
hypotheses:
  - id: H1
    description: "Test hypothesis"
  - id: H2
    description: "Another hypothesis"
---
"""
    prereg_path = tmp_path / "prereg.md"
    prereg_path.write_text(prereg_content)

    # 创建 analysis_log.jsonl（仅包含 H1 的部分步骤，H2 完全缺失）
    log_path = tmp_path / "analysis_log.jsonl"
    entries = [
        {"step": "normality_check", "variable": "g1"},
        {"step": "normality_check", "variable": "g2"},
        {"step": "homoscedasticity_check", "groups": ["g1", "g2"]},
        {"step": "independent_t_test", "method": "Student t"},
    ]
    with open(log_path, "w") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")

    result = audit(str(prereg_path), str(log_path))

    # H1 的所有步骤都已执行 → 应在 matched 中
    matched_ids = [m["hypothesis_id"] for m in result["matched"]]
    assert "H1" in matched_ids

    # H2 完全未执行 → 应在 preregistered_but_not_done 中
    not_done_ids = [m["hypothesis_id"] for m in result["preregistered_but_not_done"]]
    assert "H2" in not_done_ids


def test_audit_returns_structured_diff(tmp_path):
    """audit() 应返回结构化差异（包含 missing_steps 和 matched_steps）。"""
    prereg_content = """---
hypotheses:
  - id: H1
    description: "Test"
  - id: H3
    description: "Moderation"
---
"""
    prereg_path = tmp_path / "prereg.md"
    prereg_path.write_text(prereg_content)

    # H3 仅执行了部分步骤
    log_path = tmp_path / "analysis_log.jsonl"
    entries = [{"step": "moderation", "method": "hierarchical_regression"}]
    with open(log_path, "w") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")

    result = audit(str(prereg_path), str(log_path))

    # 结构验证
    assert "preregistered_but_not_done" in result
    assert "done_but_not_preregistered" in result
    assert "matched" in result
    assert "total_preregistered" in result
    assert "total_done" in result

    # H3 部分执行 → 应在 preregistered_but_not_done 中，且 missing_steps 非空
    h3_entry = next(
        (m for m in result["preregistered_but_not_done"] if m["hypothesis_id"] == "H3"),
        None,
    )
    assert h3_entry is not None
    assert "missing_steps" in h3_entry
    assert len(h3_entry["missing_steps"]) > 0  # hierarchical_regression 缺失
