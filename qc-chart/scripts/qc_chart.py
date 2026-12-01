"""
从 Excel 质控数据生成 Levey-Jennings 质控图（PNG）。

数据约定（默认）：
  本期表（--new-sheet）：A=序号、B=检测值、C=日期（Excel 序列号或日期单元格）
  历史表（--hist-sheet）：B=历史值，仅用于计算中心线 CL 与标准差 σ

用法：
  python qc_chart.py --input 质控数据.xlsx --out 质控图.png
  python qc_chart.py --input 数据.xlsx --new-sheet Sheet1 --hist-sheet Sheet2 \
                     --col-value 1 --col-date 2 --ddof 0 --title "质控控制图（基于历史基线）"
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
BUNDLED_DATA = SKILL_ROOT / "assets" / "质控数据(7.28-11.30).xlsx"
BUNDLED_PREVIEW = SKILL_ROOT / "assets" / "preview.png"


def resolve_input(value):
    """默认输入：技能自带的数据；也接受当前目录下的同名文件。"""
    if value:
        return value
    cwd_copy = Path.cwd() / BUNDLED_DATA.name
    if cwd_copy.exists():
        return str(cwd_copy)
    if BUNDLED_DATA.exists():
        return str(BUNDLED_DATA)
    return None


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="生成 Levey-Jennings 质控图")
    p.add_argument("--input", help="Excel 文件路径；省略时用技能内置的 质控数据(7.28-11.30).xlsx")
    p.add_argument("--new-sheet", default="Sheet1", help="本期检测数据表名（默认 Sheet1）")
    p.add_argument("--hist-sheet", default="Sheet2", help="历史数据表名（默认 Sheet2）")
    p.add_argument("--col-seq", type=int, default=0, help="本期表：序号列索引，0 起（默认 0）")
    p.add_argument("--col-value", type=int, default=1, help="本期表：检测值列索引（默认 1）")
    p.add_argument("--col-date", type=int, default=2, help="本期表：日期列索引，-1 表示没有（默认 2）")
    p.add_argument("--hist-col", type=int, default=1, help="历史表：数值列索引（默认 1）")
    p.add_argument("--out", default="质控图.png", help="输出 PNG 路径")
    p.add_argument("--title", default="质控控制图（基于历史基线）", help="图标题")
    p.add_argument("--ylab", default="检测值", help="纵轴标题")
    p.add_argument("--xlab", default="检测日期", help="横轴标题")
    p.add_argument("--ddof", type=int, default=0, choices=(0, 1),
                   help="标准差口径：0=总体标准差（默认），1=样本标准差")
    p.add_argument("--dpi", type=int, default=300, help="输出分辨率（默认 300）")
    p.add_argument("--figsize", default="16,6", help="画布尺寸（英寸，默认 16,6）")
    p.add_argument("--check", action="store_true",
                   help="与原始交付结果核对 CL/σ/UCL/LCL（仅适用于内置数据集、ddof=0）")
    return p.parse_args(argv)


def run_check(mean, sd, ucl, lcl):
    """把本次统计量与原始交付记录逐项比对。"""
    expect = {"CL": "4.7186", "σ": "0.1635", "UCL": "5.2090", "LCL": "4.2282"}
    actual = {"CL": f"{mean:.4f}", "σ": f"{sd:.4f}", "UCL": f"{ucl:.4f}", "LCL": f"{lcl:.4f}"}
    ok = True
    print("\n---- 与原始交付结果核对 ----")
    for key, want in expect.items():
        same = want == actual[key]
        ok = ok and same
        print(f"  {key}: 本次 {actual[key]} / 记录 {want} -> {'一致' if same else '不一致'}")
    print("核对结论:", "通过" if ok else "不通过（口径或数据已变化）")
    return ok


def to_date(value):
    """把 Excel 序数值 / datetime / 字符串转换成 date；无法识别返回 None。"""
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, (int, float)) and value > 20000:  # Excel 1900 日期系统
        return (dt.datetime(1899, 12, 30) + dt.timedelta(days=float(value))).date()
    if isinstance(value, str):
        text = value.strip()
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S"):
            try:
                return dt.datetime.strptime(text, fmt).date()
            except ValueError:
                continue
    return None


def main(argv=None):
    args = parse_args(argv)

    input_path = resolve_input(args.input)
    if input_path is None:
        sys.exit("找不到输入文件：请用 --input 指定 Excel 路径")

    import numpy as np
    import pandas as pd
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    df_new = pd.read_excel(input_path, sheet_name=args.new_sheet, engine="openpyxl", header=None)
    df_hist = pd.read_excel(input_path, sheet_name=args.hist_sheet, engine="openpyxl", header=None)

    if df_new.shape[0] == 0:
        sys.exit(f"本期表 {args.new_sheet} 没有数据")

    x_pos = pd.to_numeric(df_new[args.col_seq], errors="coerce")
    y_val = pd.to_numeric(df_new[args.col_value], errors="coerce")
    keep = x_pos.notna() & y_val.notna()
    x_pos, y_val = x_pos[keep].astype(int), y_val[keep].astype(float)
    if x_pos.empty:
        sys.exit("本期表没有可用的序号/数值对")

    if args.col_date >= 0:
        dates = [to_date(v) for v in df_new.loc[keep, args.col_date]]
        labels = [d.strftime("%m-%d") if d else str(s) for d, s in zip(dates, x_pos)]
    else:
        dates = [None] * len(x_pos)
        labels = [str(s) for s in x_pos]

    hist = pd.to_numeric(df_hist[args.hist_col], errors="coerce").dropna().to_numpy(dtype=float)
    if hist.size < 2:
        sys.exit("历史表有效数值少于 2 个，无法计算控制限")

    mean = float(hist.mean())
    std = float(hist.std(ddof=args.ddof))
    if std == 0:
        sys.exit("历史数据标准差为 0，无法计算控制限")
    ucl, lcl = mean + 3 * std, mean - 3 * std

    print("===== 控制图基线（历史数据） =====")
    print(f"样本数 n = {hist.size}")
    print(f"中心线 CL(mean) = {mean:.4f}")
    print(f"标准差 σ (ddof={args.ddof}) = {std:.4f}")
    print(f"UCL (+3SD) = {ucl:.4f}")
    print(f"LCL (-3SD) = {lcl:.4f}")

    if args.check:
        if args.ddof != 0:
            sys.exit("--check 只对应 ddof=0 的原始口径")
        if not run_check(mean, std, ucl, lcl):
            sys.exit(1)

    is_abnormal = (y_val > ucl) | (y_val < lcl)

    width, height = (float(v) for v in args.figsize.split(","))
    plt.figure(figsize=(width, height), dpi=120)

    plt.axhline(mean, color="#c82423", lw=1.5, label="CL (Mean)")
    plt.axhline(mean + std, color="#289b28", linestyle="--", lw=1, label="±1σ")
    plt.axhline(mean - std, color="#289b28", linestyle="--")
    plt.axhline(mean + 2 * std, color="#2060c0", linestyle="-.", lw=1, label="±2σ")
    plt.axhline(mean - 2 * std, color="#2060c0", linestyle="-.")
    plt.axhline(ucl, color="#d4a000", linestyle=":", lw=1.8, label="±3σ (UCL/LCL)")
    plt.axhline(lcl, color="#d4a000", linestyle=":", lw=1.8)

    plt.plot(x_pos, y_val, color="#333333", linestyle="--", zorder=2)
    plt.scatter(x_pos[~is_abnormal], y_val[~is_abnormal], c="#222222", s=40, zorder=4, label="正常观测")
    plt.scatter(x_pos[is_abnormal], y_val[is_abnormal], c="#e53935", s=70, zorder=5, label="超出±3σ异常")

    plt.xticks(x_pos, labels, rotation=45, ha="right", fontsize=9)
    plt.xlabel(args.xlab, fontsize=11)
    plt.ylabel(args.ylab, fontsize=11)
    plt.title(args.title, fontsize=13)
    plt.grid(alpha=0.4, linestyle=":")
    plt.legend(loc="best")
    plt.tight_layout()
    plt.savefig(args.out, dpi=args.dpi, bbox_inches="tight")
    plt.close()

    print(f"\n超出 ±3σ 的点：{int(is_abnormal.sum())} 个")
    for seq, val, day, bad in zip(x_pos, y_val, dates, is_abnormal):
        if bad:
            when = day.strftime("%Y-%m-%d") if day else "—"
            print(f"  #{seq} {when} 值={val:.3f} 偏离={(val - mean) / std:+.2f}σ")
    print(f"\n已保存：{args.out}")


if __name__ == "__main__":
    main()
