# 综合后期工作流与止损闭环（Workflow）

> 本文件融合《摄影的艺术》（Barnbaum）、《Photoshop 修色圣典（第5版）》（Margulis）、《数码摄影后期高手之路》（李涛）、《The Digital Print / Imprimer ses photographies》（Schewe）与《RAW格式数码照片处理专业技法》（Schewe）的阶段流程规则，并严格对齐 PhotoCraft `editor.py` / `workflow.py` 单步观察与版本乐观锁机制。

## 速查与决策路由

| 维度 | 核心规则 |
|---|---|
| **何时用** | 进入 Mode C 综合审美后期规划全流程；处理“先几何后调色”的混合请求（Mode B → Mode C）；需要设置检查点、开展分支 A/B 竞争或执行交付前终检时 |
| **何时不用** | Mode A 只读评片（禁止任何写入、检查点或分支）；单纯 Mode B 机械指令（无需建多分支母版体系，校验前置条件执行并核验即可） |
| **标准因果顺序** | ① 诊断、四边巡检与意图卡 → ② **原图存点 + 构图 A/B 实裁竞评与几何定型**（必要时 `create_branch` 试裁看图择优，定型后建调色基线检查点）→ ③ **基础清污**（空白顶层）→ ④ **单通全局基线**（Smart Object + `filter.cameraRaw`）→ ⑤ **局部光影与分色精修**（蒙版调整层/WNTL 检查点/分支 A/B）→ ⑥ **末端降噪与锐化**（1:1 质检 + `compare_checkpoint` 锚定调色基线）→ ⑦ **主文件存点 → 交付分支缩放/输出锐化 → 五维终检 → `export_document`** |
| **多书交叉裁决** | ① **预视觉化 vs 后视觉化**：融合 Barnbaum 与 Margulis——开局必须先定意图卡与全局 5 问自测（防“玩具箱式盲调”），中段若发现新视觉潜能须用 `create_branch` 开独立分支安全探索，绝不在主栈上边拆边叠；② **70% 全局 / 30% 局部 vs 单通降量化**：李涛“全局七成、局部三成”与 Schewe“单通 `filter.cameraRaw` 降 8-bit 舍入损耗”完全互补，合并为“先单通全局基线、再蒙版局部精修”；③ **原图竞争与止损**：融合 Margulis WNTL 下注思维与现代校准 #6，原图永远保留在最终竞争席位；④ **动态范围边界**：明确拦截 Barnbaum 第 11 章 32-bit 多图 HDR 与 16-bit 宽容度假设（详见 [failure-modes.md](failure-modes.md)） |

## 标准化决策卡

---
id: workflow.mode-gate-and-previsualization.001
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - create_checkpoint
---
### 适用条件
- 每次启动综合审美后期（Mode C）或“先几何后调色”混合请求（Mode B → Mode C）时的强制开局门禁。
- 尤其适用于用户给出抽象审美诉求（如“更通透”“有清晨感”“自然人像精修”）或面对多元素复杂光比原图时。

### 禁用与豁免
- 纯只读评片（Mode A）只执行诊断与规划，严禁调用 `create_checkpoint` 或任何写入工具。
- 纯精确机械指令（Mode B）豁免预视觉化意图卡，仅校验目标命令前置条件并核验执行结果，严禁顺手追加审美调整。
- 若原图本身已清晰干净地传达目标情绪，允许在完成诊断后直接输出“零改动或仅极微调”结论。

### 观察证据
- `inspect_document`：核查全图主次关系、光线分布、边缘干扰、图层栈现状及 `proxy` 状态。
- `analyze_image`：读取 RGB 三通道直方图与 0/255 剪切比例，校准主观第一印象与真实像素数据的偏差。
- `inspect_region`：抽检核心主体与敏感保护区（肤色、雪峰、云层、暗部纹理）的 1:1 材质底子。

### 推荐工具
- 开局体检：`inspect_document`、`analyze_image`、`inspect_region`。
- 基准冻结：`create_checkpoint`（在确定意图卡并完成必要 Mode B 几何定型后立即存点）。

