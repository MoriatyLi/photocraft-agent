# 选区与蒙版核心决策参考（Selections & Masks）

> [!CAUTION]
> **【源书缺口与真实性声明】**
> 经全量原文核查，`04_photoshop_masking_compositing_eismann` 实测为 Katrin Eismann 撰写的 44 页《*Photoshop CS for Restoration and Retouching*（第 2 版）》增补章（2003），**并非**原定 #7《*Photoshop Masking & Compositing*（第 2 版）》，原规划的第 6、7、9、11 章完整版内容在本批次中 100% 缺失。
> 本参考文件绝不凭记忆补写缺失章节，而是诚实整合 `08_evening`（*Adobe Photoshop CS4 for Photographers*）、`02_margulis`（《Photoshop 修色圣典（第 5 版）》）、`03_litao`（《数码摄影后期高手之路》）实有章节，以及本仓库 `selection_tools.py`、`masks.py`、`effective_masks.py`、`vector_tools.py`、`editor.py` 的源码实测约束编撰。
> **后续补采范围**：待补采完整版《*Photoshop Masking & Compositing*（第 2 版）》第 6/7/9/11 章后，按需增补复杂发丝/半透明体通道抠图边界、景深虚化宽度与羽化像素定量对应表、以及高反差边缘溢色专项清理细则。

## 一、PhotoCraft 选区、蒙版与观测工具选型速查表（源码真值对齐）

所有参数与前置边界均以仓库 `selection_tools.py`、`masks.py`、`effective_masks.py`、`vector_tools.py`、`editor.py` 与 `generated/capability-index.json` 为唯一真值（RGB 8-bit 管线）：

| 能力类别 | 命令 / 工具 ID | 核心适用场景 | 关键参数与源码硬约束 |
|---|---|---|---|
| **全画幅/生命周期** | `select.all` / `select.deselect` / `select.inverse` | 显式界定全画幅选区、重置选区状态、反选补集 | `select.all` 与 `select.deselect` 无参数；`select.inverse` 无参数但**必须已有活动选区** |
| **几何选区** | `select.rect` / `select.lasso` | 规则矩形/椭圆光区、自由多边形局部界定 | `rect`：`x,y,width,height` 须为画布内整数，`ellipse` / `antiAlias` 布尔，`feather` `0..64` px；`lasso`：`3..256` 坐标对（至少 3 个不同点），`feather` `0..64` px；`mode: subtract \| intersect` 要求已有选区 |
| **语义天空选区** | `select.sky` | 风光/建筑天空快速隔离 | 可选 `threshold` / `softness`（`0..100`）、`mode`、`sampleAllLayers` |
| **色彩与影调范围** | `select.colorRange` | 细碎结构后方背景（树梢/桅杆后蓝天）、特定色域或高光/中间调/阴影隔离 | 仅 RGB8；`sampledColors` 须三选一传入 `color` / `colors`(1..16) / `points`(1..32 整数坐标)，`fuzziness` `0..200`；`highlights`/`midtones`/`shadows` 用 `fuzziness` `0..100` 及可选 `tonalRange`（`midtones` 为 `[low, high]`）；六色相预设（`reds`..`magentas`）**禁止传自定义 `fuzziness`**；**`replace` 模式受当前已有选区约束，全图新取样前必先 `select.deselect`** |
| **选区形态精修** | `select.modify.expand` / `select.modify.contract` / `select.modify.feather` | 扼流去杂边、微扩覆盖、柔化选区过渡 | 须已有选区；`expand`/`contract` 半径 `1..500` px，`feather` 半径 `0.1..1000` px；可选 `applyAtCanvasBounds` 布尔（默认 `false`） |
| **像素蒙版创建与开关** | `layer.layerMask.revealAll` / `hideAll` / `revealSelection` / `hideSelection` / `enabled` / `delete` | 非破坏性局部隐藏/显露调整层或像素层 | 均无参数；创建类要求当前层**尚无像素蒙版**（`revealSelection`/`hideSelection` 要求有活动选区）；`enabled`（切换开关）与 `delete`（不应用直接删除）要求已有像素蒙版 |
| **像素蒙版参数精修** | `layer.layerMask.edit` | 实时非破坏性调整蒙版边缘软度与遮罩反差 | 要求已有像素蒙版；`density` `0..100`%，`feather` `0..1000` px |
| **手工蒙版涂抹** | `paint.stroke`（`target: "mask"`） | 剔除远端同色误选区、渐进手绘局部光影蒙版 | 要求当前层已有像素蒙版；`2..1024` 组 `[x,y,pressure]`，总路径长度 `<= 24000` px；`size` `0.5..512` px；**`hardness`/`flow`/`opacity` 均为 `0..1` 小数**（非百分比）；`color` 用 `#ffffff` 显露 / `#000000` 隐藏 |
| **矢量蒙版** | `layer.vectorMask.add` / `layer.vectorMask.edit` | 建筑、门窗、产品等清晰硬边与平滑几何曲线隔离 | 支持未锁定且不在 Quick Mask 的 `Pixel`/`Group`/`Adjustment` 层；`add` 仅传 `path`（`1..16` 闭合子路径，首路径须 `combine`，后续显式 `combine\|subtract\|intersect\|exclude`，每子路径 `3..128` 节点、总数 `<= 256`，画布内整数点含边界，简单多边形禁止重复顶点/共线折返/自交）；`edit` 支持 `enabled`/`linked`/`density`(`0..100`)/`feather`(`0..1000`)/`inverted`（绝对布尔，不可与 `path` 同传）或整路径替换（复杂几何替换须显式传 `path.inverted`） |
| **蒙版三类观测工具** | `inspect_mask` / `inspect_effective_mask` / `inspect_effective_filter_mask` | 区分原始存储蒙版、实际渲染覆盖与智能滤镜遮罩权重 | 均返回 1:1 灰度 PNG（裁片最大 `2048x2048` px）；`inspect_mask` 只读原始 U8 平面（无矢量平面、不含 `density`/`feather`）；`inspect_effective_mask` 为独立原生渲染的 `pixel * vector` 覆盖（不含图层不透明度、混合模式、祖先剪贴与滤镜）；**`inspect_effective_filter_mask` 仅反映智能滤镜蒙版权重，生效 `density` 但引擎会忽略蒙版 `feather` 标志** |

