# 图层树、历史控制与全量 MCP 工具指南（Layers, History & MCP）

> 本文件以 PhotoCraft 源码（`editor.py`、`workspace.py`、`workflow.py`、`auto_exposure.py`、`layer_tree.py`、`discovery.py`、`geometry_tools.py`）为唯一真值，结合 *Adobe Photoshop CS4 for Photographers*（Martin Evening）非破坏性图层组织方法论，**完整覆盖全部 24/25 个 MCP 控制工具与全部图层树/效果/智能滤镜/撤销命令**。

## 全量 MCP 控制工具速查矩阵（24 单文档 + 1 多文档 = 25 个）

| 分类 | MCP 工具 | 何时用 | 何时不用 | 关键前置条件与代码级风险 |
|---|---|---|---|---|
| **多文档** | `list_documents` | 仅多文档工作区（`workspace.py`，最多 4 槽位）列举活跃 `document` ID、当前 `revision`、`paused`、`branch` 与 `unresolved` 挂起写数 | 单文档会话（无此工具） | 服务重启后 `document` 标识会变化，**必须重新 `list_documents` 并 `inspect_document`** |
| **状态观测** | `inspect_document` | 开局、每次异常/解锁后获取全图渲染、`document`/`revision`/`layer`/`layers`/`mask_info`/`proxy` | 处于 `paused` 暂停态（直接拒绝） | 会保存内部 `.pcraft` 快照并算 SHA-256；大图渲染可能降级为 `proxy: true`（1536/1024/768）；原始蒙版叠加图以红色标低覆盖，**不是**有效渲染覆盖 |
| **局部观测** | `inspect_region` | 对肤色、边缘、渐变、角落做 1:1 原分辨率质检 | 无需像素级检查时 | 需当前 `document`+`revision` 与整数 `x,y,width,height`；当 `previous` 为代理图时会触发底层原尺寸局部导出 |
| **蒙版观测** | `inspect_mask` | 读取指定 `label` 的原始 8-bit 蒙版像素裁片 | **切勿**用来当最终有效渲染覆盖 | 仅返回 `raw_u8`（`effective_mask: not_observed`），不反映羽化/密度/反相后的最终覆盖 |
| **蒙版观测** | `inspect_effective_mask` | 核验指定 `layer` 像素/矢量蒙版的实际有效渲染覆盖率 | 需评估组/不透明度/滤镜总合成结果时 | 由独立原生引擎渲染，**不含祖先层、滤镜、图层不透明度与像素本身** |
| **滤镜蒙版** | `inspect_effective_filter_mask` | 核验 Smart Object 智能滤镜蒙版的 8-bit 混合覆盖率 | 误以为能看到滤镜最终渲染图或柔羽化效果 | 明确提示：**引擎使用 `density` 但忽略智能滤镜蒙版的 `feather` 标志** |
| **量化分析** | `analyze_image` | 任何重要影调/色彩操作前后读取全图分通道直方图与 0/255 剪切率 | 仅靠它直接打审美分 | 基于当前解码渲染 PNG 像素计算 |
| **局部量化** | `analyze_region` | 一次请求对 1..8 个指定文档坐标 ROI 读取原尺寸 RGB/明度均值、标准差、P05/P50/P95、近端点比例与局部反差 | 传空列表、超过 8 个区域或越界坐标 | 严禁在代理图上估算：当 `previous` 为代理图时自动**单次全尺寸无损导出**供所有 ROI 共享；排除 `alpha==0` 隐藏像素 |
| **变更对比** | `compare_last_edit` | 核验最近一步同尺寸修订的实际像素差异与变动范围 | 刚发生 `crop`/`imageSize`/`rotation.arbitrary`、会话首观或 `restore`/`switch_branch`/`resume` 后（无同尺寸前驱会报错） | 仅对比紧邻上一次同尺寸观测版本，无法跨多步或跨尺寸直接像素差分 |
| **检查点对比** | `compare_checkpoint` | 只读对比当前版本与任意已验证历史检查点；可选输出同坐标 1:1 前后裁片（2 张 PNG）及 1..8 个 `protected_regions` 保护区越界变化 | 检查点与当前文档画布尺寸发生变化后（会明确拒绝直接逐像素对比） | 严格只读不改修订号；独立临时引擎校验检查点 SHA-256；涉及 `region`/`protected_regions` 且为代理预览时自动走 1:1 全尺寸导出 |
| **历史查询** | `list_history` | 查看当前修订的 `history` 与 `canUndo` 标志 | 替代检查点管理 | `restore_checkpoint`、`switch_branch`、`resume`、`cancel_handoff` 与胜出的 `auto_exposure` 均会**重置原生撤销栈**（`undo_history_reset: true`） |
| **命令发现** | `search_commands` | 按中英文关键词搜索实时引擎命令，支持 `enabled` / `wrapped` 过滤与分页 | 误把结果当执行许可 | 仅 `wrapped: true` 命令可送入 `edit_and_observe`；引擎元数据仅反映当前状态，不代表已验收执行证据 |
| **命令详情** | `describe_command` | 查单个命令的原始参数记法、`enabled`、`disabled_reason` 与 `wrapper_parameters` | 跳过适配器更严格的参数校验 | `enabled: true` 但 `wrapped: false` 仍属于 `unsupported`，严禁尝试 |
| **核心写入** | `edit_and_observe` | 执行 63 条受控编辑命令中的任意单步写入并自动观测 | Mode A 只读评片；`paused` 或 `blocked` 状态 | 强制乐观锁（`document`+`revision`+`layer`）与唯一 `request`（1..128 字符）；核验快照 SHA-256 与命令 `enabled`；多文档 SQLite 账本严格 at-most-once，**失败/已消费 `request` 严禁重放** |
| **曝光搜索** | `auto_exposure` | 在隔离副本中从基线与 1..5 个非零 EV 候选（`-2..2`）中选出最接近目标平均亮度（`1..254`）的曝光层 | Mode A/B；大于 8MP；含透明像素；夜景/高低调非均值目标；已有选区或顶层非可见未剪贴像素层 | 仅支持 `protect=[]` 或单个像素完全不变保护框 `[x,y,w,h]`（须严格小于全图）；自动存恢复检查点；**若候选胜出则重置原生撤销栈** |
| **检查点** | `create_checkpoint` | 几何定型后、高风险调色前、WNTL 达标后、交付前固化基线 | Mode A；`paused` 状态 | 保存 `.pcraft` 并在**第二个独立无头引擎**中重开验证结构与像素 SHA-256 |
| **检查点** | `list_checkpoints` | 查询全部已验证检查点、`active_branch`、`branch_heads`、`paused`、`handoff` | 无（只读安全） | 须传当前有效 `document` 与 `revision` |
| **检查点** | `restore_checkpoint` | 过修止损或返回干净母版检查点 | Mode A；`paused` 状态 | 自动先捕获保存切出状态（`outgoing_checkpoint`），独立引擎预加载后切换，修订号单调递增，**重置原生撤销栈** |
| **分支管理** | `create_branch` | 从当前观测态分叉命名分支（`[\w-]{1,40}`）探索 A/B 方案 | Mode A；分支名已存在；`paused` 状态 | **不切换**当前活跃分支，仅记录新分支头指向当前快照 |
| **分支管理** | `switch_branch` | 在 `main` 与命名探索/交付分支间无损切换对比 | Mode A；目标为当前分支或不存在；`paused` 状态 | 自动先保存切出分支当前进度，再重开目标分支头，修订号单调递增，**重置原生撤销栈** |
| **人机交接** | `pause` | 需人工介入精修（或引擎 `Unsupported` 步骤）前冻结会话 | 已处于 `paused` 状态；Mode A | 冻结至独立复验快照；暂停期间锁定 `inspect_document`、`edit_and_observe`、`export_document` 与分支/检查点变更 |
| **人机交接** | `handoff` | 仅在 `paused` 状态下写出独占可编辑 `handoff-<hex>.pcraft` 副本供人类编辑 | 未先 `pause`；已有未关闭 handoff | 人类编辑后必须**保存并关闭**该确切文件再调用 `resume` |
| **人机交接** | `resume` | 解除暂停：无 handoff 时重开冻结快照；有 handoff 时校验并导入人类修改后的 `.pcraft` | 未处于 `paused`；人类尚未保存完 handoff 文件（SHA-256 变动会被拒） | 导入校验通过后生成新观测修订并**重置原生撤销栈** |
| **人机交接** | `cancel_handoff` | 放弃人类交接副本，直接回到 `pause` 时的冻结快照 | 未暂停或无进行中 handoff | 不会加载也不会删除磁盘上的 handoff 文件；解除暂停并重置原生撤销栈 |
| **安全导出** | `export_document` | 经五维终检后写出独立新 `.png`、pilot `.psd` 或原生 `.pcraft` | Mode A；`paused` 或 `blocked`；试图覆盖同名文件 | 文件名须匹配 `[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}\.(png\|pcraft\|psd)`，禁止路径分隔符与软链，**绝不覆盖已存在文件** |

