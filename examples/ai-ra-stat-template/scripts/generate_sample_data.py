"""生成远程办公生产力研究的合成调查数据。

创建 500 行符合预注册变量定义的逼真调查数据，变量定义见 prereg.md：

    remote         二值（0=办公室，1=远程），约 40% 远程
    productivity   连续浮点数 1-10，远程组略高
    satisfaction   离散 Likert 1-5，中心约 3
    experience     连续浮点数 0-30 年，偏态分布（低值居多）
    flexibility    离散 Likert 1-5
    autonomy       离散 Likert 1-5
    department     类别：Engineering, Marketing, Sales, HR

数据包含逼真的噪声和相关模式
（例如，满意度与生产力正相关，r~0.3）
通过联合正态生成步骤实现。

输出保存为 CSV 到模板根目录下的 ``data/survey_results.csv``。

用法::

    python scripts/generate_sample_data.py          # 500 行，seed=42
    python scripts/generate_sample_data.py --n 1000  # 自定义大小
    python scripts/generate_sample_data.py --seed 7  # 不同随机种子
"""

import argparse
import numpy as np
import pandas as pd
from pathlib import Path


def generate_survey_data(n=500, seed=42):
    """生成具有逼真相关模式的合成调查数据。

    Parameters
    ----------
    n : int
        生成的行数（默认 500）。
    seed : int
        随机种子，确保可复现（默认 42）。

    Returns
    -------
    pd.DataFrame
        列：remote, productivity, satisfaction, experience,
        flexibility, autonomy, department。
    """
    rng = np.random.default_rng(seed)

    # --- 1. Remote：二值，约 40% 远程 ---
    remote = rng.binomial(1, 0.4, n).astype(int)

    # --- 2. 生产力与满意度（联合正态，目标 r~0.3） ---
    # 远程组：生产力均值 6.5
    # 办公室组：生产力均值 5.8
    # 两组：满意度潜变量均值 3.0
    cov = [[1.5 ** 2,          0.3 * 1.5 * 1.0],
           [0.3 * 1.5 * 1.0,  1.0 ** 2]]

    productivity = np.empty(n)
    satisfaction = np.empty(n, dtype=int)

    for mask, prod_mean in [(remote == 1, 6.5), (remote == 0, 5.8)]:
        k = mask.sum()
        if k == 0:
            continue
        means = [prod_mean, 3.0]
        joint = rng.multivariate_normal(means, cov, size=k)
        productivity[mask] = joint[:, 0]
        # 将满意度潜变量离散化为 Likert 1-5
        edges = [1.5, 2.5, 3.5, 4.5]
        satisfaction[mask] = np.digitize(joint[:, 1], edges) + 1

    productivity = np.clip(productivity, 1, 10).round(2)

    # --- 3. 经验：偏态低值（指数分布），0-30 年 ---
    experience = rng.exponential(scale=5, size=n)
    experience = np.clip(experience, 0, 30).round(1)

    # --- 4. 灵活性：Likert 1-5 ---
    flexibility = rng.integers(1, 6, size=n)

    # --- 5. 自主性：Likert 1-5 ---
    autonomy = rng.integers(1, 6, size=n)

    # --- 6. 部门：大致均衡的类别 ---
    departments = ["Engineering", "Marketing", "Sales", "HR"]
    department = rng.choice(departments, size=n)

    return pd.DataFrame({
        "remote": remote,
        "productivity": productivity,
        "satisfaction": satisfaction,
        "experience": experience,
        "flexibility": flexibility,
        "autonomy": autonomy,
        "department": department,
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="生成远程办公研究的合成调查数据"
    )
    parser.add_argument(
        "--n", type=int, default=500,
        help="生成的行数（默认：500）"
    )
    parser.add_argument(
        "--seed", type=int, default=42,
        help="随机种子，确保可复现（默认：42）"
    )
    parser.add_argument(
        "--output", type=str, default=None,
        help="输出 CSV 路径（默认：data/survey_results.csv）"
    )
    args = parser.parse_args()

    df = generate_survey_data(n=args.n, seed=args.seed)

    # 解析输出路径，相对于模板根目录（scripts/ 的父目录）
    if args.output is None:
        script_dir = Path(__file__).resolve().parent
        template_root = script_dir.parent
        output_path = template_root / "data" / "survey_results.csv"
    else:
        output_path = Path(args.output)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    # 计算基本验证统计量
    remote_pct = df["remote"].mean()
    prod_mean = df["productivity"].mean()
    prod_std = df["productivity"].std()
    sat_mean = df["satisfaction"].mean()
    sat_std = df["satisfaction"].std()
    corr_ps = df["productivity"].corr(df["satisfaction"])

    print(f"调查数据已保存至：{output_path}")
    print(f"形状：{df.shape}")
    print(f"列：{list(df.columns)}")
    print(f"远程比例：        {remote_pct:.1%}")
    print(f"生产力：          {prod_mean:.2f} ± {prod_std:.2f}")
    print(f"满意度：          {sat_mean:.2f} ± {sat_std:.2f}")
    print(f"生产力 × 满意度 r：{corr_ps:.3f}")
    print(f"部门分布：        {df['department'].value_counts().to_dict()}")
