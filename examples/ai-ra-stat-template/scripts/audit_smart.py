"""智能审计脚本。

自动检测常见统计误用和反模式。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def audit_analysis_log(log_path: str = "analysis_log.jsonl") -> list[dict[str, Any]]:
    """分析 analysis_log.jsonl，检测潜在问题。"""
    issues = []

    if not Path(log_path).exists():
        issues.append({
            "type": "missing_log",
            "severity": "warning",
            "message": "analysis_log.jsonl 不存在，无法进行审计",
        })
        return issues

    entries = []
    with open(log_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))

    # 检测 p-hacking 模式
    steps = [e.get("step", "") for e in entries]
    if steps.count("t_test") > 3:
        issues.append({
            "type": "potential_p_hacking",
            "severity": "critical",
            "message": f"检测到 {steps.count('t_test')} 次 t 检验，可能存在 p-hacking",
        })

    # 检测缺少假设验证
    for i, entry in enumerate(entries):
        if entry.get("step") in ("t_test", "anova", "regression"):
            if "normality_check" not in steps[:i]:
                issues.append({
                    "type": "missing_assumption_check",
                    "severity": "warning",
                    "message": f"步骤 '{entry.get('step')}' 之前未进行正态性检验",
                })

    # 检测使用了禁止的方法
    for entry in entries:
        method = entry.get("method", "")
        if "Kolmogorov-Smirnov" in method or "KS" in method:
            issues.append({
                "type": "forbidden_method",
                "severity": "critical",
                "message": "使用了 Kolmogorov-Smirnov 检验（不适用于离散 Likert 数据）",
            })

    return issues


if __name__ == "__main__":
    import sys

    log_file = sys.argv[1] if len(sys.argv) > 1 else "analysis_log.jsonl"
    issues = audit_analysis_log(log_file)

    if not issues:
        print("✅ 未检测到问题")
    else:
        for issue in issues:
            icon = "🔴" if issue["severity"] == "critical" else "🟡"
            print(f"{icon} [{issue['type']}] {issue['message']}")