### 操作顺序
1. **先判模式与拆分混合请求**：若用户同时要求几何与调色（如“先顺时针转 1.5° 裁 16:9，再自然调色”），严格拆分为先 Mode B 定型、再进入 Mode C。
2. **完成开局 5 问全局自测**：
   - 首要修正目标与单一核心情绪是什么？哪些区域必须保护，哪些次要区可适当让位？
   - 是否存在亟需先治的客观硬伤（明显偏色、倾斜、大面积高光/暗部失衡）？
   - 高光或暗部（3/4 调）有哪些不可丢弃的精细材质？
   - 是否从一开始就需要局部蒙版（双光源、天空/肤色分离），防止全局调坏后再打补丁？
   - 画面边缘偏硬朗还是柔和渐变（预判末端锐化与保护策略）？
3. **写明预视觉化意图卡（含必填 `composition_decision`）**：锁定 `intent`、`primary_subject`、`secondary_subject`、`visual_path`、`composition_decision`（四边巡检 + `keep | straighten | crop | straighten+crop` 裁决）、`preserve`、`avoid`、`stop_when`，逆向推演终点而非盲目试滑杆。
4. **双阶段冻结检查点**：先调用 `create_checkpoint` 保存原图基线；若 `composition_decision` 判断裁切或拉直可能显著增强凝聚力，**先开构图分支实裁渲染看图对比**，择优定型后再调用 `create_checkpoint` 冻结**调色基线**（后续 `compare_checkpoint` 均对比此调色基线，绝不因忌惮跨尺寸拒绝而放弃更优构图）。

### 风险与典型失败
- **玩具箱式盲调**：未先确立意图便连续拉动 `contrast`/`clarity`/`dehaze`/`saturation`，各步效果互相打架。
- **多主题内耗**：试图让画面所有元素同等清晰抢眼，导致焦点彼此抵消。
- **场景记忆替代二维画面**：误以为后期只需“还原记忆”，忽略照片缺少现场声音与空间，成品平淡无重心。

### 验证与停止条件
- 动手前自检：能用一句话说明下一步操作针对哪条可观测缺陷、服务哪条意图、保护什么区域；否则不得下发编辑命令。
- 若诊断显示原图已达最佳视觉状态，立即停止并向用户说明保留原图的依据。

### 来源定位（书名 / 版本 / 章节）
《摄影的艺术》（Barnbaum）第 1、4、14 章；《Photoshop 修色圣典（第5版）》（Margulis）第 19 章 §19.2、第 20 章“自测表”；《数码摄影后期高手之路》（李涛）Ch 4 开篇与 Ch 8 开篇。

---
id: workflow.staged-causal-order.002
support: Native
capability_refs:
  - image.rotation.arbitrary
  - image.crop
  - layer.new.layer
  - paint.spotHealing
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.newAdjustmentLayer.curves
  - create_checkpoint
  - restore_checkpoint
  - export_document
---
### 适用条件
- 所有包含多步骤修改的 Mode C 综合后期任务，需要防止乱序操作触发引擎前置条件失败、8-bit 伪影放大或返工。

### 禁用与豁免
- Mode A 严禁执行任何阶段写入；Mode B 仅执行指定单步。
- 并非每张照片都要机械走完所有 6 个阶段——某个阶段无对应视觉问题时直接跳过。

### 观察证据
- 通过 `inspect_document` 检查图层栈结构（是否已非扁平、是否含蒙版/选区/智能对象），核对是否满足前置阶段退出条件。

### 推荐工具
- 几何阶段：`image.rotation.arbitrary`、`image.crop`。
- 清污阶段：空白顶层 `layer.new.layer` + `paint.spotHealing`。
- 全局阶段：`layer.smartObjects.convertToSmartObject` + `filter.cameraRaw`。
- 局部阶段：带蒙版 `layer.newAdjustmentLayer.curves` 等可回改调整层。
- 里程碑控制：`create_checkpoint`、`restore_checkpoint`、`export_document`。