## 标准化决策卡

---
id: mcp.session-observe-and-discovery.001
support: Native
capability_refs:
  - list_documents
  - inspect_document
  - inspect_region
  - inspect_mask
  - inspect_effective_mask
  - inspect_effective_filter_mask
  - analyze_image
  - analyze_region
  - compare_last_edit
  - compare_checkpoint
  - list_history
  - search_commands
  - describe_command
---
### 适用条件
- 任何会话初始化、服务重启恢复、Mode A 只读评片、编辑后多维验证，以及不确定某个命令当前是否可用或受适配器支持时。

### 禁用与豁免
- **禁止**在多文档工作区（`workspace.py`）重启后沿用旧 `document` ID（重启后需重新调用 `list_documents` 获取实时标识并核对 `unresolved` 挂起写数）。
- **禁止**把 `inspect_mask` 的原始 U8 通道或 `inspect_document` 的红色低覆盖叠加误当最终有效渲染蒙版。
- **禁止**将 `search_commands` / `describe_command` 返回的 `enabled: true` 误认为可执行授权——唯有 `wrapped: true` 的命令才允许送入 `edit_and_observe`。

### 观察证据
- `list_documents` 返回各槽位 `slot`、`document`、`revision`、`paused`、`branch`、`unresolved`。
- `inspect_document` 返回最新渲染图、`proxy` 标志、`render_size`、`layers` 树、`activeLayer`、`selectedLayers` 与 `mask_info`。
- 局部与量化证据分层获取：画质/边缘/噪点看 `inspect_region`；有效图层蒙版看 `inspect_effective_mask`；智能滤镜蒙版看 `inspect_effective_filter_mask`；全图直方图看 `analyze_image`；多局部定量统计（均值/分位数/局部反差/近端点比例）看 `analyze_region`；最近单步净变化看 `compare_last_edit`；跨多步前后 1:1 裁片与保护区越界校验看 `compare_checkpoint`；历史栈看 `list_history`。

### 推荐工具
- 多文档路由：`list_documents`。
- 五层观测链：`inspect_document` → `analyze_image` / `analyze_region` → `inspect_region` → `inspect_effective_mask` / `inspect_effective_filter_mask`（仅在需要查看未渲染原始灰阶数据时才用 `inspect_mask`）。
- 变更与历史：`compare_last_edit`、`compare_checkpoint`、`list_history`。
- 实时只读能力探查：`search_commands`（支持中文别名映射，如“蒙版/曲线/羽化/导出”）、`describe_command`。

### 操作顺序
1. 多文档模式下先调 `list_documents` 确认目标 `document` 与是否处于 `paused` 或存在未决挂起写。
2. 调用 `inspect_document`（单文档空参数 `{}`；多文档传 `{"document": id}`）建立观测基准并解除 `blocked` 锁。
3. 需要确认命令是否放行或核对严苛参数约束时，调用 `search_commands(wrapped=true)` 或 `describe_command(command=...)` 核查 `enabled`、`disabled_reason` 与 `wrapper_parameters`。
4. 按需分层取证：直方图用 `analyze_image`，1:1 细节用 `inspect_region`，蒙版真实覆盖用 `inspect_effective_mask`（智能滤镜蒙版用 `inspect_effective_filter_mask`），单步差异用 `compare_last_edit`，撤销可用性用 `list_history`。

