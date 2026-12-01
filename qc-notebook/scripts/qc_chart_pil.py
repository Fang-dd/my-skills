"""Levey-Jennings QC chart rendered with Pillow (no matplotlib).

Why Pillow: the `plasmid` conda env has a matplotlib build that hangs/crashes
inside the Jupyter kernel on this machine (0xC06D007F). Pillow renders the same
chart reliably and works both in a plain CLI and in a notebook kernel.

Programmatic use (notebook cell):

    import sys
    sys.path.insert(0, r"C:\\Users\\Dell\\.dsh\\skills\\qc-notebook\\scripts")
    from qc_chart_pil import render
    stats = render(r"C:\\path\\qc.xlsx", r"C:\\path\\qc.png")
    from IPython.display import Image, display
    display(Image(filename=stats["out"]))

CLI:

    python qc_chart_pil.py --input qc.xlsx --out qc.png
"""

from __future__ import annotations

import argparse
import datetime as dt
import statistics
from pathlib import Path

FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
)


def _font_path() -> str:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError("找不到中文字体（msyh.ttc / simhei.ttf / simsun.ttc）")


def _to_date(value):
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, (int, float)) and 20000 < value < 80000:
        return (dt.datetime(1899, 12, 30) + dt.timedelta(days=float(value))).date()
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return dt.datetime.strptime(value.strip(), fmt).date()
            except ValueError:
                continue
    return None


