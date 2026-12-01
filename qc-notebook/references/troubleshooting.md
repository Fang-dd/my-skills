# 排障

## matplotlib 在 kernel 里卡死（本机实测）

现象：`import matplotlib` / `plt.subplots()` 都正常，**一进入绘制（`fig.canvas.draw()` / `savefig`）就卡住**；kernel 一直 `busy`，`interrupt` 无效；Windows 事件日志留下 `APPCRASH`，异常码 `0xC06D007F`，故障模块 `KERNELBASE.dll`（未处理的 C++ 异常，WER 弹窗阻塞进程）。

- 环境：conda-forge `matplotlib-base 3.11.2 py312hf9659c1_1`；降到 **3.10.9** 后命令行能画（`plt.plot` + `savefig` 打印 `ok`）。
- 但在 **Jupyter kernel 里仍然卡**，命令行同版本正常，未能定位到单一原因。
- 结论：**不要在本环境的 notebook 里用 matplotlib 画图**。本技能统一用 Pillow（`scripts/qc_chart_pil.py`），同一个 kernel 里 1 秒内出图。
- 要恢复 matplotlib：建议新建干净环境重装，而不是继续在 plasmid 里折腾。

## 端口不是 8899

直接敲 `jupyter notebook` 会用默认配置：端口 8888（被占则 8889）、根目录是当前目录、**随机 token**，和本技能的常量全对不上。必须显式带上 `--port=8899`、`--IdentityProvider.token=...`、`--ServerApp.root_dir=...`。

判断当前跑的是哪个：

```cmd
netstat -ano | findstr LISTENING | findstr "8899 4040 8888 8889"
```

## MCP 报 `Auto-enrollment result: Failed to connect`

说明启动 MCP 时 Jupyter 不在 8899（或 token 不对）。**MCP 不会自愈**：按 `Ctrl+C` 停掉，确认 `http://127.0.0.1:8899/api/status` 带 token 返回 200，再重启 MCP。

## kernel 一直 busy、Ctrl+C 无效

绘制类调用卡在原生代码里时，`interrupt` 常常没反应。处置：

1. `mcp__jupyter__restart_notebook(notebook_name="default")`，或页面上 Kernel → Restart；
2. 重启后变量会丢，需要重跑 cell 1（读取数据）；
3. 仍不恢复就重启整个 Jupyter 窗口。

## notebook 内容莫名变空

`demo.ipynb` 被空文档覆盖过两次。RTC 会自动保存，但换 server / 重开文档时可能把空状态写盘。缓解：

- 每次写完内容让用户 `Ctrl+S`；
- 改文件前先确认页面里没有同名的空 notebook 开着；
- 备份：`.ipynb_checkpoints\demo-checkpoint.ipynb` 常留有旧版本。

## 沙箱启动的服务有副作用

在 DSH 的沙箱里（例如作为后台作业）启动的 Jupyter/MCP，其 kernel 继承沙箱限制，写 `C:\Users\Dell\.matplotlib` 等路径会被拒，表现同样是"卡住"。**服务应由用户在自己的终端启动**（或用 `start_services.py` 在普通终端里跑）。
