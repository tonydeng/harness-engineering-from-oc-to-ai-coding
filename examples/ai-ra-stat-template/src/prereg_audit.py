"""预注册审计模块。

读取 prereg.md 的 YAML front matter，与 analysis_log.jsonl 做差异比对。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    import yaml

    HAS_YAML = True
except ImportError:
    HAS_YAML = False

# 预注册假设与预期分析步骤的映射
HYPOTHESIS_STEP_MAP: dict[str, set[str]] = {
    "H1": {"normality_check", "homoscedasticity_check", "independent_t_test"},
    "H2": {"regression"},
    "H3": {"moderation", "hierarchical_regression"},
}


def parse_prereg(prereg_path: str = "prereg.md") -> dict[str, Any]:
    """从 prereg.md 解析 YAML front matter。"""
    if not HAS_YAML:
        raise ImportError("需要安装 pyyaml: pip install pyyaml")

    path = Path(prereg_path)
    if not path.exists():
        return {"hypotheses": []}

    content = path.read_text(encoding="utf-8")

    # 提取 YAML front matter
    if not content.startswith("---"):
        return {"hypotheses": []}

    parts = content.split("---", 2)
    if len(parts) < 3:
        return {"hypotheses": []}

    return yaml.safe_load(parts[1]) or {"hypotheses": []}


def parse_analysis_log(log_path: str = "analysis_log.jsonl") -> list[dict[str, Any]]:
    """解析 analysis_log.jsonl。"""
    path = Path(log_path)
    if not path.exists():
        return []

    entries = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


def audit(
    prereg_path: str = "prereg.md",
    log_path: str = "analysis_log.jsonl",
) -> dict[str, Any]:
    """审计预注册计划与实际分析的差异。

    返回:
        - preregistered_but_not_done: 预注册但未执行的分析
        - done_but_not_preregistered: 执行但未预注册的分析
        - matched: 匹配的分析
    """
    prereg = parse_prereg(prereg_path)
    log_entries = parse_analysis_log(log_path)

    # 提取预注册的假设 ID
    prereg_ids = set()
    for h in prereg.get("hypotheses", []):
        hid = h.get("id", "")
        if hid:
            prereg_ids.add(hid)

    # 提取实际分析的步骤
    done_steps = set()
    for entry in log_entries:
        step = entry.get("step", "")
        if step:
            done_steps.add(step)

    # 按映射检查每个假设的预期步骤
    preregistered_but_not_done = []
    done_but_not_preregistered = []
    matched = []

    for hid in prereg_ids:
        expected_steps = HYPOTHESIS_STEP_MAP.get(hid)
        if expected_steps is None:
            # 未在映射表中，使用通用检查：查找包含该 hypothesis id 的步骤
            matching_steps = []
            for step in done_steps:
                if hid.lower() in step.lower() or f'hypothesis:{hid.lower()}' in step.lower():
                    matching_steps.append(step)
            if matching_steps:
                matched.append({"hypothesis_id": hid, "matched_steps": sorted(matching_steps)})
            else:
                preregistered_but_not_done.append({"hypothesis_id": hid, "missing_steps": sorted(list(done_steps))})
        else:
            missing_steps = expected_steps - done_steps
            if missing_steps:
                preregistered_but_not_done.append({
                    "hypothesis_id": hid,
                    "missing_steps": sorted(list(missing_steps)),
                })
            else:
                matched.append({
                    "hypothesis_id": hid,
                    "matched_steps": sorted(list(expected_steps)),
                })

    # 步骤名称到假设 ID 的反向映射
    step_to_hypothesis = {}
    for hid, steps in HYPOTHESIS_STEP_MAP.items():
        for step in steps:
            step_to_hypothesis[step] = hid

    # 找出未在映射中的步骤
    for step in done_steps:
        if step not in step_to_hypothesis:
            done_but_not_preregistered.append(step)

    return {
        "preregistered_but_not_done": preregistered_but_not_done,
        "done_but_not_preregistered": done_but_not_preregistered,
        "matched": matched,
        "total_preregistered": len(prereg_ids),
        "total_done": len(done_steps),
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="预注册审计")
    parser.add_argument("--prereg", default="prereg.md", help="预注册文件路径")
    parser.add_argument("--log", default="analysis_log.jsonl", help="分析日志路径")
    args = parser.parse_args()
    result = audit(args.prereg, args.log)
    print(json.dumps(result, ensure_ascii=False, indent=2))
