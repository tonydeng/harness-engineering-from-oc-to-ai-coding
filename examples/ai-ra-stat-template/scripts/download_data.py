#!/usr/bin/env python3
"""为分析模板下载真实世界的远程工作调查数据集。

从 Kaggle（kagglehub）下载，并提供 GitHub 托管的备用源。
保存到 ``data/survey_results.csv``，供模板脚本使用。
"""
from __future__ import annotations
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_FILE = DATA_DIR / "survey_results.csv"
KAGGLE_DATASET = "osmi/mental-health-in-tech-survey"
FALLBACK_URL = "https://raw.githubusercontent.com/osmi/mental-health-in-tech-survey/master/survey.csv"


def _download_via_kagglehub() -> None:
    """主方案：通过 ``pip install kagglehub`` 下载。"""
    import shutil
    import kagglehub
    print(f"  数据集：{KAGGLE_DATASET}")
    dl_path = Path(kagglehub.dataset_download(KAGGLE_DATASET))
    csv_files = list(dl_path.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"在 {dl_path} 中未找到 CSV 文件")
    src = csv_files[0]
    print(f"  找到：{src.name}  ({src.stat().st_size / 1024:.0f} KB)")
    shutil.copy2(src, OUTPUT_FILE)


def _download_via_fallback() -> None:
    """备用方案：从 GitHub 下载原始 CSV。"""
    import requests
    print(f"  URL：{FALLBACK_URL}")
    resp = requests.get(FALLBACK_URL, timeout=60)
    resp.raise_for_status()
    OUTPUT_FILE.write_bytes(resp.content)
    print(f"  已下载 {len(resp.content) / 1024:.0f} KB")


def _show_dataset_info() -> None:
    """加载 CSV 并打印形状、列名和映射说明。"""
    import pandas as pd
    df = pd.read_csv(OUTPUT_FILE)
    print(f"\n[2/2] 数据集：{OUTPUT_FILE.name}")
    print(f"  形状：{df.shape[0]} 行 x {df.shape[1]} 列")
    cols = list(df.columns)
    print(f"  列数 ({len(cols)})：{'；'.join(cols[:10])}")
    if len(cols) > 10:
        print(f"    ... 及另外 {len(cols) - 10} 列")
    print(f"\n{'=' * 60}\n  列名映射说明\n{'=' * 60}")
    print("  模板期望的列名：remote, productivity, satisfaction, ...")
    print("  Kaggle 列名不同。请在分析中做映射：")
    print("    column_map = {'remote_work': 'remote', 'satisfaction': 'satisfaction'}")
    print("    df = df.rename(columns=column_map)\n")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if OUTPUT_FILE.exists():
        print(f"文件已存在：{OUTPUT_FILE}")
        if input("覆盖？[y/N] ").strip().lower() != "y":
            print("跳过下载。")
            return

    success = False
    print("[1/2] 尝试下载...")
    try:
        _download_via_kagglehub()
        success = True
    except ImportError:
        print("  未安装 kagglehub；尝试备用方案...")
    except Exception as exc:
        print(f"  kagglehub 失败：{exc}\n  尝试备用方案...")

    if not success:
        try:
            _download_via_fallback()
            success = True
        except Exception as exc:
            print(f"  备用方案也失败：{exc}")
            sys.exit(1)

    print(f"  已保存：{OUTPUT_FILE}")
    _show_dataset_info()


if __name__ == "__main__":
    main()
