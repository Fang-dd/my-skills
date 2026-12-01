---
name: qc-notebook
description: 启动本地 Jupyter Server(8899) 与 Jupyter MCP Server(4040)，然后在网页 notebook 里读取 Excel 质控数据、用 Pillow 画出 Levey–Jennings 质控图（CL 与 ±1σ/±2σ/±3σ，标注超限点），内联显示并保存 PNG。Use when the user wants the QC chart drawn live inside a Jupyter notebook page, asks to start the local notebook + MCP stack, or wants the agent to operate an already-open notebook through MCP tools.
whenToUse: 用户要求"启动 8899 / 4040"、在网页 notebook 里画质控图/控制图、或让 agent 通过 mcp__jupyter__* 操作打开着的 notebook 时。
---

# 质控图 → 网页 notebook（8899 + 4040）

两个服务 + 两个 cell：Jupyter 提供文档与 kernel，MCP 把 cell 操作暴露成工具，图用 Pillow 画（**不用 matplotlib**，原因见 `references/troubleshooting.md`）。

## 本机常量

| 项 | 值 |
|---|---|
| conda 环境 | `C:\Users\Dell\.conda\envs\plasmid`（Python 3.12，含 notebook / jupyter-collaboration / pandas / Pillow / jupyter-mcp-server） |
| Jupyter | `http://127.0.0.1:8899`，token `0fce96512dee4e76`，根目录 `<workspace>` |
| MCP | `http://127.0.0.1:4040/mcp`，Bearer `7f3a9c2e5b8d4a16` |
| 默认文档 | `demo.ipynb` |
| DSH 插件 | `@local/dsh-mcp-jupyter`（`streamable-http` → 4040） |

## 第 1 步：起服务

```cmd
"C:\Users\Dell\.conda\envs\plasmid\python.exe" "C:\Users\Dell\.dsh\skills\qc-notebook\scripts\start_services.py"
```

脚本会先起 Jupyter（8899）并轮询 `/api/status`，**就绪后**才起 MCP（4040），再等端口监听。也可以拆开手动跑：

```cmd
"C:\Users\Dell\.conda\envs\plasmid\Scripts\jupyter-notebook.exe" --no-browser --port 8899 --ServerApp.ip=127.0.0.1 --IdentityProvider.token=0fce96512dee4e76 --ServerApp.root_dir="C:\Users\Dell\Documents\deepseek-harness\default-workspace"
```

```cmd
"C:\Users\Dell\.conda\envs\plasmid\python.exe" -m jupyter_mcp_server start --transport streamable-http --jupyter-url http://127.0.0.1:8899 --jupyter-token 0fce96512dee4e76 --document-id demo.ipynb --mcp-token 7f3a9c2e5b8d4a16 --port 4040 --host 127.0.0.1
```

检查 / 停止：

```cmd
... scripts\start_services.py --check
... scripts\start_services.py --stop
```

**顺序不能反**：MCP 启动时会立刻做 auto-enrollment，Jupyter 没起来就失败，且不会自愈，只能重启 MCP。

## 第 2 步：在 notebook 里写入并执行两个 cell

优先走 MCP 工具（需要插件已连接）：

1. `use_notebook(notebook_path="demo.ipynb")`（已连过会提示 `default` 已连接）；
2. `insert_execute_code_cell(cell_index=0, cell_source=<读取 cell>)`；
3. `insert_execute_code_cell(cell_index=1, cell_source=<画图 cell>)`。

用户没有开 MCP 时，也可以只做文件级：把 cell 写进 `.ipynb` 后让用户刷新页面。

### cell 1：读取数据

```python
import pandas as pd

PATH = r"C:\Users\Dell\Desktop\DSH\质控数据(7.28-11.30).xlsx"

sheet1 = pd.read_excel(PATH, sheet_name="Sheet1", header=None, names=["序号", "质控值", "日期序列号"])
sheet1["日期"] = pd.to_datetime(sheet1["日期序列号"], unit="D", origin="1899-12-30").dt.date
sheet1 = sheet1[["序号", "质控值", "日期"]]

sheet2 = pd.read_excel(PATH, sheet_name="Sheet2", header=None, names=["序号", "质控值"])

print("Sheet1:", sheet1.shape, "| 均值", round(sheet1["质控值"].mean(), 4),
      "| SD", round(sheet1["质控值"].std(), 4))
print("Sheet2:", sheet2.shape, "| 均值", round(sheet2["质控值"].mean(), 4),
      "| SD", round(sheet2["质控值"].std(), 4))
display(sheet1)
display(sheet2)
```

### cell 2：画图（Pillow，已封装成函数）

```python
import sys
sys.path.insert(0, r"C:\Users\Dell\.dsh\skills\qc-notebook\scripts")
from qc_chart_pil import render

stats = render(PATH, r"C:\Users\Dell\Documents\deepseek-harness\default-workspace\质控图.png")
print(stats)

from IPython.display import Image, display
display(Image(filename=stats["out"]))
```

同样的图也能在命令行出：

```cmd
"C:\Users\Dell\.conda\envs\plasmid\python.exe" "C:\Users\Dell\.dsh\skills\qc-notebook\scripts\qc_chart_pil.py" --input "C:\Users\Dell\Desktop\DSH\质控数据(7.28-11.30).xlsx" --out "质控图.png"
```

## 口径（默认，别擅自改）

1. **σ**：总体标准差 `ddof=0`；用户要样本标准差就传 `ddof=1` 并在结论里写明。
2. **异常判定**：只判超出 `±3σ`；Westgard（2-2s、R4s、4-1s、10x）要用户明确要求才加。
3. **历史数据**：只算 CL/σ，**不画进图**；要铺背景点属于另一套图，先确认。

参考值（`质控数据(7.28-11.30).xlsx`）：n=19、CL=4.7186、σ=0.1635、UCL=5.2090、LCL=4.2282、本期 17 点、超限 0 个。数值对不上说明数据或口径变了。

## 交付检查

- 终端/输出里的 CL/σ/UCL/LCL 与上下文一致；红点数 == 超限点数；
- 图内联显示出来了，中文标题和坐标轴正常、日期标签不重叠；
- 保存的 PNG 在磁盘上（默认 `质控图.png`，2200×900，300 dpi）；
- 提醒用户在页面里 `Ctrl+S` 存一次——notebook 被空文档覆盖过，会丢 cell。

## 常见问题

见 `references/troubleshooting.md`：matplotlib 卡死、端口被占（8888/8889）、token 不匹配、auto-enrollment 失败、kernel 卡在 busy 的处置。