## 二、标准化决策卡（7 张）

---
id: masks.selection-baseline-and-all.001
support: Native
capability_refs:
  - select.all
  - select.deselect
  - select.inverse
  - select.rect
  - select.lasso
  - inspect_document
---
### 适用条件
在创建任何局部选区、组合选区、反选补集或重置选区上下文之前，建立清晰、可控的选区基线；同时明确 `select.all` 的合法用途与禁用误区。

### 禁用与豁免
- **何时不要用 `select.all`**：
  - 需要全局调整影调/色彩时，直接新建无蒙版调整层或通过 `layer.layerMask.revealAll` / `hideAll` 建蒙版即可，**无需**多此一举先 `select.all` 再 `revealSelection`；
  - 执行 `layer.smartObjects.convertToSmartObject` 或 `image.rotation.arbitrary` / `edit.transform`（常规/蒙版模式）前**严禁留有选区**（包括 `select.all` 产生的全画幅选区），否则会触发引擎拒绝。
- **何时适合用 `select.all`**：
  - 需要构造“全画幅减去主体区域”的反向选区流（先 `select.all` 再以 `select.rect` / `select.lasso` 的 `mode: "subtract"` 扣出主体，省去额外一次 `select.inverse`）；
  - 需要明确把当前残缺选区重置为覆盖整张画布的满选区，用于后续交集裁剪或基准边界校验。
- 调用 `select.inverse` 或 `mode: "subtract" | "intersect"` 前若文档当前无活动选区，命令必然报错拒绝。

### 观察证据
通过 `inspect_document` 检查状态字段 `hasSelection` 与 `selectionBounds`，确认进入选区流程前是否残留上一步的旧选区，避免新操作被旧选区静默截断。

### 推荐工具
`select.all`（全画幅选区基线）、`select.deselect`（彻底清空选区）、`select.inverse`（在已有选区上取补集）、`select.rect` 与 `select.lasso`（`mode: "replace" | "add" | "subtract" | "intersect"`）。

### 操作顺序
1. **起手清场**：凡准备开启新局部任务，先确认 `hasSelection`；若存在旧选区且不打算基于其做布尔运算，立即调用 `select.deselect`。
2. **按目标形态建立初始选区**：
   - 选小块主体/前景：直接 `select.rect` 或 `select.lasso`（`mode: "replace"`）；
   - 选“除主体外的全部周边环境”：可先 `select.all` 再 `subtract` 扣去主体，或先选主体再调用 `select.inverse`（两者择其语义更直觉者）。
3. **布尔叠加保持边界合规**：多次追加选区用 `mode: "add"`，剔除误选区用 `mode: "subtract"`，限定在指定画幅子域内用 `mode: "intersect"`；确保 `select.rect` 全部坐标为画布内整数。
4. **用完即清**：选区转化为图层蒙版后，立即执行 `select.deselect`，防止残留选区影响后续 `select.colorRange`、智能对象转换或全局几何变换。

### 风险与典型失败
- **残留选区导致后续命令报错或截断**：忘记 `select.deselect` 后直接运行 `select.colorRange`（`replace` 仅在旧选区内生效）或 `layer.smartObjects.convertToSmartObject`（因存在选区被拒）。
- **无选区状态下盲调 `select.inverse` / `subtract` / `intersect`**：直接触发参数校验拒绝，浪费交互轮次。
- **画布越界坐标**：`select.rect` 传入小数坐标或 `x + width > canvas_width` 触发拒绝。