### 操作顺序
严格遵循因果依赖推进，严禁颠倒不可逆先后顺序：
1. **阶段 1 · 构图 A/B 实裁竞评与几何定型**：在扁平无蒙版无选区的像素栈先存原图点；凡四边存在废空间、抢镜杂物、水平微斜或主体占比偏弱且用户未禁裁时，不应只凭脑补直接跳过，而应开构图分支实际执行 `image.rotation.arbitrary` / `image.crop` 后**看图与原幅 A/B 竞评**。择优定型后调用 `create_checkpoint` 固化**调色基线**（后续 `compare_checkpoint` 与保护区校验锚定于此）。
2. **阶段 2 · 1:1 污点清理**：在全局调色前或空白顶层清理明显传感器灰尘与孤立杂点（`layer.new.layer` + `paint.spotHealing`），避免把调色后的局部偏色或锐化颗粒反复烤入修补区。
3. **阶段 3 · 全局影调与色彩基线（约 70% 工作量）**：先解决最严重全局硬伤（白平衡、曝光骨架、温和黑白场与全局色彩基调），避免拿局部手段硬扛全局偏色。
4. **阶段 4 · 局部光影引导与分色精修（约 30% 工作量）**：在全局稳定后，用羽化蒙版调整层解决天空/主体光比、局部塑光与保护区微调，不靠全局滑杆来回拉扯拯救局部。
5. **阶段 5 · 末端降噪与锐化**：先降彩噪（若存在明显色噪须在提饱和前先抑制），把亮度降噪与锐化放在影调定型后的末段执行，并在 1:1 下验收。
6. **阶段 6 · 母版存点与交付输出**：主文件合格后存检查点，再派生交付尺寸与单次输出锐化，经五维终检后 `export_document`。

### 风险与典型失败
- **建完蒙版再想旋转拉直**：触发 `image.rotation.arbitrary` 前置条件拒绝（仅允许无蒙版/选区/效果的扁平像素栈）。
- **过早锐化或强拉饱和**：后续大幅曲线会把锐化光晕、噪点与潜藏偏色成倍放大成刺眼伪影。
- **反复用全局滑杆救局部**：为了提亮人脸把背景拉爆，再压高光把人脸变灰，在 RGB 8-bit 下迅速积累色带。

### 验证与停止条件
- 每完成一个大阶段即调用 `create_checkpoint` 存点并复核意图卡；任一阶段已达成全部 `stop_when` 目标时立即跳至终检，绝不凑步骤。

### 来源定位（书名 / 版本 / 章节）
《数码摄影后期高手之路》（李涛）Ch 4.3、Ch 6.2、Ch 7.5.1、Ch 9.5；《Photoshop 修色圣典（第5版）》（Margulis）第 3 章 §3.2、第 9 章 §9.4–9.5；《Imprimer ses photographies / The Digital Print》（Schewe）Chapitre 3、Chapitre 6（Mac Holbert 流程）。

---
id: workflow.single-step-observe-lock.003
support: Native
capability_refs:
  - edit_and_observe
  - inspect_document
  - compare_last_edit
  - list_history
  - edit.undo
---
### 适用条件
- 任何调用 `edit_and_observe` 执行文档修改的会话（涵盖 Mode B 与 Mode C，单文档 `editor.py` 与多文档 `workspace.py` 均适用）。

### 禁用与豁免
- Mode A 严禁调用 `edit_and_observe` 或 `edit.undo`。
- 严禁在未先观察最新修订或未经验证失败原因时盲目重放同一个 `request` ID。

### 观察证据
- 每次 `inspect_document` 或 `edit_and_observe` 返回最新的 `document`、`revision`、`layer`（当前活动层 ID）、`selectedLayers` 与 `changed_xywh`。
- 每次实质修改后通过 `compare_last_edit` 获取与上一次同尺寸观测修订的实际像素差异，通过 `list_history` 核实历史记录与 `canUndo` 状态。

### 推荐工具
- `inspect_document`（建立/恢复观测态，解除 `blocked` 锁）。
- `edit_and_observe`（单步写入并自动完成渲染、快照持久化与观测返回）。
- `compare_last_edit`、`list_history`、`edit.undo`。

### 操作顺序
1. **先观后写（乐观锁同步）**：任何写入前必须已持有最新 `inspect_document`（或上一步 `edit_and_observe`）返回的精确 `document`、`revision` 与活动 `layer`。
2. **一请求一语义 ID**：每次调用 `edit_and_observe` 必须生成全局唯一的新 `request`（1–128 字符，如 `step03-sky-curve`）；在多文档 `workspace.py` 模式下写账本严格执行 at-most-once，**已消费或失败的 `request` 严禁重放**，异常后必须先重新 `inspect_document` 核实状态再用新 `request`。
3. **小步闭环与像素复核**：每执行完一条有视觉影响的命令，立即阅读返回的渲染图与 `changed_xywh`，必要时调用 `compare_last_edit` 确认改动区域与幅度符合预期。
4. **单步及时撤销**：若刚执行的单步明显引入负面效应或参数失误，立即调用 `edit.undo` 退回一步，或直接就地修改参数，不留垃圾残层。

