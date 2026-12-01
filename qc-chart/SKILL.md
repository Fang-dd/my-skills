---
name: qc-chart
description: 用 Excel 中的质控数据生成 Levey-Jennings 质控图（PNG，300 dpi）：以历史批次计算中心线与 ±1σ/±2σ/±3σ 控制限，画出本期检测点并标出超出 ±3σ 的异常点。Use when the user asks for 质控图 / 控制图 / L-J 图，or wants lab QC measurements plotted against a historical baseline.
whenToUse: 用户提供含"本期检测"与"历史数据"两个表的 Excel（或同构数据），要求出质控图、控制图、超出控制限的点，或把检测值对着历史基线画趋势。
---

# 质控图（Levey–Jennings）

一张图 + 一段基线结论：历史数据只用来定中心线和控制限，本期检测值画成折线并标出超限点。

## 原始任务：质控数据(7.28-11.30).xlsx → 质控图.png

本技能就是为这一份数据封装的，数据已随技能打包在 `assets/质控数据(7.28-11.30).xlsx`，**零参数即可复现交付图**：

```bash
python <skill>/scripts/qc_chart.py --check --out 质控图.png
```

`--check` 会与原始交付结果逐项核对，应当全部"一致"：

| 项目 | 记录值 |
|---|---|
| 基线批数 n | 19（Sheet2） |
| 中心线 CL | 4.7186 |
| 标准差 σ（ddof=0） | 0.1635 |
| UCL (+3σ) | 5.2090 |
| LCL (−3σ) | 4.2282 |
| 本期点数 | 17（Sheet1，2026-07-28 ～ 2026-11-30） |
| 超出 ±3σ | 0 个 |

输出 PNG 与 `assets/preview.png` 应当逐字节一致（SHA-256 `ACD299E5…FC8FA4F`）。若对不上，说明数据、口径或绘图参数被改过。

## 数据约定

- **本期表**（默认 `Sheet1`）：A 列序号、B 列检测值、C 列日期。日期常见是 Excel 序列号（如 `46231`），也可能是日期单元格，脚本两种都认。
- **历史表**（默认 `Sheet2`）：B 列历史值。历史值**不画进图**，只参与计算。
- 列位置不同就用 `--col-value`、`--col-date`、`--hist-col` 调整；先读一眼表确认，不要猜。
- 历史表若含重复值或多表拼接痕迹，先向用户确认要不要原样计入（会改变 σ）。

## 怎么跑

默认口径（总体标准差 `ddof=0`、±3σ 判异常）就是最常见的实验室做法：

```bash
# 复现原始交付
python <skill>/scripts/qc_chart.py --check --out 质控图.png

# 换一份数据（同样的表结构）
python <skill>/scripts/qc_chart.py \
  --input 新数据.xlsx --new-sheet Sheet1 --hist-sheet Sheet2 \
  --out 新图.png
```

`--input` 省略时：先用当前目录下的 `质控数据(7.28-11.30).xlsx`，没有则用技能自带的 `assets/` 那份。

参数：`--ddof 1` 改样本标准差；`--title/--xlab/--ylab` 改文案；`--dpi` 默认 300；`--figsize` 默认 `16,6`；`--check` 只对内置数据集、ddof=0 有意义。

脚本会打印 `n / CL / σ / UCL / LCL / 超限点数 / 超限点明细`，并保存 PNG（`bbox_inches="tight"`，实际像素通常大于 16in×6in×300dpi）。

## 必须与用户对齐的三个口径

1. **σ 口径**：`ddof=0`（总体）还是 `1`（样本）——数值不同，UCL/LCL 会差一点。默认 0，用户没说的话按 0 做并在结论里写明。
2. **异常判定**：默认只判"超出 ±3σ"。若要 Westgard 多规则（2-2s、R4s、4-1s、10x），需另行扩展，别默认加上。
3. **历史数据用途**：只算基线，不当背景点画。用户若要"历史点铺在背景上"，那是另一套图，先确认再改。

## 交付前检查

- 终端打印的 CL/σ/UCL/LCL 与用户上下文一致；
- 红点数 == 打印的超限点数；
- 用图片工具打开 PNG 看一眼：中文标题/坐标轴正常（乱码说明字体没生效）、横轴日期标签不重叠；
- 用户指定路径写入工作区外时，先确认有写权限，再复制到目标路径。

## 环境

脚本需要 `numpy`、`pandas`、`matplotlib`、`openpyxl`。DSH 自带的 Python 通常**没有 matplotlib**，要先找一个能 `import matplotlib` 的解释器；本机的实测结论和排查步骤见 `references/environment.md`。