### 风险与典型失败
- **代理图盲区**：忽视 `inspect_document` 返回的 `proxy: true`，在缩放预览下漏检色带、锯齿或锐化光晕。
- **误用 `compare_last_edit` 触发拒绝**：在裁切、缩放、检查点恢复或分支切换后没有同尺寸前驱修订，直接调用会报错 `No preceding same-size revision`。
- **混淆原版引擎命令与受控白名单**：看到 `search_commands` 搜出上游命令就尝试写入，被适配器拒绝。

### 验证与停止条件
- 已拿到有效 `document`/`revision`/`activeLayer`，所有涉及的关键视觉与蒙版判断均有对应原分辨率或有效渲染观测工具支撑，即具备进入下一环节的条件。

### 来源定位（书名 / 版本 / 章节）
PhotoCraft 代码真值：`editor.py`（`definitions`/`observe`/`view`）、`workspace.py`（`list_documents`/`definitions`）、`discovery.py`（`search_commands`/`describe_command`）。

---
id: mcp.edit-and-observe-and-undo.002
support: Native
capability_refs:
  - edit_and_observe
  - edit.undo
  - inspect_document
  - list_history
  - compare_last_edit
---
### 适用条件
- 所有通过受控命令修改文档的写入操作（Mode B 与 Mode C），以及单步误操作后的即时回退。

### 禁用与豁免
- Mode A 只读评片严禁调用 `edit_and_observe` 与 `edit.undo`。
- 当会话处于 `paused: true` 或 `blocked: true`（如刚发生异常或尚未观测最新状态）时，严禁直接写入，必须先 `resume` 或 `inspect_document`。
- 在多文档 `workspace.py` 中，**严禁重放**已提交过（无论 `done`、`rejected` 还是 `pending`）的 `request` ID——写账本执行严格 at-most-once 语义；若出现未知异常或 `self.failed`，须停止写入并先重启/重新核查。

### 观察证据
- `edit_and_observe` 返回递增的 `revision`、最新渲染图、`changed_xywh` 与更新后的 `layers` 树。
- `list_history` 显示 `canUndo: true` 且历史条目含刚执行步骤；`compare_last_edit` 验证该步像素变化幅度。

### 推荐工具
- `edit_and_observe`（必填 6 字段：`document`、`revision`、`layer`、`request`、`command`、`params`）。
- `edit.undo`（无参数 `{}`，通过 `edit_and_observe` 下发）。
- `inspect_document`、`list_history`、`compare_last_edit`。

### 操作顺序
1. 核对最近一次观测返回的 `document`、`revision` 与 `activeLayer`（注意：除 `layer.select` 与 `edit.undo` 外，要求 `selectedLayers == [layer]` 且该层及全部祖先层均未加锁；嵌套子层仅允许 `NESTED_EDITS` / 蒙版 / 规定修复白名单命令）。
2. 为本次调用分配唯一且具可读性的 `request` 字符串（1..128 字符），执行 `edit_and_observe`。
3. 核验返回的新 `revision` 与图像变化；若因空操作导致 `No revision advance` 或参数被拒使状态进入 `blocked`，立刻先调用 `inspect_document` 重新对齐后再用新 `request` 发起修正。
4. 若单步结果不如预期且 `list_history` 确认 `canUndo: true`（且期间未经过会清空撤销栈的检查点恢复/分支切换/恢复交接），立即发送 `command: "edit.undo", params: {}` 回撤一步。

### 风险与典型失败
- **修订号脱节（`Stale revision`）或快照校验失败**：未同步最新一次观测结果即发写请求，导致拒绝。
- **撤销栈已清空仍尝试 `edit.undo`**：在 `restore_checkpoint`、`switch_branch`、`resume`、`cancel_handoff` 或胜出的 `auto_exposure` 之后原生撤销栈会被重置，此时需依赖检查点而非 `edit.undo` 回退。
- **多文档异常后盲目重试同 `request`**：触发 `Request consumed. Inspect state, never replay.` 拒绝。

### 验证与停止条件
- `edit_and_observe` 成功推进 `revision` 且 `compare_last_edit` / 渲染图证实变更准确无误；或 `edit.undo` 成功退回至前一步干净状态。

### 来源定位（书名 / 版本 / 章节）
PhotoCraft 代码真值：`editor.py`（`_call` 乐观锁、快照 SHA-256 核验、嵌套层白名单与 `blocked` 门禁）、`workspace.py`（SQLite `writes` 表 at-most-once 账本）、`workflow.py`（撤销栈重置行为）。

---
id: mcp.auto-exposure-guardrails.003
support: Native
capability_refs:
  - auto_exposure
  - inspect_document
  - analyze_image
  - restore_checkpoint
---
### 适用条件
- 仅适用于**普通全影调照片整体明显偏暗或偏亮**（非极端夜景/高调/低调），且文档满足全部代码级前置条件，希望在不污染实时会话的前提下，让引擎在隔离副本中自动比选 1..5 个曝光候选 EV 并保底某个矩形区域像素零变化时。

### 禁用与豁免
- **Mode A / Mode B 严禁调用**（`auto_exposure` 属于写操作，胜出后会插入一个 Exposure 调整层并推进修订号）。
- **审美禁区（高优先级）**：夜景、剪影、晨雾高调、低调人像或光比极端的照片**禁用** `auto_exposure`——它仅以全图灰度均值 `mean(L)` 最接近 `target` 为唯一打分函数，极易毁掉有意偏暗/偏亮的氛围。
- **硬前置条件不满足时必拒（禁止尝试）**：
  - 图像总像素 `> 8,000,000`（8MP 上限）；
  - 画布存在透明像素（必须全图不透明 `alpha == 255`）；
  - 顶层（`layers[0]`）不是可见、未剪贴的 `Pixel` 层，或当前未单选该顶层；
  - 存在活动选区、快速蒙版、蒙版视图、孤立图层或非 composite 通道目标；
  - `candidates` 超出 1..5 个、含 `0`、有重复值或超出 `-2..2` EV；
  - `protect` 非空且非单个合法画布内整数矩形 `[x,y,w,h]`（且保护面积必须严格小于整张画布）。