### 风险与典型失败
- **陈旧修订号或错层目标**：沿用旧 `revision` 或未先切到目标 `layer` 就发起写入，触发 `Stale revision` / `Wrong target layer` 拒绝。
- **忽略空操作拒绝**：当参数与现状完全一致导致引擎修订号未推进（`No revision advance`），`editor.blocked` 会被置为 `True`，必须先重新 `inspect_document` 才能继续。
- **连发多步不看图**：一口气连续调整多个参数却不检验中间反馈，导致问题来源无法归因。

### 验证与停止条件
- 每次 `edit_and_observe` 返回递增后的新 `revision`、符合预期的 `changed_xywh` 与干净无异常渲染，即完成当前单步闭环。

### 来源定位（书名 / 版本 / 章节）
PhotoCraft 代码真值（`editor.py` `_call`/`observe`、`workspace.py` `Workspace.call`）；结合《Photoshop 修色圣典（第5版）》（Margulis）第 19 章安全增量迭代原则。

---
id: workflow.unified-global-pass.004
support: Native
capability_refs:
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - layer.smartFilter.setVisible
  - layer.smartFilter.move
  - layer.newAdjustmentLayer.levels
  - cameraRaw.temperature
  - cameraRaw.tint
  - cameraRaw.exposure
  - cameraRaw.contrast
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.whites
  - cameraRaw.blacks
  - cameraRaw.clarity
  - analyze_image
  - compare_last_edit
---
### 适用条件
- Mode C 中需要对底图同时开展白平衡、基础曝光、黑白场、全局反差与色彩打底时。
- 面对 8-bit 渐变敏感图像（蓝天、薄雾、柔和背景），需要把全局调校聚合在单一管线内以降低多次整数舍入色带风险时。

### 禁用与豁免
- 纯机械指令（Mode B）或仅做微小单步局部修饰时，无需转为 Smart Object 挂载 `filter.cameraRaw`。
- 若尚未完成 `image.rotation.arbitrary` 等扁平栈几何操作，严禁提前转换为 Smart Object（且转换前不得存在活动选区）。
- 夜景、雾景、高低调作品严禁机械拉满黑白场；画面无可靠中性灰参照时禁用 `levels` 灰场吸管硬校白平衡。

### 观察证据
- `analyze_image`：读取五区分布（黑场/阴影/中间调/高光/白场）、波峰偏移与单/三通道剪切率。
- `compare_last_edit`：每次更新全局滤镜后比对实际像素变化与保护区安全。

### 推荐工具
- `layer.smartObjects.convertToSmartObject` + `filter.cameraRaw`（聚合 `temperature`/`tint`/`exposure`/`contrast`/`highlights`/`shadows`/`whites`/`blacks`/`clarity` 等全局参数）。
- `layer.smartFilter.setParams`（就地迭代更新参数，严禁叠多枚全局 `filter.cameraRaw`）、`layer.smartFilter.setVisible`（一键前后对照）、`layer.smartFilter.move`（与 `gaussianBlur` 共存时控制槽位顺序）。
- 仅当画面确有可信中性灰参照物时可选 `layer.newAdjustmentLayer.levels` 灰场吸管（`eyedropper`）。

### 操作顺序
1. **转智能对象**：确认几何已定型、无活动选区，对底图像素层调用 `layer.smartObjects.convertToSmartObject`。
2. **按牵制顺序一次性构建全局基线（`filter.cameraRaw`）**：
   - **双轴白平衡**：先调 `cameraRaw.temperature`（蓝-黄），再微调 `cameraRaw.tint`（绿-品）消除异常色偏，保留现场氛围光；
   - **曝光与端点**：用 `cameraRaw.exposure` 确立主体中间调亮度，再克制微调 `cameraRaw.whites` / `cameraRaw.blacks`（仅贴近合理临界，不吞噬保护纹理，且牢记 RGB8 死白 255 拉低只会变脏灰）；
   - **反差互相牵制**：低反差发灰图适度提 `cameraRaw.contrast`；**大光比高反差图反其道而行之——先适度降 `cameraRaw.contrast` 腾出动态缓冲，再分别收 `cameraRaw.highlights`、展 `cameraRaw.shadows`**；
   - **清晰度协同**：若需微提中间调质感，在克制 `contrast` 的前提下微调 `cameraRaw.clarity`，并复查是否顺带推亮整体。