def render(
    input_xlsx: str | Path,
    out_png: str | Path,
    sheet_new: str = "Sheet1",
    sheet_hist: str = "Sheet2",
    ddof: int = 0,
    title: str = "质控控制图（基于历史基线）",
    figsize: tuple[int, int] = (2200, 900),
    verbose: bool = True,
) -> dict:
    """Draw the chart and return the numbers that were used."""
    import pandas as pd
    from PIL import Image, ImageDraw, ImageFont

    input_xlsx, out_png = Path(input_xlsx), Path(out_png)

    df_new = pd.read_excel(input_xlsx, sheet_name=sheet_new, header=None)
    df_hist = pd.read_excel(input_xlsx, sheet_name=sheet_hist, header=None)

    # 本期：A=序号、B=值、C=日期（可选）
    vals = pd.to_numeric(df_new[1], errors="coerce")
    keep = vals.notna()
    vals = vals[keep].astype(float).tolist()
    if not vals:
        raise ValueError(f"{sheet_new} 没有可用的数值列（第 2 列）")
    seqs = pd.to_numeric(df_new[0], errors="coerce")[keep].astype(int).tolist()
    if df_new.shape[1] >= 3:
        dates = [_to_date(v) for v in df_new[2][keep]]
    else:
        dates = [None] * len(vals)
    labels = [(d.strftime("%m-%d") if d else str(s)) for d, s in zip(dates, seqs)]

    # 历史：只算 CL / σ，不画
    hist = pd.to_numeric(df_hist[1], errors="coerce").dropna().to_numpy(dtype=float)
    if hist.size < 2:
        raise ValueError(f"{sheet_hist} 有效数值少于 2 个")
    cl = float(hist.mean())
    sd = float(hist.std(ddof=ddof))
    ucl, lcl = cl + 3 * sd, cl - 3 * sd
    bad = [v > ucl or v < lcl for v in vals]

    if verbose:
        print(f"基线 n={hist.size}  CL={cl:.4f}  σ={sd:.4f}  UCL={ucl:.4f}  LCL={lcl:.4f}")
        print("本期 n=", len(vals), " 超出 ±3σ：", sum(bad),
              [f"#{seqs[i]} {labels[i]}={vals[i]}" for i, b in enumerate(bad) if b])

    W, H = figsize
    L, R, T, B = 150, 300, 100, 190
    pw, ph = W - L - R, H - T - B
    ymin = min(min(vals), lcl) - 1.2 * sd
    ymax = max(max(vals), ucl) + 1.2 * sd

    def ypx(v):
        return T + (ymax - v) / (ymax - ymin) * ph

    def xpx(i):
        return L + (i + 0.5) * pw / len(vals)

    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    font = _font_path()
    f_t, f_l, f_s = ImageFont.truetype(font, 38), ImageFont.truetype(font, 26), ImageFont.truetype(font, 22)

    def hline(y, color, width, dash=None, gap=None):
        if dash is None:
            d.line([(L, y), (W - R, y)], fill=color, width=width)
            return
        x = L
        while x < W - R:
            d.line([(x, y), (min(x + dash, W - R), y)], fill=color, width=width)
            x += dash + gap

    for k in range(6):
        v = ymin + (ymax - ymin) * k / 5
        y = ypx(v)
        hline(y, "#eeeeee", 1)
        d.text((L - 14, y - 13), f"{v:.2f}", font=f_s, fill="#666666", anchor="ra")

    hline(ypx(cl), "#c82423", 3)
    hline(ypx(cl + sd), "#289b28", 2, 18, 12)
    hline(ypx(cl - sd), "#289b28", 2, 18, 12)
    hline(ypx(cl + 2 * sd), "#2060c0", 2, 26, 14)
    hline(ypx(cl - 2 * sd), "#2060c0", 2, 26, 14)
    hline(ypx(ucl), "#d4a000", 3, 8, 10)
    hline(ypx(lcl), "#d4a000", 3, 8, 10)

    for y, text, color in [
        (ypx(ucl), f"+3σ {ucl:.3f}", "#d4a000"),
        (ypx(cl + 2 * sd), f"+2σ {cl + 2 * sd:.3f}", "#2060c0"),
        (ypx(cl + sd), f"+1σ {cl + sd:.3f}", "#289b28"),
        (ypx(cl), f"CL {cl:.3f}", "#c82423"),
        (ypx(cl - sd), f"-1σ {cl - sd:.3f}", "#289b28"),
        (ypx(cl - 2 * sd), f"-2σ {cl - 2 * sd:.3f}", "#2060c0"),
        (ypx(lcl), f"-3σ {lcl:.3f}", "#d4a000"),
    ]:
        d.text((W - R + 8, y - 13), text, font=f_s, fill=color, anchor="la")

    pts = [(xpx(i), ypx(v)) for i, v in enumerate(vals)]
    d.line(pts, fill="#555555", width=3)
    for i, (x, y) in enumerate(pts):
        r = 12 if bad[i] else 9
        d.ellipse([x - r, y - r, x + r, y + r],
                  fill="#e53935" if bad[i] else "#222222", outline="white", width=2)

    for i, text in enumerate(labels):
        tw = int(f_s.getlength(text)) + 12
        tmp = Image.new("RGBA", (tw, 40), (255, 255, 255, 0))
        ImageDraw.Draw(tmp).text((6, 2), text, font=f_s, fill="#444444")
        rot = tmp.rotate(45, expand=True, resample=Image.BICUBIC)
        x = xpx(i)
        img.paste(rot, (int(x - rot.width / 2), H - B + 16), rot)
        d.line([(x, H - B), (x, H - B + 12)], fill="#999999", width=2)

    d.line([(L, T), (L, H - B)], fill="#333333", width=2)
    d.line([(L, H - B), (W - R, H - B)], fill="#333333", width=2)
    d.text((W / 2, 40), title, font=f_t, fill="#111111", anchor="mm")
    d.text((W / 2, H - 18), "检测日期（月-日）", font=f_l, fill="#333333", anchor="mm")
    d.text((44, T + ph / 2), "检测值", font=f_l, fill="#333333", anchor="mm")

    legend = [("CL (Mean)", "#c82423", None), ("±1σ", "#289b28", (18, 12)),
              ("±2σ", "#2060c0", (26, 14)), ("±3σ (UCL/LCL)", "#d4a000", (8, 10)),
              ("正常观测", "#222222", "dot"), ("超出±3σ", "#e53935", "dot")]
    bx, by = L + 24, T + 16
    d.rectangle([bx, by, bx + 330, by + 34 * len(legend) + 16], fill="white", outline="#cccccc", width=2)
    for k, (name, color, style) in enumerate(legend):
        yy = by + 30 + 34 * k
        if style == "dot":
            d.ellipse([bx + 20, yy - 9, bx + 38, yy + 9], fill=color)
        elif style is None:
            d.line([(bx + 16, yy), (bx + 70, yy)], fill=color, width=3)
        else:
            x = bx + 16
            while x < bx + 70:
                d.line([(x, yy), (min(x + style[0], bx + 70), yy)], fill=color, width=2)
                x += style[0] + style[1]
        d.text((bx + 84, yy - 13), name, font=f_s, fill="#333333")

    img.save(out_png, dpi=(300, 300))
    if verbose:
        print("已保存：", out_png, f"({W}x{H})")

    return {
        "n_hist": int(hist.size), "cl": cl, "sd": sd, "ucl": ucl, "lcl": lcl,
        "n_new": len(vals), "outliers": int(sum(bad)), "out": str(out_png),
        "ddof": ddof, "sheet_new": sheet_new, "sheet_hist": sheet_hist,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Pillow 版 Levey-Jennings 质控图")
    p.add_argument("--input", required=True, help="Excel 路径（含本期表与历史表）")
    p.add_argument("--out", default="质控图.png")
    p.add_argument("--new-sheet", default="Sheet1")
    p.add_argument("--hist-sheet", default="Sheet2")
    p.add_argument("--ddof", type=int, choices=(0, 1), default=0)
    p.add_argument("--title", default="质控控制图（基于历史基线）")
    args = p.parse_args()
    stats = render(args.input, args.out, args.new_sheet, args.hist_sheet, args.ddof, args.title)
    print(stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