### 观察证据
- `inspect_document` 核实：`width * height <= 8,000,000`、`layers[0].kind == "Pixel"` 且 `visible`、无选区、`activeLayer == layers[0].id`。
- `analyze_image` 核查当前全图明度分布，判断用均值 `target`（1..254）作为客观指标是否合理。
- 调用后核对返回 JSON 中的 `exposure_search`（含 `baseline_error`、`candidates`、`chosen_ev`、`final_error`、`checkpoint`、`undo_history_reset`）。

### 推荐工具
- `auto_exposure`（必填：`document`、`revision`、`request`、`layer`、`target`、`candidates`、`protect`）。
- 兜底止损：`restore_checkpoint`（`auto_exposure` 成功时会自动保存一个恢复检查点 `checkpoint` 供随时一键回退）。

### 操作顺序
1. 先用 `inspect_document` 与 `analyze_image` 同时确认“美学上适合均值曝光搜索”与“技术上满足 8MP/不透明/顶层像素无选区前置条件”。
2. 若画面有严禁被全局曝光改变的关键矩形块（如已达高光边缘的亮窗或标识牌），将其精确坐标填入 `protect: [x,y,w,h]`（引擎会在候选副本中自动反选该矩形施加曝光层，并强制逐字节校验保护区零像素变动）；否则传 `protect: []`。
3. 传入保守、去重且不含 0 的 `candidates`（如 `[-0.5, 0.35, 0.7]`）与合理 `target`（如常规中灰场景约 115–135）。
4. 审视返回的 `exposure_search` 与最新渲染图：若选出的 `chosen_ev` 仅在数学均值上更近、但观感发平或切爆局部高光，立即调用 `restore_checkpoint` 回退至工具自动记录的 `checkpoint` 改用手动曲线/Camera Raw。

### 风险与典型失败
- **均值陷阱**：把夜景强拉到 `target=128` 变成灰白死噪夜景，或把大面积雪地强压成灰雪。
- **保护矩形硬切边**：`auto_exposure` 内部对 `protect` 使用 `select.rect(..., antiAlias=False)` 反选建立硬边蒙版，保护矩形边界会出现明显亮度切缝，**仅适合作为严格数学隔离边界或后续再人工羽化蒙版**。
- **意外丢失原生撤销历史**：一旦有候选 EV 胜出（`chosen_ev != 0`），`undo_history_reset` 为 `true`，后续不能靠 `edit.undo` 退回此前步骤，须用 `checkpoint` 恢复。

### 验证与停止条件
- `inspect_document` 与 `analyze_image` 证实曝光改善自然、保护区无生硬切边且未引入新剪切，即可进入下一阶段；否则立即 `restore_checkpoint`。

### 来源定位（书名 / 版本 / 章节）
PhotoCraft 代码真值：`auto_exposure.py`（`FIELDS`、`run` 前置条件、`score` 评分函数、硬边 `select.rect` 保护逻辑与 `undo_history_reset`）。

---
id: mcp.checkpoints-and-branches.004
support: Native
capability_refs:
  - create_checkpoint
  - list_checkpoints
  - restore_checkpoint
  - create_branch
  - switch_branch
  - inspect_document
  - list_history
---
### 适用条件
- 需要在关键里程碑固化可独立验证恢复的快照、开展多风格 A/B 分支探索、或隔离通用母版（Master）与专用交付分支（Delivery）时。

### 禁用与豁免
- Mode A 严禁调用任何写入类检查点或分支工具（仅允许只读 `list_checkpoints`）。
- 当会话处于 `paused: true` 状态时，严禁调用 `create_checkpoint`、`restore_checkpoint`、`create_branch`、`switch_branch`（必须先 `resume` 或 `cancel_handoff`）。
- 严禁依赖已失效的旧 `revision` 或重复 `request` 发起分支/恢复操作。

### 观察证据
- `list_checkpoints` 返回 `active_branch`、`branch_heads`、`paused`、`handoff` 以及每个快照的 `checkpoint`（32 位十六进制 token）、`source_revision`、`parent`、`branch`、`pixel_verification`（`full RGBA8` 或 `proxy RGBA8 only`）。
- `restore_checkpoint` 与 `switch_branch` 返回新观测修订（含渲染图）、`outgoing_checkpoint`（自动保存的切出快照）与 `undo_history_reset: true`。

### 推荐工具
- `create_checkpoint`（保存并在独立无头引擎重开验证结构与像素一致性）。
- `list_checkpoints`（只读查看分支头与快照谱系）。
- `restore_checkpoint`（按 32 位 `checkpoint` token 恢复指定快照）。
- `create_branch`（分支名匹配 `[\w-]{1,40}`，在当前状态打分叉标记，不切换当前分支）。
- `switch_branch`（自动保存当前切出分支状态后，切换到另一个已存在分支）。

### 操作顺序
1. **里程碑存点**：几何定型后、高风险大幅调色前、WNTL 保底版达成后、交付缩放前，分别调用 `create_checkpoint`。
2. **创建与切换分支**：需要测试替代方案时，先调用 `create_branch(branch="alt-cool")` 登记新分支，再调用 `switch_branch(branch="alt-cool")` 切入该分支开始编辑（`main` 的分支头安全保留）。
3. **跨分支比较与收敛**：用 `list_checkpoints` 确认各分支头，用 `switch_branch` 切回 `main` 或用 `restore_checkpoint` 退回原图基线，直接对比缩略与 1:1 质感后定夺胜出路线。
4. **同步修订与历史认知**：每次 `restore_checkpoint` 或 `switch_branch` 完成后，后续编辑必须改用返回的新 `revision`，并知悉原生 `list_history` 撤销栈已重置。