3. **原位迭代，杜绝叠层**：后续微调用 `layer.smartFilter.setParams` 修改现有滤镜槽位（注意嵌套参数组如 `hslLum`/`gradeShadows`/`pointCurve` 须传完整合法结构，引擎会整组替换）；用 `layer.smartFilter.setVisible` 随时开关对照基线。

### 风险与典型失败
- **连叠多枚 `filter.cameraRaw`**：引发重复量化、色带与参数互相抵消。
- **漏传嵌套组键**：调用 `layer.smartFilter.setParams` 更新局部键值导致同组参数被校验拒绝或重置。
- **`contrast` + `clarity` 同步猛拉**：制造廉价 HDR 脏边与色彩焦脆。

### 验证与停止条件
- 开关 `layer.smartFilter.setVisible` 并对照 `analyze_image` / `compare_last_edit`：主体中间调自然通透、无新增意外单通道剪切与脏灰时，全局阶段立即收口，余下局部问题转交蒙版调整层。

### 来源定位（书名 / 版本 / 章节）
《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版）第 1 章《Bit Depth》、第 5 章《Camera Raw as a Photoshop Filter》；《数码摄影后期高手之路》（李涛）Ch 4.2.1–4.2.5、Ch 6.2.2。

---
id: workflow.branch-ab-competition.005
support: Native
capability_refs:
  - create_checkpoint
  - restore_checkpoint
  - list_checkpoints
  - create_branch
  - switch_branch
  - compare_last_edit
  - inspect_document
  - inspect_region
---
### 适用条件
- 后期进入中段时遇到明显审美取舍矛盾（如“稳健自然 vs 戏剧冷峻”“压暗天空幅度”“彩色 vs 黑白”“二次构图重构”），或在观片中发现原计划之外的“后视觉化（Postvisualization）”新潜能。
- 执行高风险/高主观收益调整（强局部反差、大幅色调演绎、较强锐化）前，需要保护已验收成果并让原图参与最终竞争时。

### 禁用与豁免
- Mode A 严禁建检查点或建分支；Mode B 简单单步指令无需引入分支开销。

### 观察证据
- `inspect_document` + `inspect_region`：在全图缩略与 1:1 保护区双尺度下，横向比较“原图基线 vs 稳健保底版（WNTL）vs 进取/后视觉化分支”。
- `compare_last_edit`：量化最新激进改动是否越界伤及保护区。

### 推荐工具
- `create_checkpoint`、`list_checkpoints`、`restore_checkpoint`（固化原点与稳健阶段成果、随时零损回退）。
- `create_branch`、`switch_branch`（从当前观测态分叉命名探索分支并安全切换比较；注意 `switch_branch` 与 `restore_checkpoint` 会自动保存切出分支的当前状态并重置原生撤销栈）。

### 操作顺序
1. **锁死原图原点**：动工前先调用 `create_checkpoint` 固化原图基线，让原图始终保留竞争席位。
2. **先做稳健保底版（WNTL, What's Not to Like）**：在 `main` 分支优先完成无争议的基础改善（去明显失真、立稳妥影调层次），达成“明显优于原图且零明显副作用”后立即 `create_checkpoint`。
3. **分叉下注进取或后视觉化路线**：当发现更具表现力的裁切、黑白转译或大胆氛围演绎机会时，先 `create_branch`（如 `dramatic-cool` 或 `bw-alt`），再 `switch_branch` 到新分支完整实验，绝不污染主线保底版。
4. **冷静盲比与止损收敛**：通过 `switch_branch` 与 `inspect_document`/`inspect_region` 并列核对三方（原图 / WNTL / 探索分支）：
   - 探索分支明确胜出且 1:1 保护区无伪影 → 采纳或降不透明度折中；
   - 收益模糊、显露人工痕迹或背离意图 → 立即 `switch_branch` 或 `restore_checkpoint` 止损；
   - 连保底版都未明确胜过原图 → **果断保留原图**。

