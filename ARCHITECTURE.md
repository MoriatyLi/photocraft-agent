# PhotoCraft Agent 架构

编辑链路：客户端 → `stdio.py`（MCP JSON-RPC）→ `editor.py`（目标、权限、请求号、版本、观察锁）→ `engine.py`（单个常驻 `photocraft-cli serve` 子进程）→ Rust 引擎。状态来自会话和文档检查，合成图来自引擎。辅助观测由 `vision.py`、`masks.py` 处理，不代替引擎修图。命令发现与写入权限分离：`audit.py` 和 `discovery.py` 提供状态相关目录，不自动授予写入权。

实验链路另起独立官方 `mcp` 进程。先用 `probe.py` 生成随机样本，返回真实图像块；`verify.py` 按像素验证响应并检查恢复。工具可回图、客户端可传图、模型读懂图像分开验收。不能把一次本地转发等同于原生客户端已通过。

## 写入原则

1. 单写入端确认会话、目标文档、目标图层、请求号、预期版本、命令及参数；无效、过期、重复冲突请求不得发往引擎。
2. 在同一串行边界执行、等候、观察。响应丢失或观察失败不自动重试写操作。先核对文档及任务状态，再读取同版本 PNG；进程状态不明时按已验证的快照恢复。原生 revision、路径或图层索引单独都不能充当稳定身份。
3. 工程快照与用户导出分离。分层工程要重新打开核对像素和编辑结构；交接、分支和恢复不得复用旧写入凭据。历史可合并，一个批次也能部分成功，禁止按命令数撤销。
4. 蒙版原始灰度、有效覆盖与最终合成是三类证据。分析标注尺寸、位深、区域和代理状态。输出超预算时明确降级或拒绝，不将插值图标为原尺寸。

## 从入口到像素

下列路径与行号均相对 [v0.10.0](https://github.com/storytold/photocraft/tree/8407d9ccb125af52944fca9d228383459f94aaef)。行号表示对应函数附近。

| 路径 | 角色与约束 |
|---|---|
| apps/photocraft-cli/src/lib.rs:556–595 | serve 在 stdio 或 loopback 承载一份 Headless；mcp 未指定 bridge 时构造独立 Headless。两个进程不共用文档。 |
| crates/automation/src/server.rs:765–785 | MCP render_preview 在独立模式返回文档合成图。bridge 模式返回窗口截图，不满足像素观察，不能替代本项目观察通道。 |
| crates/automation/src/rpc.rs:77–177、headless.rs:325–355 | JSON lines dispatch；每个请求前汇入已完成任务。wait=false 仅在支持异步的命令上返回 pending/job，其他命令仍同步。批次不是事务。 |
| crates/automation/src/workspace.rs:244、364 | 工作区文件能力与编辑命令授权不同。即使注册表显示 enabled，也可能禁止涉及隐式文件访问的路径，文件操作优先 doc.*。 |
| crates/engine/src/commands.rs:15、135–169、485；lib.rs:649、712 | CommandSpec 保存 id、菜单、快捷键、人类可读参数摘要、启用判定和实现；不是完整 JSON Schema。预检后还有状态准入和实际执行。应对未知参数和无效果分开验证。 |
| crates/engine/src/inspect.rs:10–67、jobs.rs:173、567、607；lib.rs:922、948 | 会话索引、文档 revision、任务标识、图层 id 分别处理。任务状态 running/done/failed/cancelled。编辑可按 coalesce 合并历史，不能按请求次数撤销。封装层需要独立逻辑版本和幂等键。 |
| crates/automation/src/headless.rs:220–307、files.rs:84–104 | 工作区分层持久化用 ZIP 字节；能完整承载文档的保存会更新路径、名称和保存标记。平面输出为副本。渲染则调用 compose::thumbnail，再编码 RGBA8 PNG。 |
| crates/compose/src/lib.rs:101、354–397 | Rust render(doc, rect) 可直接计算单一区域，标准自动化服务未暴露。缩略图可能来自代理：像素数 > 2²⁴、长边 / (2×预览边长) 取整 ≥ 2 且内容允许时。不能将预览作为全尺寸精修凭据。 |
| crates/format/src/lib.rs:148–157、manifest.rs:18；crates/compose/src/masks.rs:350–365 | 原生清单 v1 保存的原始蒙版与有效值分开。combined_mask 组合密度、羽化及矢量覆盖；若返回 None，需另检像素蒙版是否启用及其密度，不等于没有原始蒙版。智能滤镜蒙版另见 compose/src/filter_mask.rs。 |
| crates/automation/src/budgets.rs:13–45、security.rs:17–21 | 单次请求 1 MiB，回复 8 MiB，PNG 5 MiB，预览边长 ≤ 2048，源像素 ≤ 67,108,864，批次 ≤ 256 步。超额响应可能发生在写入之后，应先对账而非重放。 |

## 扩展优先顺序

原尺寸观察先通过引擎无损导出并在受限私有目录解码、裁切和分析，检查尺寸、位深、透明度、色彩和版本；不持有原尺寸像素时明确拒绝。若实测全幅开销或格式转换阻断验收，在独立上游分支增加只读、有限额的区域渲染和有效蒙版 RPC，复用 compose 而非另写滤镜。验证四角和中心裁片、跨瓦片边缘、矢量与像素蒙版叠加、禁用蒙版以及错误文档，使用同版本 CPU 全幅合成作参考。以上为接入建议，未编译或部署 Rust 改动。