### 风险与典型失败
- **误以为 `create_branch` 会自动切过去**：创建分支后未调用 `switch_branch` 便继续编辑，结果改在了原分支上。
- **忽略代理校验提示**：大图下快照的 `pixel_verification` 可能标注 `proxy RGBA8 only`，恢复后如需精密质感确认仍应补调 `inspect_region`。
- **误用同名分支**：对已存在分支名再次调用 `create_branch` 会触发 `Branch already exists` 拒绝。

### 验证与停止条件
- `list_checkpoints` 清晰呈现预期分支头与快照链，切换或恢复后 `inspect_document`（及返回帧）确认目标状态完整无损。

### 来源定位（书名 / 版本 / 章节）
PhotoCraft 代码真值：`workflow.py`（`Workflow._capture`/`_candidate`/`_stage`/`call`、`Snapshot.describe` 与 `branch_heads` 维护）。

---
id: mcp.pause-handoff-resume-export.005
support: Native
capability_refs:
  - pause
  - handoff
  - resume
  - cancel_handoff
  - export_document
  - inspect_document
  - list_checkpoints
---
### 适用条件
- **人机交接（`pause` → `handoff` → `resume` / `cancel_handoff`）**：当任务遇到 PhotoCraft 当前 `Unsupported` 能力（如复杂发丝抠图、液化、频率分离、LAB/CMYK 专步）或用户主动要求接手微调 `.pcraft` 文件，完成后再交回 Agent 继续收尾时。
- **安全导出（`export_document`）**：Mode B 显式导出指令，或 Mode C 通过五维终检后向用户输出最终 `.png` / pilot `.psd` / 原生 `.pcraft` 文件时。

### 禁用与豁免
- Mode A 只读评片严禁调用 `pause`、`handoff`、`resume`、`cancel_handoff` 或 `export_document`。
- 严禁在未先 `pause` 时调用 `handoff`、`resume` 或 `cancel_handoff`；严禁在人类尚未保存并关闭 handoff 文件时调用 `resume`。
- 严禁在 `paused: true` 状态下调用 `export_document` 或 `inspect_document`。
- `export_document` 严禁传入含路径分隔符的文件名、非法后缀或与已有输出同名的文件名（绝不覆盖）。

### 观察证据
- `pause` 返回 `paused: true` 及冻结快照 `checkpoint`。
- `handoff` 返回独占文件名 `handoff-<32位hex>.pcraft` 与操作提示。
- `resume` / `cancel_handoff` 返回新观测修订、`paused: false`、`handoff_loaded` / `handoff_cancelled` 与 `undo_history_reset: true`。
- `export_document` 返回写出文件名 `name`、`sha256`、`warnings`、`document` 与 `revision`。

### 推荐工具
- 交接闭环：`pause` → `handoff` →（人工编辑并保存关闭）→ `resume`（导入修改）或 `cancel_handoff`（放弃修改回到冻结态）。
- 交付输出：`export_document`（文件名正则 `[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}\.(png|pcraft|psd)`）。

### 操作顺序
1. **发起人工交接**：
   - 先调用 `pause` 冻结当前状态至已验证快照；
   - 紧接着调用 `handoff` 生成唯一可编辑 `.pcraft` 副本，明确告知用户该确切文件名，并提示“编辑完成务必**保存并关闭**该原文件，切勿改名另存”。
2. **结束人工交接**：
   - 用户确认已保存关闭后，调用 `resume`：引擎会复制、校验 SHA-256、重开验证（要求仍为 RGB 8-bit 且 `<=36MP`）并升为新观测修订；
   - 若用户决定放弃人工修改，调用 `cancel_handoff` 直接恢复至 `pause` 时的冻结快照（磁盘上的 handoff 文件既不被加载也不被删除）。
3. **最终安全导出**：
   - 确认会话处于活跃非暂停状态且已通过终检，调用 `export_document` 传入全新短文件名（如 `snow_peak_final.png` 或 `snow_peak_master.pcraft`）；
   - 核对返回的 `sha256` 与 `warnings`（导出 `.png` 时的图层拼合提示属正常预期；导出 `.psd` 时须留意 pilot PSD 兼容性告警）。

### 风险与典型失败
- **文件仍被占用或保存中途即 `resume`**：触发 `Handoff changed while reopening; finish saving first` 拒绝。
- **人工改成了非 RGB 8-bit 或超 36MP**：`resume` 在 `_open` 阶段直接拒绝导入。
- **重名导出失败**：再次使用已导出过的文件名触发 `Export already exists`，必须递增版本号（如 `_v2.png`）。

### 验证与停止条件
- `resume` / `cancel_handoff` 返回 `paused: false` 且 `inspect_document`（或返回帧）与预期一致；`export_document` 成功写出文件并核实 `sha256`、格式与无异常告警，即闭环完成。

### 来源定位（书名 / 版本 / 章节）
PhotoCraft 代码真值：`workflow.py`（`_control`、`_import_handoff`）、`editor.py`（`export` 命名规则与防覆盖机制）。

---
id: layers.adjustment-stack-and-props.006
support: Native
capability_refs:
  - layer.newAdjustmentLayer.levels
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.hueSaturation
  - layer.newAdjustmentLayer.vibrance
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.photoFilter
  - layer.setAdjustment
  - layer.new.layer
  - layer.duplicate
  - layer.renameLayer
  - layer.setProps
  - analyze_image
  - inspect_document
---
### 适用条件
- 构建包含多层全局与局部调整的非破坏性图层栈、使用中性调整层混合模式轻量塑光、新建空白修复层、或调整图层可见性/不透明度/混合模式与语义命名时。