### 风险与典型失败
- **沉没成本陷阱**：因为花了很多步做复杂蒙版，明知结果过修发假却舍不得回滚。
- **单线反复拆改**：不开分支直接在主栈上叠多层正反补救层，8-bit 阶调崩坏且无法回顾对比。
- **死守开局教条**：无视实际修图过程中像素呈现出的更佳裁切或影调方向。

### 验证与停止条件
- 最终胜出分支必须同时满足：① 缩略图与全图观感明确胜过原图及落选分支（或坦然确认原图胜出）；② 1:1 保护区零明显人工瑕疵。

### 来源定位（书名 / 版本 / 章节）
《摄影的艺术》（Barnbaum）第 4 章《视觉化 · 其他方法》、第 13 章、第 18 章；《Photoshop 修色圣典（第5版）》（Margulis）第 1 章 §1.1、第 9 章 §9.1、第 17 章 §17.3–17.4、第 19 章 §19.4、第 20 章 §20.6。

---
id: workflow.end-stage-sharpen-mixed-freq.006
support: Approximate
capability_refs:
  - layer.duplicate
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - select.sky
  - select.colorRange
  - layer.layerMask.revealSelection
  - layer.layerMask.hideSelection
  - layer.layerMask.edit
  - paint.stroke
  - inspect_effective_mask
  - inspect_region
  - compare_last_edit
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenRadius
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
  - cameraRaw.noiseLuminance
  - cameraRaw.contrast
  - cameraRaw.clarity
---
### 适用条件
- 流程末端（全局影调、色彩与局部塑光全部定型后），执行受控细节锐化与亮度降噪权衡。
- 当画面同时包含**大面积平滑低频区**（洁净天空、长曝水面、虚化焦外、柔和皮肤）与**高细节高频核心主体**（雪山岩理、古建雕刻、眼睛发丝），单一全局锐化参数顾此失彼时，启用双 Smart Object 分频遮罩方案。

### 禁用与豁免
- **禁止**对失焦拍虚或严重动感模糊主体强行重锐化（锐化只提高边缘对比，不能凭空造分辨率）。
- **禁止**对柔美女性/儿童皮肤、纯净蓝天与大光圈焦外做无蒙版全局强锐化。
- 若单靠提高 `cameraRaw.sharpenMasking` 已能干净隔离平滑面，豁免双图层分频方案以保持图层栈简洁。
- 严禁尝试 PhotoCraft 不支持的 `High Pass`、LAB 明度通道 USM 或 `Apply Image` 差值锐化。

### 观察证据
- 必须用 `inspect_region` 采集 **1:1 原分辨率裁片**，同时检视“高反差主轮廓边缘”与“平滑/焦外/皮肤区域”；严禁凭缩放代理图判定锐化与降噪。
- 若采用双层分频蒙版，必须调用 `inspect_effective_mask` 核验实际羽化覆盖过渡。

### 推荐工具
- 单层末端锐化：`filter.cameraRaw` 锐化四件套（`sharpenAmount`/`sharpenRadius`/`sharpenDetail`/`sharpenMasking`）+ 协同平衡（`noiseLuminance`/`contrast`/`clarity`），迭代使用 `layer.smartFilter.setParams`。
- 混合频率分频替代（近似原书 ACR 局部画笔或双 RAW 智能对象）：`layer.duplicate` + `layer.smartObjects.convertToSmartObject` + `select.sky`/`select.colorRange` + `layer.layerMask.revealSelection`/`hideSelection` + `layer.layerMask.edit`（柔羽化）+ `paint.stroke`。
- **近似偏差声明**：PhotoCraft 引擎渲染智能滤镜自带滤镜蒙版时**忽略 `feather` 标志**，且无 ACR 局部锐化画笔；本方案以“双同参 Smart Object + 带羽化**图层像素蒙版**”近似实现，须严格保证两层除 Detail 锐化/降噪外的影调与色彩参数完全一致。

### 操作顺序
1. **单层优先试探（1:1 协同四参数）**：
   - 先推高 `cameraRaw.sharpenMasking` 屏蔽天空、皮肤与焦外；
   - 按纹理粗细选 `cameraRaw.sharpenRadius`（细密纹理如松针/石刻取较小值约 0.7–1.2，较粗轮廓略增，一见光晕即回调）；
   - 噪点偏多时压低 `cameraRaw.sharpenDetail`，温和给定 `cameraRaw.sharpenAmount`；
   - 若锐化带出平滑区噪点或画面偏硬，轻补 `cameraRaw.noiseLuminance` 或微降 `contrast`/`clarity`。
