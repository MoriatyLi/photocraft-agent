# Windows 续验说明

2026-12-15 在 Windows x64、Python 3.12 和 PhotoCraft CLI 0.10.0（8407d9ccb）上复测。前四项见[扩展记录](extension.md)。照片、绝对路径和运行日志仅保存在本机。

## 实测结果

- 联合回归指定两张获准样本、--soak 和 --desktop-exe。131 项全部通过，0 跳过，耗时 196.299 秒，联合命令退出码 0。Windows 高精度计时修复后超时用例另行连续通过 25 次。评分 PNG 的压平告警白名单拒绝未知警告和混合警告。
- IO-01 通过。两个新进程分别打开 PSD，在第一个进程回改曲线黑点至 10、滤镜半径至 7、像素蒙版密度至 65%，再导出。第二个进程验证参数。目标宿主为 PhotoCraft，未在 Photoshop 验证。
- AUTO-01 通过。合成图覆盖候选预算、无改善、失败回退和检查点恢复。实拍 JPEG 目标 145，在 −0.5、+0.5、+1 EV 中选择 +1。平均亮度绝对误差 30.6424 降至 7.6620。左上角宽高各四分之一范围逐像素一致，原件摘要一致。
- SESSION-01 通过。四项测试覆盖文档路由、锁冲突、旧版本及重复请求、暂停重启、未完成写入和快照篡改。
- COV-01 通过。运行时 918 个命令中 63 个受限、855 个未支持。632 行菜单含 631 个唯一 ID，488 行引擎、25 行外壳、119 行界面分派。
- DESK-01 通过。PhotoCraft 桌面编辑合成工程，反相、保存、关闭后，后台 resume 确认像素已变，版本为 3。Antigravity 桌面版 2.40.0、Gemini 4 Neon High 在独立项目中调用了三次 next_pair 和三次 answer。每轮两张 PNG，界面最终得分 3/3，探针逐像素恢复且三轮独立判定均为真。正式 R02 的图层改名和蒙版修改仍需另测。
- PERF-01 通过。无窗口 24 MP 合成图代理 1536 × 1024，8 次渲染中位数 375.5 ms，峰值工作集 292.2 MiB。200 轮选区、填充、渲染与恢复的第 95 百分位为 11.5 ms。监控服务关闭后仍可编辑。取消异步半径 40 的高斯滤镜后，历史、版本、图层、选区状态与全图像素一致。
- 桌面 CPU/GPU 对照在相同的 6000 × 4000 合成图上各执行 8 轮矩形选区和填色。Microsoft Basic Render Driver 软件画布启动 1147.7 ms，编辑中位数 1944.65 ms，峰值工作集 766.4 MiB。AMD Radeon 780M Vulkan 画布启动 2266.9 ms，首轮 2909.1 ms，8 轮中位数 83.0 ms，峰值工作集 1735.3 MiB。两次导出均与独立参考逐像素一致。计时覆盖桌面 RPC 往返，不代表 GPU 内核耗时。两端以 help.systemInfo 核实实际画布，命令行无窗口模式仍使用 CPU。
- REL-01 部分通过。本机独立环境离线安装 13 项检查通过。卸载保留交接数据库，复装后 13 项再次通过，仍需另一台干净 Windows 宿主验证安装和客户端接入。
- RAW-01 通过。rawpy 0.25.1 经 LibRaw 读取 Canon CR3 的 5999 × 3999 单平面传感器阵列，白电平 16383。16 位显影，量化到 sRGB 8 位编辑。相机与日光白平衡系数和输出均不同，PNG 导出色彩标记有效，RGB 与显影量化图逐像素一致，原件 SHA-256 未变。直接用固定 CLI 打开同一原片只能读取内嵌 JPEG。其他相机格式尚未实测。

## 一次回归

从本分支的独立工作目录运行。先设置固定版 CLI。真实照片仅在明确指定两个本地路径时参与测试，全程不需要外部模型。

```powershell
$env:PHOTOCRAFT_CLI = 'D:\photocraft-cli.exe'
py -3.12 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements-raw.txt
& $python -B acceptance_run.py $env:PHOTOCRAFT_CLI --soak
```

增加 `--approved-raw <RAW路径> --approved-jpeg <JPEG路径>` 可运行两项实拍回归。结果写入 local/accept-随机编号/report.json。退出码 1 表示失败，2 表示跳过用例或未执行长测，0 表示自动部分完成。人工交接、干净机、外部宿主、GPU 是否实际参与运算仍需单独判断。不要把检测输出或原片提交到仓库。