### 禁用与豁免
- **禁止同类全局调整层叠床架屋**：不要先建全局 `levels` 调反差，再叠一层全局 `curves` 二次修补同一区间——RGB 8-bit 管线仍按层顺序逐层求值，会累积量化舍入色带。
- **禁止复制整张像素底图再改 `Multiply`/`Screen`/`Overlay` 来做纯影调提压**：会成倍增大工程并切断与底层修瑕的联动（仅在确需分频锐化/控晕/独立像素滤镜时才 `layer.duplicate`）。
- **禁止尝试引擎未放行的混合模式**：`layer.setProps` 与 `layer.new.layer` 仅支持 9 种已实测模式：`Normal` / `Multiply` / `Screen` / `Overlay` / `Soft Light` / `Darken` / `Lighten` / `Color` / `Luminosity`，严禁传入 `Linear Light`、`Hard Light` 等未放行模式。

### 观察证据
- `inspect_document` 检查图层栈深度、图层名是否语义清晰、是否存在正反抵消的冗余调整层，以及 `Background` 背景层是否因改动 `opacity`/`fill`/`blend` 自动转为普通 `Layer 0`。
- `analyze_image` 监测叠层后直方图是否出现梳状缺口（8-bit 阶调稀疏）。

### 推荐工具
- 8 类调整层与就地修改：`layer.newAdjustmentLayer.*` + `layer.setAdjustment`（只修补当前活动调整层，不传 `layer` 参数）。
- 空白像素层与复制：`layer.new.layer`（传 `name` 与可选 `mode`/`opacity`；传空对象 `{}` 在顶层建标准 Normal 修复空白层）、`layer.duplicate`（可选 `name`）。
- 属性与语义化：`layer.setProps`（活动层 `visible` bool、`opacity`/`fill` 0..1、`blend` 6 选 1；至少有一项与现状不同否则报 `Layer properties already match`）、`layer.renameLayer`（1..96 可打印字符）。

### 操作顺序
1. **同类意图合层并就地迭代**：能在一个 `curves` 层同时完成端点与中灰斜率微调，就不拆 `levels` + `curves` 两层；前序调整过猛时，选中原层调用 `layer.setAdjustment` 原地回调，绝不往上再叠反向补救层。
2. **中性调整层混合模式轻量塑光**：需要压暗（`Multiply`）、提亮（`Screen`）或温和提反差（`Overlay`）时，新建空参数调整层配合 `layer.setProps` 调整 `blend` 与低 `opacity`（尤其 `Overlay` 因替代不了 `Soft Light`，建议将 `opacity` 压低至 `0.10–0.30` 并配蒙版）。
3. **空白顶层承接像素修复**：需要祛斑或修除边角杂物时，优先用 `layer.new.layer` 建空白像素层，保持底层像素纯净。
4. **即时语义命名**：每建完核心功能层后用 `layer.renameLayer` 写清意图（如 `Sky_Darken_Curve`、`Retouch_Clean`），方便后续开关对照与人机交接。

### 风险与典型失败
- **“正负抵消”式叠层毁 8-bit 灰阶**：下层提爆、上层硬压回来，直接导致天空与肤色出现阶梯色带。
- **`Overlay` 过高不透明度爆端与过饱和**：高反差区同步锁死 0/255 并推爆饱和度。
- **修改 `Background` 属性触发类型变化**：对原始背景层调用 `layer.setProps` 改 `opacity`/`fill`/`blend` 会使其转为普通层（`Layer 0`），影响依赖背景层特性的假设。

### 验证与停止条件
- `inspect_document` 显示图层栈精简、命名清晰、无抵消冗余层，`analyze_image` 无明显梳状断层，且每个可见图层均贡献明确正向视觉增益。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，2009）Chapter 5（Multiple adjustment layers / Repeated adjustments warning / Blend mode adjustments）；结合 PhotoCraft 代码真值 `geometry_tools.py`（`NEW`/`PROPS`/`MODES`）与 `editor.py`（`DUPLICATE`/`RENAME`）。

---
id: layers.hierarchy-groups-moves-locks.007
support: Native
capability_refs:
  - layer.select
  - layer.new.group
  - layer.moveTo
  - layer.lockLayers
  - layer.renameLayer
  - inspect_document
---
### 适用条件
- 需要切换活动图层（含嵌套子层）、建立顶层分组收纳多步局部调整、在层序/组间移动像素层、或对已定型基底/修复层加锁防误改时。

### 禁用与豁免
- **`layer.new.group` 限制**：只能创建空的**顶层**分组，且要求当前活动层本身处于顶层（不能在组内嵌套再建子组）；分组名须 1..96 可打印非空字符。
- **`layer.moveTo` 严苛约束（高频踩坑点）**：
  - 仅允许移动**未剪贴的 `Pixel` 像素层**（单个活动层，或 2..16 个同级未剪贴像素兄弟 ID 数组 `layers` 且必须包含当前活动层；多选移动仅支持跨组/跨层级，不支持同级内重排）；
  - 移动时**不得存在活动选区**；
  - 目标层与来源/目标所在层级均**不得存在任何被剪贴（`clipped`）的兄弟层**，防止破坏剪贴栈；
  - `position: "into"` 仅限目标是 `Group` 图层组且该层尚不在组内；`position: "below"` 要求目标层未锁定 `position`；不支持复制（强制 `copy=False`）。
- **`layer.lockLayers` 约束**：必须传显式布尔值——要么单独 `{"all": true/false}`，要么 `{"pixels", "position", "transparency"}` 的非空布尔子集（**不支持切换开关，且若 `all` 当前为 `true`，必须先 `{"all": false}` 解锁才能改子锁**；目标锁状态必须与现状不同）。

### 观察证据
- `inspect_document` 核实当前 `layers` 嵌套树、`activeLayer`、`selectedLayers`、各层 `kind` / `clipped` 与是否存在活动选区（`selectionBounds`）。

### 推荐工具
- `layer.select`（传 `{"layer": target_id}`；可选择任意已存在顶层或嵌套子层，强制 `mode="replace"` 单选替换，且目标须不同于当前单选层）。
- `layer.new.group`（`{"name": "..."}`）。
- `layer.moveTo`（`{"target": id, "position": "above"|"below"|"into"}`，多选跨组再加 `"layers": [id1, id2, ...]`）。
- `layer.lockLayers`（显式布尔锁）与 `layer.renameLayer`。