2. **仅当单层顾此失彼时启用双 Smart Object 分频**：
   - 确保底图与复制层（`layer.duplicate`）共享完全一致的几何、影调与色彩参数；
   - 底层 Smart Object 施加面向高频主体的锐化参数，上层 Smart Object 施加面向平滑区的低锐化/高 `sharpenMasking` + 适度 `noiseLuminance` 参数；
   - 用 `select.sky` 或 `select.colorRange` 快速框出平滑区，建立**图层像素蒙版**（`revealSelection`/`hideSelection`），调用 `layer.layerMask.edit` 加柔羽化（或用 `paint.stroke` 柔笔微修），无需像素级死抠。
3. **接缝与 1:1 终检**：调用 `inspect_effective_mask` 与 `inspect_region` 检查交界过渡及两侧质感。

### 风险与典型失败
- **黑白双边光晕（Halo）与焦外起渣**：半径/数量过猛或忘拉 `sharpenMasking`，轮廓现内黑外白边、背景起粗粒。
- **双层影调未对齐**：两层间曝光/白平衡/清晰度略有出入，导致蒙版交界露出亮暗或色块接缝。
- **硬切蒙版锐度断崖**：未羽化或误用忽略 feather 的滤镜蒙版，造成强锐区与平滑区生硬断裂。

### 验证与停止条件
- `inspect_region` 1:1 显示高频主体利落无黑白双边光晕、低频天空/皮肤/焦外干净平滑、分频交界不可察觉，且 `compare_last_edit` 确认收益清晰时立即停止。

### 来源定位（书名 / 版本 / 章节）
《数码摄影后期高手之路》（李涛）Ch 7.1–7.5；《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版）第 4 章《High-Frequency / Mixed-Frequency Edge Sharpening》、第 5 章《Color Range Selection Tool》；按 PhotoCraft 智能滤镜蒙版 feather 约束转译。

---
id: workflow.master-vs-delivery-branch.007
support: Native
capability_refs:
  - create_checkpoint
  - create_branch
  - switch_branch
  - list_checkpoints
  - restore_checkpoint
  - image.imageSize
  - image.crop
  - export_document
  - inspect_document
---
### 适用条件
- 所有需要保留全分辨率通用母版（Master RGB）、同时面向特定尺寸或用途（屏幕展示、社交媒体、大图输出）生成交付件的 Mode C 工作流。

### 禁用与豁免
- Mode B 单纯机械裁切/缩放并导出任务，无需强行拆分母版与交付多分支。
- Mode A 严禁创建分支或导出。

### 观察证据
- 通过 `list_checkpoints` 与 `inspect_document` 核对当前活跃分支名、已验证检查点、文档真实像素尺寸与图层栈整洁度。

### 推荐工具
- `create_checkpoint`、`create_branch`、`switch_branch`、`list_checkpoints`、`restore_checkpoint`。
- 交付专化工具：`image.crop`（特定交付比例裁切）、`image.imageSize`（限定 1..16384、<=36MP、单轴 <=8x，选 `bicubic` 或 `lanczos`）、`export_document`。

### 操作顺序
1. **固化干净母版（Master RGB）**：在 `main` 分支完成全分辨率几何定型、清污、全局/局部影调色彩与克制采集/创意锐化；**不要**把特定尺寸缩放与末端输出锐化写死在母版上。
2. **锁定母版检查点**：经全图与 1:1 复核无误后，调用 `create_checkpoint` 固化母版，再调用 `create_branch` 创建专用交付分支（如 `delivery-web-2048` 或 `delivery-print-full`）并 `switch_branch` 切入。
3. **在交付分支完成末段专化**：仅在交付分支执行交付比例 `image.crop`、目标尺寸 `image.imageSize` 与单次对应尺度的输出锐化，验收合格后调用 `export_document`。
4. **多规格复用不劣化**：若需输出另一尺寸版本，通过 `switch_branch` 回到 `main` 或 `restore_checkpoint` 回到母版检查点重新派生，严禁对已缩图/已输出锐化的分支二次缩放与二次锐化。

