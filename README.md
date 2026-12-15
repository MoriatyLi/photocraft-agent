# PhotoCraft Agent

**Windows Alpha** · [功能清单](FEATURE_TODO.md) · [实测结果和复现步骤](docs/pilot-acceptance.md)。固定版 PhotoCraft 已验证受限 PSD 回改、保护区域自动曝光和多文档恢复。

可运行的 Windows alpha：通过 MCP 驱动真实 PhotoCraft 无界面引擎，不模拟点击、不截屏。每次可见编辑返回版本绑定的 PNG；大图预览标明缩放，区域观察返回 1:1 像素。

## 快速开始

1. 使用 [PhotoCraft v0.10.0](https://github.com/storytold/photocraft/tree/8407d9ccb125af52944fca9d228383459f94aaef) 的 `photocraft-cli`（提交 `8407d9ccb`），并安装 Python 3.12+。更高版本不能直接替换这个二进制。
2. 运行 `py -3 -m pip install -r requirements.txt`。优先使用虚拟环境。已有 Pillow 12 的 Windows 测试机可通过 Node 24+ 的 Zstd 回退运行，无需全局改动。
3. 参照 [Codex](examples/codex.toml) / [Antigravity](examples/antigravity-mcp.json) 配置。先接 `probe.py`，验证本客户端收到真实图片，再切换 `editor.py`。正式编辑时第三个参数传本地 RGB8 PNG、JPEG、受限 PSD 或 Pcraft 文件（单个文档，最多 36 MP）；不传则为合成色块。启动文件会先复制，编辑和导出不覆盖输入。
4. [视觉盲测与复现](docs/client-probe.md) | [API](docs/api-reference.md) | [兼容性](docs/compatibility.md) | [测试报告](docs/test-report.md)。

PowerShell 本地回归：

```powershell
$env:PHOTOCRAFT_CLI = 'D:\photocraft-cli.exe'
py -3 -B audit.py $env:PHOTOCRAFT_CLI
py -3 -B -m unittest discover -v
```

## 用 Codex CLI 修一张照片

在仓库目录使用 PowerShell。先安装 Codex CLI，按上面的步骤准备 .venv，或使用 [release.ps1](release.ps1) 安装的本机环境。启动脚本优先选择 release 环境，也可传 -Python 和 -Cli 指定可执行文件。仅覆盖本次会话的 MCP 设置。已测试 Codex CLI 0.177.4。

```powershell
.\Start-PhotoCraft.ps1 -Check
.\Start-PhotoCraft.ps1
```

第一条只检查配置。第二条启动 Codex，默认使用随机合成图。可以对它说“请用 photocraft_agent 调用 inspect_document，描述四个象限的颜色。复制图层，添加曲线提亮中间调，对照前后预览，导出 demo.pcraft 和 demo.png。”

要处理指定文件，请另开会话。以下路径是示例。仅在允许当前模型接收预览时使用。编辑器只在启动时接收一个输入路径，输出位于仓库的 local/session-随机编号/output。换图时重新启动。使用 RAW 时通过 -Python 指定已安装 requirements-raw.txt 的环境。

```powershell
.\Start-PhotoCraft.ps1 -Photo 'D:\Photos\example.jpg'
```

## 范围

- Codex CLI、Antigravity CLI 和 Antigravity 桌面版分别通过三轮合成图片盲测。
- 适配器现在开放 63 个受控编辑命令，包括跨图层修复、图层分组和显式移动、任意角旋转、有界仿射与四角透视、联动蒙版整数变换，及带贝塞尔曲线和布尔运算的复合矢量蒙版。支持嵌套空白层取样、多层移动、剪贴与颜色叠加、分组和调整层矢量蒙版、受限带蒙版透视与网格形变。见[扩展参数和验证记录](docs/extension.md)。七类新增调整层可回改；Camera Raw 已对外约束 49 个公开字段，已验证各主要功能组。
- 查到引擎命令**不等于**能从编辑入口安全执行。可分别读取原始蒙版和由原生引擎求得的单层蒙版覆盖度；另可读智能滤镜栈的实际蒙版混合权重；最终合成及高级工具仍需更多验证，见 [能力审计](docs/capability-audit.md)、[覆盖表](docs/coverage.csv) 和 [已知限制](docs/known-issues.md)。
- 原片、工程、测试图和调试日志留在 `.gitignore` 中的本地目录；切勿仅凭部署在本机，就默认外部模型不会接收到预览。

其他入口：[任务状态](TASK_STATE.md) · [架构](ARCHITECTURE.md) · [路线图](ROADMAP.md) · [功能拓展待办](FEATURE_TODO.md) · [正式验收](docs/acceptance.md)。
