# 运行环境（Windows 实测）

## 先找解释器

按顺序试，第一个能同时 `import pandas, matplotlib, openpyxl` 的即可用：

1. `load_workspace_dependencies` 给出的 Python —— 自带 numpy / pandas / openpyxl / Pillow，**通常没有 matplotlib**；
2. `py -0p` 列出的解释器，以及 `%USERPROFILE%\.conda\envs\*`、`C:\ProgramData\miniconda3` 等 conda 环境；
3. 用户明确指定的 Python。

探测命令：

```powershell
& $py -c "import sys; print(sys.version.split()[0]); import matplotlib, pandas, openpyxl; print(matplotlib.__version__, pandas.__version__, openpyxl.__version__)"
```

## 本机（Dell 这台）的实测结论

| 环境 | 状态 | 说明 |
|---|---|---|
| DSH 运行时 Python 3.12 | ✗ | 无 matplotlib；且**无外网**，`pip install` 连 PyPI 超时 |
| `~/.conda/envs/plasmid` | ✗ | 组件齐全（mpl 3.11.2 + pandas 3.1.1 + openpyxl），但 matplotlib 3.11.2 解析字体名报 `ParseException: Expected end of text, found '-'`，`canvas.draw()` 直接卡死 |
| `~/.conda/envs/PyCharmMiscProject` | ✓ | mpl 3.9.2 + pandas 2.3.1 + numpy 2.0.2，**缺 openpyxl** |
| `~/.conda/envs/myproject` | ✗ | mpl 3.9.4，缺 pandas |

可用组合：

```powershell
# openpyxl 是纯 Python 包，可从 DSH 运行时拷一份给缺包的环境
$src = "<dsh python>\Lib\site-packages"
Copy-Item "$src\openpyxl" -Destination .pylibs -Recurse
Copy-Item "$src\et_xmlfile" -Destination .pylibs -Recurse

$env:PYTHONPATH = (Resolve-Path .pylibs)
$env:MPLCONFIGDIR = (Resolve-Path .mplcache)   # 字体缓存写工作区，避免写用户目录被拦
& "$env:USERPROFILE\.conda\envs\PyCharmMiscProject\python.exe" qc_chart.py --input ... --out ...
```

## 常见故障

- **保存 PNG 到工作区外时进程卡住**：沙箱拦写入并等待授权。先生成到工作区，再单独复制到目标路径。
- **中文变方框**：`font.sans-serif` 里没有可用中文字体。确认 `C:\Windows\Fonts\msyh.ttc` 存在，或把 `SimHei` 加进列表。
- **`plt.show()` 报 `FigureCanvasAgg is non-interactive`**：无界面环境正常现象，只保存不弹窗即可。
- **日期轴标签是 46231 这样的数字**：源表日期列是 Excel 序列号，按 `unit='D', origin='1899-12-30'` 转换；脚本已内置。
- **没有 matplotlib 且不能联网**：可退回 Excel 原生图表（openpyxl LineChart）出图，或让用户在其本机环境装 `matplotlib`。