| 待办 | 实现入口 | 核验要点 |
|---|---|---|
| RAW-01 | interchange.develop、test_pilots.Pilot.test_sensor | rawpy 读取单平面传感器阵列，记录白电平、相机白平衡，16 位显影后量化到 RGB8 并嵌入 sRGB。比较日光与相机白平衡、导出配置、输入 SHA-256。缺少解码器时直接失败。未开放原生 RGB16 编辑 |
| IO-01 | editor.py 启动接受 PSD，export_document 接受 .psd | 目标为固定版 PhotoCraft。检查平坦像素图层、像素蒙版、曲线、嵌入智能对象及高斯滤镜。分开验证回读合成、原始蒙版和参数回改。组、剪贴、矢量蒙版、图层效果等拒绝导出。保留原生工程，不承诺 Photoshop 兼容 |
| AUTO-01 | auto_exposure | 传 document、revision、layer、request、target、protect、candidates。目标为整图平均亮度 1–254，protect 为 [] 或一块 [x,y,width,height]。最多 5 个非零曝光值，范围 ±2 EV。全尺寸逐像素保护，差异或异常拒绝。仅严格改善时切换到候选，并返回恢复检查点。上限 8 MP，要求不透明合成图。评分只衡量亮度目标 |
| SESSION-01 | workspace.py | 启动时指定 CLI、专用空目录和 1–4 个文件。重启只给 CLI 和同一目录。list_documents 获取新身份，所有其他工具显式传 document。每文件独立引擎，串行调度。SQLite 排他锁、先登记请求、成功后提交快照，断电未决项不重放。禁止使用外部提供或被篡改的会话目录，摘要只能识别内容改变。重开重置原生撤销栈，大图渲染校验仍为代理分辨率 |
| COV-01 | test_inventory.py、[菜单明细](menu-routes.csv) | 固定注册表 918 个 ID 与 632 行菜单交叉检查。预期 63 个受限入口，其余 855 个不能通过编辑工具执行。静态分派与运行时验证分开记录 |
| PERF-01 | soak.py | 200 次选择、填充、观察和撤销，另跑 24 MP 基准及取消和超时检查。Windows GPU 计数器按进程筛选，缺失或空闲均不能推断 GPU 后端通过。传入 --desktop-exe 指向配套的 photocraft.exe 可运行独立的 desktop_bench.py，限定已测二进制、临时配置和合成输入，后端降级会报错。保留已有 1536 长边代理、36 MP 输入、60 秒 RPC 超时，不外推到生产负载 |
| DESK-01 | desktop_check.py | 见下方独立桌面流程 |
| REL-01 | release.ps1 | 见下方固定安装与移除流程 |

## 桌面与交接

在 Antigravity 桌面版的独立测试工作区仅加载合成盲测配置，按 [原三轮测试](client-probe.md) 依次完成 next_pair 与 answer。记录客户端版本、接收图片情况及三轮判断。local/desktop 下的 JSON 仅包含匿名结果，不能单凭它认定桌面通过。请勿接入真实照片。

另行运行 `python desktop_check.py <CLI> prepare`。在 PhotoCraft 桌面打开它输出的交接副本，做一次可见编辑，保存并关闭。运行同一命令，将 prepare 改为 resume，核对恢复后图像和版本。中断时用 status 找回副本，放弃时用 cancel_handoff。另可在 prepare 和 resume 两次命令均追加 --masked，将顶层改名 DesktopMask 并反相其像素蒙版，验证恢复后的蒙版、滤镜和旧请求拒绝。此演示使用独立目录，保留工程，不会覆盖之前的演示。

## 独立安装

在干净 Windows x64 上使用 Python 3.12、Node 24+ 和已核验的 CLI，执行 `.\release.ps1 -Cli $env:PHOTOCRAFT_CLI`。也可传 -Python 指定解释器，传 -Wheels 指定离线轮子目录。脚本核对二进制和 Pillow 12.3.0 的 SHA-256，使用 Node 内置 Zstd。此最小安装不含 RAW 扩展或可选的 BLAKE3 瓦片检查。通用依赖安装仍走 install.ps1。生成的 probe.toml 和 probe.json 只含合成探针，不改用户设置。

核验客户端接入后先移除测试客户端中的探针配置，再运行 `.\release.ps1 -Uninstall`。仅删除有归属标记的 local/win312-pilot 运行环境，保留会话、工程及日志。核对移除结果后方可登记干净机证据。