### 验证与停止条件
`inspect_document` 确认选区范围（`selectionBounds`）准确对应目标区域，且在转为蒙版后 `hasSelection` 已回归 `false`，即完成选区生命周期管理。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 9（Making selections / Selection combination modes / Inverse & Deselect，L6760–L6810）；对齐本仓库 `selection_tools.py`（L5–L55）与 `editor.py`（L70–L71、L147–L158、L245–L246）。

---
id: masks.sky-and-color-range.002
support: Native
capability_refs:
  - select.deselect
  - select.sky
  - select.colorRange
  - select.modify.contract
  - layer.layerMask.revealSelection
  - layer.layerMask.hideSelection
  - layer.layerMask.edit
  - paint.stroke
  - layer.setAdjustment
  - inspect_document
  - inspect_mask
  - inspect_effective_mask
  - inspect_region
---
### 适用条件
需要对大面积天空、复杂穿插结构后的背景（树冠枝叶、船桅缆绳、建筑栏杆后的蓝天）、特定色域对象，或特定明暗影调区间（高光/中间调/阴影）创建非破坏性调整蒙版，而手工套索难以精准勾勒时使用。

### 禁用与豁免
- **全图新取样前严禁保留旧选区**：`select.colorRange` 在 `replace` 模式下会尊重当前活动选区；若意图全画幅取样，**必须先执行 `select.deselect`**。
- **色相预设禁传 `fuzziness`**：`select.colorRange` 使用 `reds`/`yellows`/`greens`/`cyans`/`blues`/`magentas` 时，源码禁止携带自定义 `fuzziness` 参数；需要连续控制容差时请改用 `sampledColors`（`fuzziness` 0..200）或影调模式（`fuzziness` 0..100）。
- **前景与背景色度/明度高度雷同时禁用纯色彩范围**：例如灰白建筑紧贴阴天灰云，一味拉大 `fuzziness` 只会引发大面积漏选，应结合矢量蒙版或手绘蒙版清理。

### 观察证据
先用 `inspect_document` 判断目标是否具备清晰天空边界或可分离的色彩/影调差异；挂接蒙版后，必看 `inspect_mask`（排查画幅远端被误选的同色物体，如水面倒影、蓝色招牌、衣物）与 `inspect_effective_mask`，并在 `inspect_region` 1:1 检视树枝/山脊/檐口边缘。

### 推荐工具
天空隔离首选 `select.sky`（调节 `threshold`/`softness` `0..100`）；细碎色彩或影调隔离用 `select.colorRange`（`sampledColors` 支持显式 `color` / `colors` / `points`，或选 `highlights`/`midtones`/`shadows` 配 `tonalRange`）；挂载蒙版用 `layer.layerMask.revealSelection` / `hideSelection`；屏蔽远端误选区用 `paint.stroke`（`target: "mask"`, `#000000`）；联合微调用 `layer.layerMask.edit` 与 `layer.setAdjustment`。

### 操作顺序
1. **重置选区**：执行 `select.deselect` 确保全新全画幅采样。
2. **按目标特征分流取样**：
   - 天空优先 `select.sky`（可微调 `threshold` 控制覆盖深度、`softness` 控制天际过渡）；
   - 特定物体色或树梢后蓝天用 `select.colorRange`（`select: "sampledColors"` + `points` 采 1..32 个代表点，从小到中调 `fuzziness`）；
   - 局部压高光/提阴影直接选 `highlights` / `midtones` / `shadows` 并配合 `tonalRange` 与 `fuzziness`。
3. **转蒙版并清理远端漏选**：如有细微亮暗杂边，先做 1 px 级小半径 `select.modify.contract`，随后通过 `layer.layerMask.revealSelection`（或反向保护用 `hideSelection`）挂到调整层并立即 `select.deselect`。
4. **屏蔽无关保护区**：读取 `inspect_mask`，对画面中同样命中该色彩但属于保护区的部分（如水面反光、人物蓝衣、墙面反射光），用 `paint.stroke`（`target: "mask"`, `#000000`）涂黑屏蔽。
5. **交互收尾**：用 `layer.layerMask.edit` 施以匹配边缘尺度的 `feather`，并与 `layer.setAdjustment` 交替微调至自然融合。

### 风险与典型失败
- **远端同色污染**：压暗蓝天时未涂黑水面倒影或人物衣物，导致保护区同步变暗偏灰。
- **`fuzziness` 过小切出碎斑**：色彩过渡带出现硬颗粒噪点，调色后呈现明显斑块边界。
- **参数组合非法**：`sampledColors` 同时传入 `color` 与 `points`，或六色相模式误传 `fuzziness`，均会被 `selection_tools.py` 直接拒绝。

### 验证与停止条件
`inspect_mask` 确认远端保护区已全黑隔离，`inspect_effective_mask` 过渡连续无碎噪点，`inspect_region` 1:1 沿着树梢/山脊/建筑边沿巡检无白边、黑晕或溢色即停止。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 5（Color Range adjustment layer masking，L5574–L5591）、Chapter 9（Color Range masking，L7062–L7094）；《Photoshop 修色圣典（第 5 版）》（Dan Margulis），第 18 章 §18.2–18.5；对齐 `selection_tools.py`（L55–L89）与 `editor.py`（L158–L163）。