### 操作顺序
1. **切换焦点**：需要编辑非当前层（包括组内子层）时，先调用 `layer.select` 将焦点切到目标层 ID，再在下一修订使用新 `layer` ID 发起编辑。
2. **顶层编组与移动**：先选中顶层图层创建 `layer.new.group`；若需把像素层归入组内或调整像素层叠放次序，确认无活动选区、无剪贴栈干扰且所有相关祖先均未锁 `all`/`position` 后，调用 `layer.moveTo`。
3. **定型加锁**：对已验收的基底或复杂修瑕层调用 `layer.lockLayers`（如 `{"pixels": true, "position": true}` 或 `{"all": true}`）防止后续误触；需要再改时显式解锁（祖先层加锁同样会阻塞子层写入）。

### 风险与典型失败
- **试图用 `layer.moveTo` 移动调整层或带剪贴关系的层**：直接触发 `Move an unclipped pixel layer` 或 `Clipped siblings could change the clipping stack` 拒绝。
- **忘记父级/祖先锁导致子层写入被拒**：`editor.py` 与 `layer_tree.py` 会沿祖先路径检查 `all`/`pixels`（移动与高级层命令还检查 `position`/`transparency`），父组加锁会阻止子层任何编辑。
- **在组内直接调 `layer.new.group`**：触发 `Name the group and select a top-level layer` 拒绝。

### 验证与停止条件
- `inspect_document` 确认目标图层已选中、分组层级/叠放顺序与锁定状态完全符合规划，即完成结构整理。

### 来源定位（书名 / 版本 / 章节）
PhotoCraft 代码真值：`layer_tree.py`（`SELECT`/`GROUP`/`MOVE`/`LOCK` 全量校验规则）；结合 *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009）Chapter 9（Layer group management / Layer locking）。

---
id: layers.clipping-mask-and-color-overlay.008
support: Native
capability_refs:
  - layer.createClippingMask
  - layer.releaseClippingMask
  - layer.layerStyle.colorOverlay
  - layer.setEffectsVisible
  - layer.select
  - layer.moveTo
  - layer.setProps
  - inspect_document
  - inspect_effective_mask
---
### 适用条件
- **像素剪贴对（`createClippingMask` / `releaseClippingMask`）**：当某个像素层需要严格限定在紧邻其下方的另一个像素兄弟层的有效透明/蒙版边界内显示时。
- **单色叠加与效果开关（`colorOverlay` / `setEffectsVisible`）**：需要给某个像素层（如剪影、图形标识、局部单色压罩或测试遮罩）施加可回改的单一颜色叠加，并一键显隐图层样式效果做对比时。

### 禁用与豁免
- **`layer.createClippingMask` / `releaseClippingMask` 源码硬边界（极其重要！）**：
  - `layer_tree.py` 强制校验 **`active["kind"] == "Pixel"` 且紧邻下方兄弟层 `below["kind"] == "Pixel"`**，且构成**孤立剪贴对**（`below` 本身未剪贴，且 `active` 正上方兄弟也未剪贴，双方及祖先均未加锁）！
  - **这意味着 PhotoCraft 当前不能把纯调整层剪贴到像素层上，也不能堆叠三层及以上连续剪贴链！** 若需要让多个调整层共享同一份权威蒙版边界，必须改用 **`layer.new.group` 建图层组 + 给图层组挂载像素/矢量蒙版**（或在目标像素层上建孤立像素剪贴对）。
- **`layer.layerStyle.colorOverlay` 源码硬边界**：
  - 仅允许作用于**尚未挂载任何效果（`not effects`）的未锁 `Pixel` 像素层**——即只能添加**首个**颜色叠加，不可叠加第二个；
  - 仅接受 `color`（6 位十六进制 `#rrggbb`）与 `opacity`（`1..100` 百分比），引擎底层**强制固定为 `blend="normal"` 与 `add=True`**（无法设为 Multiply/Overlay 混合叠加）。
- **`layer.setEffectsVisible` 边界**：仅允许作用于已存在 `effects` 的未锁 `Pixel` 像素层，传 `{"visible": true/false}` 控制整层所有效果的开关。

### 观察证据
- `inspect_document` 核实目标层与紧邻下方兄弟层均为 `Pixel`、未形成多层剪贴链、无锁；应用颜色叠加后通过 `inspect_document` 核查效果渲染，涉及蒙版边界限定时通过 `inspect_effective_mask` 确认无溢出。

### 推荐工具
- `layer.select`、`layer.moveTo`（把未剪贴像素层排到目标像素兄弟紧邻上方）。
- `layer.createClippingMask`（无参数 `{}`）、`layer.releaseClippingMask`（无参数 `{}`）。
- `layer.layerStyle.colorOverlay`（`{"color": "#rrggbb", "opacity": 1..100}`）、`layer.setEffectsVisible`（`{"visible": bool}`）、`layer.setProps`。

### 操作顺序
1. **建立孤立像素剪贴对**：
   - 在底层像素层上维护权威透明或蒙版边界；
   - 用 `layer.moveTo` 将待剪贴的像素层放到其紧邻上方，调用 `layer.select` 选中上层后执行 `layer.createClippingMask`（params `{}`）；
   - 如需解除限定，选中已剪贴上层调用 `layer.releaseClippingMask`（params `{}`）。
2. **添加与对比单色覆盖效果**：
   - 选中未带任何效果的未锁像素层，调用 `layer.layerStyle.colorOverlay` 传入 `#rrggbb` 与 `1..100` 不透明度（记住其底层混合恒为 `normal`——若要改变该层整体与下层的混合方式，配合 `layer.setProps` 改图层 `blend`/`opacity` 需留意效果渲染顺序并实测观片）；
   - 需要前后对比叠加贡献时，调用 `layer.setEffectsVisible` 在 `false`/`true` 间切换。

