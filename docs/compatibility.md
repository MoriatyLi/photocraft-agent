# 固定引擎与上游接入审查

2026-12-14 · 角色 01 · 只审查源码和合成样本，不构成客户端视觉、真实照片或发布验收。

## 基线与迁移

- [上游 v0.10.0](https://github.com/storytold/photocraft/tree/8407d9ccb125af52944fca9d228383459f94aaef) 解析至 `8407d9ccb125af52944fca9d228383459f94aaef`。独立 Git 副本包含该版本全部 1,372 个 Rust 文件，并核查了下列关键路径；未声称逐项验收全部命令。Windows CLI 回报 `0.10.0 (8407d9ccb, 2026-10-18)`，本次文件 SHA-256 为 `109a13782578b03f56d7f3180b3729d9555ece5e936baeb5672ec2dcb28fbf51`。哈希用于复现实验，不是签名或可复现编译证明。
- 检查时 [main](https://github.com/storytold/photocraft/tree/86c5a87da9730abcc08ec4a1f1428e8b72124aa5) 工作区版本为 0.24.6，区别于 [v0.24.6 标签](https://github.com/storytold/photocraft/tree/3d66f4ef4448acd3ff969884df052d4b8cacf2f7)。新版本的 [MCP 文档](https://github.com/storytold/photocraft/blob/86c5a87da9730abcc08ec4a1f1428e8b72124aa5/docs/mcp.md) 支持显式 `--headless`、多个读取根、GPU 选择；在启用实验性 AI-MCP 的构建中不指定 headless 可能连接桌面。引擎拆分出 engine-core、engine-paint、engine-vector，多个格式和色彩依赖迁到 craft-libs。只做源码对照，未运行新版本。
- 固定版 CLI 的 `mcp` 自带无窗口引擎，实测传 `--headless` 报 unknown flag。生产路径用 `serve` + stdio，不用端口。未知版本默认拒绝，不猜测参数；新版本另做适配器，在隔离样本上重复命令、预览、权限、蒙版、持久化、取消及恢复测试后再启用。

## 独立实测 UP01（固定版 serve）

在临时读写根内用 doc.new 生成 2310×500 的空白测试文档，不打开用户文件。

1. methods 返回 18 项；空文档会话 engine.commands 返回 918 项。这不是功能或参数覆盖率。
2. doc.render 默认 1024×222；maxSide=0 和 2049 都因预览最大边长失败。maxSide=256 时，分别不传区域、附加 region=[100,100,150,100]、附加 x/y/width/height，三次均为 256×55，相同 PNG 哈希前缀 b141ba24840c。区域字段被忽略，不是原尺寸裁片。
3. doc.save 导出 PNG 保持 2310×500，session.list 路径仍为空；保存 .pcraft 后名称和路径变为快照文件名，revision 仍是 1。观察快照不应代表用户显式保存，也不能把路径当稳定身份。
4. batch[新建图层, 不存在的命令, 新建图层] 返回 completed=1、failed=1，历史保留 Open、New Layer，第三步未执行。部分成功需纳入新状态。
5. 高斯模糊 radius=12、wait=false 返回 pending=true；jobs.list 显示 running；按 job id 调用 jobs.cancel 后状态 cancelled。本次 jobs.document=1 而 session.active=0，不能将内部文档标识当索引。

## 独立实测 UP06（原生引擎，不等于封装验收）

144×96 合成 RGB8 测试样本，以每像素 `[(2x+3y)%256,(3y+7x)%256,(x+9y)%256]` 生成输入。所有编辑发往同一常驻 serve；按解码 RGB 对比 13,824 个像素。未发送真实照片。相关源码：`crates/engine/src/adjust_params.rs`、`lens_cmds.rs`、`smart_cmds.rs:1073,1360`。

- 逐一创建曲线调整层，参数 points、red、green、blue 均使用 [[0,0],[128,166],[255,255]]，分别改变 13,822、13,610、13,611、13,630 个像素；每次按实际历史恢复后差异为零。points+red+blue 合并传入、单独 green 两个控制点也成功。采用 2–19 个 [x,y] 整数对，0–255，x 严格升序。
- 转为智能对象后像素不变。以下 Camera Raw 参数单独应用均出现实际像素变化，能读回原参数，逐次撤销均恢复到零差异。前 22 个标量混合小数一次调用也成功。范围来自命令元数据，不代表引擎会严格拒绝越界。

| 注册表标量范围 | 实测参数和值 |
|---|---|
| −100…100 | temperature=24、tint=30、contrast=32、highlights=−37、shadows=42、whites=−34、blacks=28、texture=43、clarity=38、dehaze=17、vibrance=27、saturation=33、curveHighlights=22、curveLights=26、curveDarks=17、curveShadows=32、vignetteAmount=−33 |
| −5…5 EV | exposure=0.35 |
| 0…100 | noiseLuminance=40、noiseColor=50、grainAmount=40 |
| 0…150 | sharpenAmount=65 |

另外实测 pointCurve=[[0,0],[128,168],[255,255]]、hslSat=[10,15,30,35,15,20,30,10]、gradeShadows={hue:210,sat:40,lum:0} 有效。其他向量、曲线及从属参数仍需独立验证。

- exposure=±5、temperature=±100 均成功。越界 5.1 EV、temperature=110、noiseColor=101、sharpenAmount=151 也被引擎接受并改变像素。未知 foo=1 甚至使 revision 增加，但 identity=true 且无像素变化。封装必须单独校验类型、属性名、范围和实际效果。
- 智能滤镜栈自底向上：[Camera Raw (exposure=0.5、temperature=20), Gaussian Blur (radius=4)]。layer.smartFilter.move {index:0,to:1} 真实交换顺序，改变 12,788 个像素。to=2 或指定不存在图层 999 时拒绝，像素未变。两个索引均要求整数且 0 ≤ i < 栈长度。
- setVisible 关闭再打开恢复到零差异；setParams 仅改 temperature 为 −12 时保留 exposure。保存 .pcraft、复制到只读输入范围后重开，读取栈一致且像素差为零；再将 exposure 改为 −0.4 仍能改变图像。仅证明这组合成样本，未验证全部格式和色彩空间。