---
id: masks.edge-classification-feather.003
support: Native
capability_refs:
  - select.rect
  - select.lasso
  - select.sky
  - select.colorRange
  - select.inverse
  - select.modify.feather
  - layer.layerMask.edit
  - inspect_effective_mask
  - inspect_region
---
### 适用条件
将任何选区转化为局部影调/色彩调整蒙版前，需要根据边界的真实光学软硬类型与当前画幅像素分辨率，决定抗锯齿策略与羽化半径（`feather`）。

### 禁用与豁免
- **禁止脱离分辨率套用固定羽化像素数**：同一物理过渡带在 1200 px 宽的网络图与 6000 px 宽的高像素原图上，所需羽化像素相差 5 倍，必须按画幅短边比例缩放。
- **需要反复迭代过渡宽度时，禁止把重羽化一次性烤死在像素选区上**：选区羽化（`select.modify.feather`）属于一次性栅格化软化；若后续可能收紧或放宽，应在选区阶段保持零或极小羽化，转为图层蒙版后改用可实时回改的 `layer.layerMask.edit(feather)`。

### 观察证据
先通过 `inspect_region` 在 1:1 原分辨率下测量待隔离边界的光学过渡宽度（像素级），将其归入以下三类边缘，再在施加调整后以 `inspect_effective_mask` 与 `inspect_region` 交叉验证。

### 推荐工具
建立选区时在 `select.rect`（尤其 `ellipse: true`）与 `select.lasso` 中保持 `antiAlias: true`；一次性软化选区用 `select.modify.feather`（`0.1..1000` px，注意 `rect`/`lasso` 创建时的内置 `feather` 上限仅为 `64` px）；优先在蒙版阶段使用非破坏性 `layer.layerMask.edit(feather)`（`0..1000` px）。

### 操作顺序
1. **三类边缘分类与羽化尺度匹配**：
   - **A 类——焦内锐利实体边界**（建筑轮廓、清晰山脊、焦内人像轮廓）：默认开启 `antiAlias: true`，局部微调仅用极小羽化（约短边的 `0.03%–0.1%`，常见 1–3 px）消除像素“贴纸线”，严禁大羽化渗过轮廓；
   - **B 类——景深虚化/柔和光学边界**（浅景深背景散景、失焦前景、毛衣/雾气边缘）：按 1:1 实测虚化过渡带宽度匹配中等羽化（通常 5–30 px，视分辨率调整），使遮罩衰减与镜头散景宽度一致；
   - **C 类——广域光影引导与氛围渐变**（压暗天空上部、柔和暗角、主体光路引导、高光纹理防压闷保护）：使用大半径羽化（常见 50–300+ px，可直达 `1000` px 上限），彻底隐藏过渡边界。
2. **优先后置参数化羽化**：用 `select.sky`/`select.colorRange`/`select.lasso` 生成干净轮廓后，挂为图层蒙版，再通过 `layer.layerMask.edit` 从小到大递增 `feather`。
3. **跨边缘双侧检验**：在强调整（如大幅压暗天空或提亮阴影）下，反选或观察保护侧边界确认未发生亮度外溢。

### 风险与典型失败
- **零羽化硬切感**：高对比调整在边缘留下锐利明暗台阶，一眼看出“剪贴拼合”。
- **硬边界套大羽化造光晕（Halo）**：在清晰山脊、建筑尖顶或人像发际线上施加数十像素羽化，把天空压暗渗入主体边缘或把主体提亮渗入背景，制造明显亮/暗镶边。
- **高光细纹理蒙版羽化不足导致发闷**：压暗建筑雕纹或木纹高光时若羽化过窄，只压暗亮峰而不动邻近暗纹，反而把局部反差压死发灰（见 `local-light.md` 防压闷原则）。

### 验证与停止条件
`inspect_effective_mask` 显示灰度衰减带宽度与目标光学边缘类型吻合，`inspect_region` 1:1 沿边界巡检无阶梯锯齿、无贴纸硬线且无发光/发黑晕圈即停止。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 9（Anti-aliasing / Feathering / Refine Edge logic，L6796–L6838、L6983–L7013）；《Photoshop 修色圣典（第 5 版）》（Dan Margulis），第 18 章 §18.4–18.5（蒙版羽化尺度与防发闷原理）；《数码摄影后期高手之路》（李涛），Ch 6.2.2 渐变过渡原则；对齐 `editor.py`（L72、L149–L156、L194–L204）。

---
id: masks.contract-expand-choke.004
support: Native
capability_refs:
  - select.rect
  - select.modify.contract
  - select.modify.expand
  - select.modify.feather
  - select.deselect
  - layer.vectorMask.add
  - inspect_effective_mask
  - inspect_region