### 风险与典型失败
- **照搬 Photoshop 教程把调整层剪贴到像素层**：直接触发 `Select a pixel layer` 拒绝；正确替代是使用图层组蒙版或独立蒙版。
- **试图串联 3 层剪贴栈或给已有效果的层再加 `colorOverlay`**：分别触发 `Use an isolated clipping pair` 与 `Use a first #rrggbb overlay with opacity 1..100` 拒绝。
- **误以为 `colorOverlay` 支持 Multiply/Color 混合**：实际恒定 `normal`，高不透明度会直接刷平底层纹理。

### 验证与停止条件
- `inspect_document`（及必要的 `inspect_effective_mask`）确认剪贴边界准确、叠加颜色与不透明度自然受控、开关 `setEffectsVisible` 效果归因清晰即可停止。

### 来源定位（书名 / 版本 / 章节）
PhotoCraft 代码真值：`layer_tree.py`（`advanced`：`CLIP`/`RELEASE`/`OVERLAY`/`FX` 完整校验逻辑）；结合 *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009）Chapter 9（Clipping masks）并按引擎真实约束修订。

---
id: layers.smart-object-and-filter-stack.009
support: Native
capability_refs:
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - filter.blur.gaussianBlur
  - layer.smartFilter.setParams
  - layer.smartFilter.setVisible
  - layer.smartFilter.move
  - layer.smartFilter.disableFilterMask
  - layer.smartFilter.deleteFilterMask
  - layer.duplicate
  - inspect_document
  - inspect_effective_filter_mask
  - inspect_region
---
### 适用条件
- 需要在 PhotoCraft 中运行仅限 Smart Object 的两大受控滤镜（`filter.cameraRaw` 49 字段全局调校/锐化/降噪/分级，或 `filter.blur.gaussianBlur` 0.1..1000 px 高斯模糊），并保留参数、开关、槽位顺序与滤镜蒙版的全程可回改能力时。

### 禁用与豁免
- **转换前提**：`layer.smartObjects.convertToSmartObject` 要求当前层为 `Pixel` 且**无活动选区**。
- **禁止直接像素修绘**：转为 Smart Object 后，不能在其上直接执行 `paint.cloneStamp`/`paint.healingBrush`/`paint.spotHealing`/`paint.stroke(target="pixels")`；污点清理须在转换前或在其上方新建空白顶层跨层取样完成。
- **智能滤镜蒙版羽化盲区（关键约束）**：`inspect_effective_filter_mask` 明确提示引擎评估智能滤镜蒙版时生效 `density` 但**忽略 `feather` 标志**。凡需柔和渐变过渡的局部滤镜效果（如柔边背景虚化或局部锐化），必须改用“复制层转 Smart Object + 挂接**图层像素蒙版**（支持 `feather`）”方案，勿依赖滤镜蒙版羽化。
- **严禁假定双 RAW 智能对象可找回死白高光**：输入早已是 sRGB 8-bit PNG，双智能对象只能做分频锐化或局部影调分工。

### 观察证据
- `inspect_document` 核实 `kind == "Smart Object"`、零起始 `smartFilters` 槽位索引及 `mask_info` 中是否存在 `kind == "smart_filter"` 记录。
- 若使用滤镜蒙版，必调 `inspect_effective_filter_mask` 核查实际混合覆盖，并结合 `inspect_region` 1:1 排查硬切边。

### 推荐工具
- 建对象与挂滤镜：`layer.smartObjects.convertToSmartObject`、`filter.cameraRaw`、`filter.blur.gaussianBlur`。
- 滤镜栈运维：`layer.smartFilter.setParams`（传 `index` + 新参数；**Camera Raw 嵌套参数组会整组替换**）、`layer.smartFilter.setVisible`（`index` + `visible: bool`）、`layer.smartFilter.move`（`index` 与 `to` 须为不同合法槽位）。
- 滤镜蒙版控制：`layer.smartFilter.disableFilterMask`（显式传 `{"enabled": bool}` 且须不同于当前已观测状态）、`layer.smartFilter.deleteFilterMask`（无参数 `{}`，原生可撤销）。

### 操作顺序
1. 先完成几何拉直/裁切与基础污点清理，确认无活动选区。
2. 对目标像素层执行 `layer.smartObjects.convertToSmartObject`（若需局部柔边滤镜对照，先 `layer.duplicate` 复制一份再转）。
3. 施加 `filter.cameraRaw` 或 `filter.blur.gaussianBlur`；后续微调统一用 `layer.smartFilter.setParams` 原地改参，避免叠多枚重复滤镜。
4. 用 `layer.smartFilter.setVisible` 开关对照基线；若同层同时存在模糊与 Camera Raw，用 `layer.smartFilter.move` 显式排定执行先后。
5. 若存在多余或误建的智能滤镜蒙版，用 `layer.smartFilter.disableFilterMask` 开关对比验证，确无需要时调用 `layer.smartFilter.deleteFilterMask` 清理。

### 风险与典型失败
- **滤镜蒙版硬切穿帮**：误以为给智能滤镜蒙版设羽化就会变柔，导致 1:1 边界出现锋利接缝。
- **`setParams` 漏传嵌套组键**：修改 `hslSat`、`gradeMidtones` 或 `pointCurve` 时少传子键导致校验拒绝或整组被覆盖清空。
- **对无滤镜蒙版的 Smart Object 调开关/删除**：触发 `Active Smart Object has no observed filter mask` 拒绝（或 `enabled` 与现状相同触发 `Supply a different explicit enabled state`）。

### 验证与停止条件
- `inspect_document` 确认滤镜槽位精简有序，`inspect_effective_filter_mask`（或图层蒙版的 `inspect_effective_mask`）与 `inspect_region` 1:1 均显示边界自然、无硬切与噪点崩坏即可收口。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，2009）Chapter 4、Chapter 7、Chapter 9、Chapter 10（Smart Objects / Smart Filters）；结合 PhotoCraft 代码真值 `editor.py`（`SMART`/`BLUR`/`RAW`/`UPDATE`/`TOGGLE`/`MOVE_FILTER`/`FILTER_MASK_STATE`/`FILTER_MASK_REMOVE`）。