### 风险与典型失败
- **母版被交付缩放污染**：未立母版检查点便直接缩图加输出锐化，事后需要全分辨率大图时无法无损回退。
- **链式二次缩放与双重锐化**：拿已缩小的网页分支再次放大或再锐化，迅速引发锯齿与粗厚光晕。

### 验证与停止条件
- `list_checkpoints` 中清晰记录干净母版检查点与独立交付分支，目标交付文件已成功导出且母版随时可无损切回，即流程达标。

### 来源定位（书名 / 版本 / 章节）
*Imprimer ses photographies / The Digital Print*（Jeff Schewe，Éditions Eyrolles 2014）Chapitre 3《Préparer le fichier maître RVB》、Chapitre 6（Mac Holbert 与作者工作流）。

---
id: workflow.pre-delivery-qa-gate.008
support: Native
capability_refs:
  - inspect_region
  - inspect_document
  - analyze_image
  - compare_last_edit
  - create_checkpoint
  - export_document
  - list_history
---
### 适用条件
- 任何后期作品在调用 `export_document` 交付最终成片前的**强制五维终检门禁**；也适用于复杂编辑阶段收尾时的系统复核。

### 禁用与豁免
- Mode A 严禁调用 `export_document` 或修改文档。
- Mode B 精确机械指令的终检仅核查用户指定动作的准确性与无副损伤（如尺寸精确、无旋转残边），不得借终检名义追加调色或锐化。

### 观察证据
- 严禁仅凭参数数值或缩略记忆口头宣告“完成”；必须同时具备四类像素实证：
  1. 多区 1:1 `inspect_region` 裁片；
  2. 全图 `inspect_document` 缩略图与图层状态；
  3. `analyze_image` 分通道直方图与 0/255 剪切数据；
  4. `compare_last_edit` / `list_history` 变更与历史溯源。

### 推荐工具
- 终检四件套：`inspect_region`、`inspect_document`、`analyze_image`、`compare_last_edit`。
- 状态存证与交付：`list_history`、`create_checkpoint`、`export_document`（写出独立新文件 `.png` / pilot `.psd` / 原生 `.pcraft`，绝不覆盖已有文件）。

### 操作顺序
逐项通过以下 **五项终检门禁**，任一项不通过须回改并复检：
1. **1:1 材质与边缘巡检（`inspect_region`）**：依次抽查“主体核心 → 高反差交界（山脊/建筑边/发际）→ 平滑渐变区（天空/皮肤/暗背景）→ 四角边沿”，确认无锐化光晕、8-bit 色带、漏修灰尘斑点及克隆重复纹路。
2. **边界与水平/垂直核查（`inspect_document`）**：沿四条画幅边缘巡视一周，确认无旋转残留角块、无边沿碎条杂物、地平线与主垂直线端正。
3. **缩略图视觉平衡与意图复核（`inspect_document`）**：退回小视图确认第一落点准确、明暗节奏与色彩统一，意图卡全部 `preserve` 项完好、`avoid` 项零触发。
4. **高低端保留核验（`analyze_image`）**：确认非镜面关键高光未意外顶死 255（重要质感亮部宜留安全余量）、关键暗部纹理未误压成死黑 0 块，同时不强求把雾景/低调拉满 0–255。
5. **终态存点与安全导出（`create_checkpoint` + `export_document`）**：导出前留存终态检查点（确认未误开调试层），调用 `export_document` 写出目标格式并核验返回文件名、SHA-256、告警与尺寸无误；避免对已输出的有损 JPEG 反复重新打开二次编辑。

### 风险与典型失败
- **带病交付**：只扫一眼代理预览就直接导出，交付大图暴露边角白线、传感器黑点或大片死白/色带。
- **误留调试层**：临时高反差检查层或测试开关未关闭就被烤入最终 PNG。

### 验证与停止条件
- 五项门禁均有工具实证记录且零缺陷，`export_document` 成功写出独立文件并核验无误，即可交付并结束任务。

### 来源定位（书名 / 版本 / 章节）
*Imprimer ses photographies / The Digital Print*（Jeff Schewe，Éditions Eyrolles 2014）Chapitre 3（端点保护与采样均值）、Chapitre 6（步骤 3 100% 巡检去污、步骤 13 Examen final 终检、步骤 15 成品零缺陷与防 JPEG 二代劣化）。