---
### 适用条件
通过色彩范围、天空选区或套索生成的选区在高反差交界处略微偏大（吃进了背景亮/暗杂边）或略微偏小（遗漏主体最外沿 1–2 像素），需要做小幅度均匀内收（扼流/choke）或微扩时使用。

### 禁用与豁免
- **严禁对需要保持 90° 尖锐直角的矩形选区调用中大半径 `select.modify.expand`**：像素级形态学扩展以圆形核向外膨胀，会把矩形四个尖角强行平滑成圆角！若需放大矩形选区，必须用精确整数坐标重新调用 `select.rect`，或改用 `layer.vectorMask.add`。
- **禁止用大半径 `expand`/`contract` 代替重新选区**：半径远超边缘误差（例如动辄 20–50 px）会严重扭曲凹凸尖角与细长枝干结构。
- **注意画布边界行为**：默认 `applyAtCanvasBounds: false` 时，紧贴画布四边的选区边线不会被 `contract` 向内拉离画布边缘；仅当确实希望把贴边选区也从画布四边内缩（如做画幅内边框）时，才显式传 `applyAtCanvasBounds: true`。

### 观察证据
使用 `inspect_region` 1:1 观察高反差边缘是否存在 1–3 px 的亮边（white halo/fringe）或暗边溢出，判断误差是“外扩漏入背景”还是“内缩留白边”，再决定收缩或扩展方向。

### 推荐工具
去杂边扼流用 `select.modify.contract`（`radius` `1..500` px，实操去边通常 `1..3` px）；微补漏边用 `select.modify.expand`（`radius` `1..500` px）；配合极小 `select.modify.feather` 收软；矩形/硬边改用 `select.rect` 或 `layer.vectorMask.add`。

### 操作顺序
1. **先判方向与幅度**：1:1 确认杂边宽度（通常仅 1–2 px）；紧贴明亮天空的暗色前景若带白边，优先内收 `select.modify.contract`（`radius: 1` 或 `2`）。
2. **显式核对 `applyAtCanvasBounds`**：
   - 天空选区通常贴紧画布上、左、右三边，收缩天际线杂边时保持 `applyAtCanvasBounds: false`，防止天空顶部与左右边缘被误缩出未处理细白条；
   - 若刻意制作四周收边的画框选区，才开启 `applyAtCanvasBounds: true`。
3. **先形态修边、后柔和羽化**：先完成 `contract` 或 `expand`，再施加克制的 `select.modify.feather`（或转蒙版后用 `layer.layerMask.edit` 实时羽化），避免把已羽化的模糊带再次硬扩变形。
4. 转成蒙版后立即 `select.deselect`，并通过 `inspect_effective_mask` 与 `inspect_region` 复核边角。

### 风险与典型失败
- **矩形顶点变圆弧**：对门窗/画框矩形调用 `select.modify.expand`，四个直角被磨成圆角。
- **天空顶边露白缝**：在天空选区上误设 `applyAtCanvasBounds: true` 做 `contract`，导致画布顶部出现 1–3 px 未被压暗的亮边线。
- **过度收缩吞噬细结构**：对细树枝、电线、栏杆使用过大 `contract` 半径，直接把细线条从选区中完全抹断。

### 验证与停止条件
`inspect_effective_mask` 确认画布四边贴合无意外缩缝、尖角未圆化，`inspect_region` 1:1 观察高反差交界处杂色边完全消除且主体轮廓未被啃蚀，即停止修边。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 9（Expanding and shrinking selections / Expand-Contract 圆角警示 / Refine Edge Contract-Expand-Feather 顺序，L6800–L6838、L7666–L7669）；对齐 `editor.py`（L54、L72–L73、L194–L199）。

---
id: masks.pixel-mask-density-feather.005
support: Native
capability_refs:
  - layer.layerMask.revealAll
  - layer.layerMask.hideAll
  - layer.layerMask.revealSelection
  - layer.layerMask.hideSelection
  - layer.layerMask.edit
  - layer.layerMask.enabled
  - layer.layerMask.delete
  - paint.stroke
  - inspect_mask
  - inspect_effective_mask
  - inspect_region
---
### 适用条件
对调整层或像素层施加非破坏性局部控制，需要从零建立蒙版、用选区转化蒙版、用柔边笔触渐进描绘过渡，或实时非破坏性软化边缘（`feather`）与降低遮罩对比度（`density`）时使用。

### 禁用与豁免
- **严禁直接擦除像素来做局部隐藏**：像素隐藏与局部调色范围控制一律通过图层蒙版实现，确保随时可无损恢复或删除重来。
- **严禁在已有像素蒙版的图层上重复调用创建类命令**：`revealAll` / `hideAll` / `revealSelection` / `hideSelection` 均要求当前层尚无像素蒙版；如需推倒重来，须先调用 `layer.layerMask.delete` 再新建。
- **切勿混淆 `paint.stroke` 与 `paint.healingBrush` 的参数刻度**：`paint.stroke` 的 `hardness`、`flow`、`opacity` 均为 **`0..1` 小数**（如 `hardness: 0`, `flow: 0.15`），传入 `20` 或 `100` 会直接触发校验拒绝。

