"""跨平台任务运行器（替代 Makefile，Windows 友好）。

用法：
    python scripts/run.py test        # 运行测试
    python scripts/run.py test-cov    # 运行测试（含覆盖率）
    python scripts/run.py lint        # 代码检查
    python scripts/run.py clean       # 清理临时文件
    python scripts/run.py install     # 安装依赖
    python scripts/run.py install-dev # 安装开发依赖
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def run_test() -> None:
    """运行测试。"""
    subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short"],
        check=True,
    )


def run_test_cov() -> None:
    """运行测试（含覆盖率）。"""
    subprocess.run(
        [
            sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short",
            "--cov=src", "--cov-report=term-missing",
        ],
        check=True,
    )


def run_lint() -> None:
    """代码检查（ruff）。"""
    subprocess.run(
        [sys.executable, "-m", "ruff", "check", "src/", "tests/"],
        check=True,
    )


def run_clean() -> None:
    """清理临时文件（跨平台，Windows/Linux 通用）。"""
    for d in ["__pycache__", "src/__pycache__", "tests/__pycache__",
              "scripts/__pycache__", ".pytest_cache", ".coverage", "htmlcov"]:
        shutil.rmtree(d, ignore_errors=True)

    output = Path("output")
    if output.exists():
        for f in output.iterdir():
            if f.suffix in (".csv", ".png", ".jsonl", ".gexf"):
                f.unlink()


def run_install() -> None:
    """安装依赖。"""
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
        check=True,
    )


def run_install_dev() -> None:
    """安装开发依赖。"""
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-e", ".[dev]"],
        check=True,
    )


COMMANDS: dict[str, tuple[str, ...]] = {
    "test": ("运行测试",),
    "test-cov": ("运行测试（含覆盖率）",),
    "lint": ("代码检查（ruff）",),
    "clean": ("清理临时文件",),
    "install": ("安装依赖",),
    "install-dev": ("安装开发依赖",),
}


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("用法: python scripts/run.py <command>")
        print()
        print("可用命令:")
        for cmd, (desc,) in sorted(COMMANDS.items()):
            print(f"  {cmd:12s}  {desc}")
        print()
        print("示例:")
        print(f"  python scripts/run.py test")
        print(f"  python scripts/run.py clean")
        sys.exit(1)

    command = sys.argv[1]
    func_name = f"run_{command.replace('-', '_')}"
    func = globals().get(func_name)
    if func is None:
        print(f"错误: 未知命令 '{command}'")
        sys.exit(1)

    print(f"执行: {command}")
    try:
        func()
        print(f"完成: {command}")
    except subprocess.CalledProcessError as e:
        print(f"失败: {command} (返回码 {e.returncode})")
        sys.exit(e.returncode)
    except Exception as e:
        print(f"失败: {command} — {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()