### 观察证据
用 `inspect_mask` 检查原始 U8 蒙版黑白绘制轮廓，用 `inspect_effective_mask` 观测叠加 `feather` 与 `density` 后的真实有效覆盖，并通过 `layer.layerMask.enabled` 快速切换开关，配合 `inspect_region` 1:1 检验过渡自然度。

### 推荐工具
全显起步用 `layer.layerMask.revealAll`（适合大面积生效、仅局部擦除保护区）；全隐起步用 `layer.layerMask.hideAll`（适合局部点亮/局部压暗，用白笔刷涂出作用区）；选区直转用 `layer.layerMask.revealSelection` / `hideSelection`；参数化微调用 `layer.layerMask.edit`（`density` `0..100`%，`feather` `0..1000` px）；手绘修补用 `paint.stroke`（`target: "mask"`）；临时盲测对比用 `layer.layerMask.enabled`；弃用重做用 `layer.layerMask.delete`。

### 操作顺序
1. **选对起手式（减法 vs 加法）**：
   - 调整层作用范围 > 50% 画幅（如全局压暗只留主体）→ `layer.layerMask.revealAll`，再用黑色 `#000000` 柔边低流量笔刷擦出主体；
   - 调整层作用范围 < 50% 画幅（如局部提亮人脸或局部压暗亮石）→ `layer.layerMask.hideAll`，再用白色 `#ffffff` 柔边低流量笔刷渐进涂出；
   - 已有精确选区 → `layer.layerMask.revealSelection`（作用选区内）或 `hideSelection`（保护选区内）。
2. **低流量分层手绘**：调用 `paint.stroke`（`target: "mask"`, `hardness: 0`, `flow: 0.1–0.25`, `points` 至少 2 个 `[x,y,pressure]` 点），多次轻叠加，严禁单笔硬边涂死；长路径拆分为多段避免超过 24,000 px 长度上限。
3. **实时调软与控反差**：调用 `layer.layerMask.edit` 调节 `feather` 柔化轮廓；若全黑遮挡区显得与调整区割裂、希望被遮挡区也温和透入少量调整效果，适度下调 `density`（如 `65`–`85`），使黑色遮罩底值均匀抬亮而不破坏原始轮廓。
4. **对比验收与清理**：用 `layer.layerMask.enabled` 切换检验蒙版真实收益；若蒙版完全走偏，直接 `layer.layerMask.delete` 重建，不留脏蒙版。

### 风险与典型失败
- **只看 `inspect_mask` 误判羽化与密度**：原始 U8 平面不含 `feather` 与 `density` 渲染效果，极易误以为羽化未生效而重复猛涂。
- **过度降低 `density` 污染保护区**：把 `density` 降得过低会让原本全黑屏蔽的肤色、雪峰或中性灰意外吃进偏色/曝光变动。
- **`paint.stroke` 仅传单点触发拒绝**：与修复笔刷不同，`paint.stroke` 源码要求 `2 <= len(points) <= 1024`，单点轻击需给出相距极近的两点。

### 验证与停止条件
`inspect_effective_mask` 显示覆盖梯度平滑自然且保护区屏蔽到位，`inspect_region` 1:1 渲染图无刷痕斑块、无亮度断层，即停止蒙版修改。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 5（Adjustment layer masks / Masks panel controls，L5527–L5569）、Chapter 9（Masking layers / Density and mask contrast，L6909–L6982）；对齐 `editor.py`（L50–L53、L69、L74–L77、L169–L193、L200–L210）。

---
id: masks.vector-bezier-hard-edge.006
support: Native
capability_refs:
  - layer.vectorMask.add
  - layer.vectorMask.edit
  - inspect_document
  - inspect_effective_mask
  - inspect_region
---
### 适用条件
隔离高分辨率照片中具有清晰硬边缘或平滑几何曲线的主体（如建筑立面、门窗框、桥梁轮廓、车辆/列车车身、工业产品、桌面规则静物），或构造可无级编辑且随时可调大羽化的规则光束/椭圆遮罩时优先使用。

### 禁用与豁免
- **不适用于毛发、飞丝、蓬松树冠、薄雾或半透明纱幔**：矢量路径为分辨率无关的二值数学轮廓，无法表达像素级不规则半透明纹理，此类边缘请用像素选区/蒙版。
- **严禁做“矢量 → 栅格化像素选区 → 再转矢量”的往返折腾**：矢量转像素为单向有损转换，应直接在调整层、图层组或像素层上保留原生矢量蒙版，并用 `layer.vectorMask.edit` 随时迭代。
- **严格遵守 `vector_tools.py` 几何合法性红线**：仅支持 `Pixel`/`Group`/`Adjustment` 且未锁定的单选图层（不在 Quick Mask）；每条子路径必须闭合、节点 `3..128`（总计 `<= 256`）、坐标为画布内整数（允许落在 `0` 与 `width`/`height` 边界上）；锚点连线构成的多边形必须简单（**禁止重复顶点、禁止三点共线折返、禁止边自相交、禁止在末尾重复首点闭合**）。

### 观察证据
用 `inspect_document` 核定目标轮廓关键顶点与曲线极值点的精确文档像素坐标，再用 `inspect_region` 1:1 放大关键转角与切线处核验贴合精度；施加矢量蒙版后必须用 `inspect_effective_mask` 观察真实覆盖（注意 `inspect_mask` 对纯矢量蒙版无存储灰度平面）。

### 推荐工具
创建矢量蒙版使用 `layer.vectorMask.add`（仅传 `path`，支持 `subpaths` 1..16 条、`fillRule: "nonzero" | "evenodd"`、`inverted` 布尔、折线点 `[x,y]` 与贝塞尔控制点 `{anchor, in?, out?, smooth?}`）；修改与微调用 `layer.vectorMask.edit`（`enabled`、`linked`、`density` `0..100`、`feather` `0..1000`、`inverted` 绝对布尔或完整替换 `path`）。

### 操作顺序
1. **精简规划锚点与手柄**：
   - 直线边界仅在转角放 `[x,y]` 顶点，绝不在直线上安插共线冗余点（否则触发 `Collinear polygon turn` 拒绝）；
   - 平滑曲线在曲率极值处放置贝塞尔节点 `{anchor: [x,y], in: [ix,iy], out: [ox,oy], smooth: true}`（手柄均为画布内绝对整数坐标，且 `in`/`out` 至少提供其一）。
2. **用有序布尔子路径处理镂空**：首条子路径默认 `op: "combine"`，内部镂空（如桥洞、窗框孔隙）作为后续子路径显式设置 `op: "subtract"`（按需可选 `intersect` / `exclude`）。
3. **反向隔离与微羽化落地**：
   - 若需保护主体、仅调整背景，在创建时设 `path.inverted: true`，或后续通过 `layer.vectorMask.edit` 单独设 `inverted: true`（注意：`edit` 中**不可**同时传入 `path` 与顶层 `inverted`，替换复杂路径时必须显式提供 `path.inverted`）；
   - 硬边建筑/产品做局部调色时，用 `layer.vectorMask.edit` 追加 `0.5–1.5` px 极微羽化匹配镜头光学过渡，避免 1:1 下显得像“数字刀切贴片”；若用作局部光束/径向柔光遮罩，则直接赋予大半径 `feather`（如 `80–400` px）。
4. **原生有效覆盖验收**：调用 `inspect_effective_mask` 确认布尔镂空与反相方向正确无误，再以 `inspect_region` 1:1 抽检角点与曲线贴合度。

### 风险与典型失败
- **零羽化强调整产生数字硬边**：真实镜头成像在 1:1 像素级存在光学软度，0 px 羽化的强色差调整会在墙边留下刺眼刀切线。
- **几何校验报错被拒**：末尾重复写入首顶点闭合、三点共线、相邻线段交叉、或在替换带曲线/多子路径的复杂路径时遗漏 `path.inverted`，均会被 `vector_tools.py` 拦截。
- **锚点坐标偏差产生双边线**：凭粗略缩略图估坐标导致轮廓偏移 3–5 px，调色后在屋檐外侧形成明显亮/暗重影边。

### 验证与停止条件
`inspect_effective_mask` 确认轮廓与镂空布尔结果准确、`inverted` 方向符合预期，`inspect_region` 1:1 抽查 2–3 个关键转角与曲线极点无偏移、无双边线且过渡贴合真实光学质感即停止。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 9（Converting vectors to pixels / Guidelines for drawing pen paths / Vector masks / Isolating an object from the background，L6784–L6789、L7808–L7907）；对齐 `vector_tools.py`（L17–L216）与 `masks.py`（L178–L184、L217–L218）。

---
id: masks.four-step-evidence-chain.007
support: Native
capability_refs:
  - inspect_mask
  - inspect_effective_mask
  - inspect_effective_filter_mask
  - inspect_region
  - inspect_document
  - layer.layerMask.enabled
  - layer.layerMask.edit
  - layer.vectorMask.edit
  - layer.smartFilter.disableFilterMask
  - layer.smartFilter.deleteFilterMask
---
### 适用条件
凡启用像素蒙版、矢量蒙版、像素+矢量复合蒙版，或检查智能对象上的智能滤镜蒙版（Smart Filter Mask）时，一律执行本四步证据链核验，防止“以为蒙版生效、实则覆盖错位或羽化被忽略”的盲修事故。

### 禁用与豁免
- **禁止仅凭 `inspect_document` 的红膜叠加缩略图宣称蒙版验收通过**：`inspect_document` 大图可能为代理缩放（`proxy: true`，原始蒙版用 `NEAREST` 缩放），且其红色叠加只代表原始存储 U8 平面（`effective_mask: "not_observed"`），**不反映 `feather`、`density` 或矢量蒙版乘积结果**。
- **严禁把图层像素蒙版的羽化行为推演到智能滤镜蒙版**：源码 `effective_masks.py`（L127–L148）与引擎 `0.10.0` 实测确认，智能滤镜混合阶段会生效 `density` 与 `enabled`（关闭时视作全白无衰减），但**会直接忽略智能滤镜蒙版的 `feather` 元数据**！需要大羽化柔边局部控制时，必须改用**调整层的像素蒙版或矢量蒙版**，或在写入智能滤镜蒙版前确保其原始 U8 采样像素本身已包含所需的柔和渐变。
- **禁止对纯矢量蒙版调用 `inspect_mask`**：`masks.py` 明确对无存储灰度平面的矢量路径抛出错误，须直接调用 `inspect_effective_mask`。

### 观察证据
按顺序集齐四层独立证据：原始存储平面（`inspect_mask`）→ 引擎实算遮罩覆盖（`inspect_effective_mask` 或 `inspect_effective_filter_mask`）→ 1:1 渲染成片交界（`inspect_region`）→ 保护区对照（全图与 1:1 保护区抽检）。

### 推荐工具
`inspect_mask`（原始 U8 存储平面，支持 `selection`、`mask-<id>`、`filter-mask-<id>`）、`inspect_effective_mask`（隔离原生渲染的 `pixel * vector` 蒙版覆盖，含 `density` 与 `feather`）、`inspect_effective_filter_mask`（隔离 8-bit 智能滤镜蒙版混合权重，明示 `feather_applied: false`）、`inspect_region`（1:1 渲染成片核查），以及开关/修正工具 `layer.layerMask.enabled`、`layer.layerMask.edit`、`layer.vectorMask.edit`、`layer.smartFilter.disableFilterMask`、`layer.smartFilter.deleteFilterMask`。

### 操作顺序
1. **第 1 步——原始蒙版排查（`inspect_mask`）**：若存在像素蒙版或选区，先查原始 U8 平面是否存在未涂净的孤立噪点、远端误选区或截断硬缝（纯矢量蒙版跳过此步直进第 2 步）。
2. **第 2 步——真实覆盖核验（`inspect_effective_mask` / `inspect_effective_filter_mask`）**：
   - 图层像素/矢量蒙版：调用 `inspect_effective_mask` 校验叠加 `density`、`feather` 与 `pixel * vector` 乘积后的真实 8-bit 覆盖率（同时牢记其不包含图层 `opacity`、混合模式、父组剪贴与滤镜输出）；
   - 智能滤镜蒙版：调用 `inspect_effective_filter_mask` 确认滤镜混合权重及 `stack_enabled` / `mask_enabled`，牢记 `feather` 标志无效；若滤镜硬边无法消除，考虑 `layer.smartFilter.disableFilterMask` 对比或 `layer.smartFilter.deleteFilterMask` 移除并改由带羽化蒙版的调整层承担局部调整。
3. **第 3 步——1:1 成片边界质检（`inspect_region`）**：沿主体与背景高反差交界（山脊、屋檐、树冠、发际线）截取 1:1 原分辨率成片，检查有无亮/暗光晕、色边残留、锯齿或 8-bit 渐变色带。
4. **第 4 步——保护区专项抽检（`inspect_region` + `inspect_document`）**：对意图卡中声明的保护对象（肤色、雪峰高光、中性灰建筑、远端水面倒影）做 1:1 核查，并按需开关 `layer.layerMask.enabled` 确认保护区未被误改或因 `density < 100` 被静默渗透。

### 风险与典型失败
- **错把智能滤镜蒙当成可实时羽化的图层蒙版**：以为调大了滤镜蒙版羽化就能柔化局部高斯模糊或 Camera Raw 边界，实际输出依然是硬切边。
- **忽略多蒙版相乘效应**：同一图层同时挂有像素蒙版和矢量蒙版时，最终覆盖为两者乘积；只看像素蒙版原始图却没跑 `inspect_effective_mask`，容易困惑为何部分区域失效。
- **漏查保护区导致“修亮局部却染脏主体”**：只盯着修改区局部裁片，忽略了远端保护区因低 `density` 或漏选产生的偏色。

### 验证与停止条件
四步证据全部闭合：原始蒙版干净、有效覆盖平滑且无引擎羽化误区、1:1 成片交界零光晕/零色边、全部保护区完好无损，方可放行进入下一编辑阶段。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 5 & Chapter 9 蒙版核查原则；对齐本仓库 `masks.py`（L1–L7、L152–L258）、`effective_masks.py`（L1–L194）及 `docs/aesthetic-skills-plan.md` §6 v0.2 四步证据链标准。
