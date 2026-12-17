# LAB 启发视觉诊断与 RGB 8-bit 近似转译专题（LAB-Inspired）

> **诚实引擎边界声明**：**PhotoCraft CLI `0.10.0` 不支持 LAB 色彩空间**，仅运行于 **RGB 8-bit** 管线，且不含 `Apply Image`、独立 A/B 对立色通道曲线或 `Blend If`（注意：引擎已实测原生开放 `Luminosity` 与 `Color` 混合模式，可在 RGB 8-bit 内分离明度与色彩层，但仍不等价于宽色域 LAB 空间的数学正交 A/B 通道）。本专题绝不宣称能在 RGB8 内复现 LAB 的数学正交性，而是提炼 Dan Margulis *Photoshop LAB Color* 中最具普遍价值的四项**视觉诊断与审美方法论**（明度 vs 色彩解耦诊断、“峡谷难题”低饱和相近色分离、*Going Too Far, and Then Coming Back* 分支过推回调法、色域-明度物理耦合边界），将其诚实转译为 RGB 8-bit 下基于 `curves` + `Luminosity`/`Color` 混合模式 + `vibrance` + `hslHue`/`hslSat`/`hslLum` + `colorBalance` + 低 `opacity` 的可控路径，并在下方附完整 `Unsupported` LAB 实操禁区表。

## `Unsupported` LAB 实操禁区表（严禁尝试或伪装）

| 原书 LAB 经典实操 | 为何在 PhotoCraft 不可执行 | 严禁的错误伪装 | 合法处理方式 |
|---|---|---|---|
| **RGB ↔ LAB 模式转换** | 引擎固定 RGB 8-bit（`colorspace:Lab` 不受控） | 谎称已转 LAB 通道 | 诚实声明，改用 RGB8 分步近似或 `pause` + `handoff` |
| **A / B 曲线绕中性原点对称旋转（劈开同一色相内微差）** | RGB 三通道与明度耦合，无正交红绿/黄蓝对立轴 | 猛扭全局 `saturation` 或极端拉 `hslHue` | 改用卡片 2：`vibrance` + 小幅 `hslHue`/`hslSat`/`hslLum` + 选区保护 |
| **Man from Mars 劈色 / A 或 B 通道反相 / 虚构色压回色域** | 依赖 LAB 宽于 RGB 的虚构色空间与独立 A/B 通道 | 强拉极端 RGB 通道曲线制造假色 | 标为 `Unsupported`；需要时 `handoff` 外部完成 |
| **仅锐化 L 通道 + 仅模糊 A/B 通道除彩噪** | 无独立 L/A/B 通道；`gaussianBlur` 作用于全 RGB 通道（但锐化层可切 `Luminosity` 混合模式隔离彩边） | 用整层 `filter.blur.gaussianBlur` 冒充 AB 模糊 | 改用 `filter.cameraRaw` 的 `noiseColor`（温和）+ `Luminosity` / `Darken`/`Lighten` 控晕锐化 |
| **`Apply Image` / `Channel Mixer` / `Blend If` 跨通道混合** | 均未在受控 63 条命令中开放 | 用 `Overlay` 冒充 `Luminosity`/`Color` | 改用 `select.colorRange` + 羽化像素蒙版 + 调整层低 `opacity` |

---

## 卡片 1：明度问题 vs 色彩问题解耦诊断与 RGB8 分步转译

---
id: technique.lab.luma-vs-chroma-diagnosis.001
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.vibrance
  - layer.newAdjustmentLayer.colorBalance
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.contrast
  - cameraRaw.pointCurve
  - cameraRaw.vibrance
  - cameraRaw.saturation
  - cameraRaw.hslSat
---

### 适用条件
- 面对同时“发灰扁平（缺明度反差）”又“色彩沉闷或偏色（色彩问题）”的照片，需要在诊断和执行上清晰区分两类缺陷，防止在 RGB 8-bit 下拉反差时顺带把肤色、晚霞或花朵推向失真过饱和时。

### 禁用与豁免
- Mode A（只读评片）仅用此思维拆解问题并给建议，不执行修改；Mode B（机械指令）禁止触发。
- 原图明度与色彩均已平衡，或用户明确追求胶片直出高饱和耦合观感时，无需拆步回调。
- **近似偏差声明**：PhotoCraft 仅支持 RGB 8-bit 且无 LAB 空间，但已原生开放 `Luminosity` 与 `Color` 混合模式；可将反差曲线层设为 `blend: "Luminosity"`、校色层设为 `blend: "Color"` 以隔离大部分明度-色彩互扰，但 RGB 8-bit 在极亮/极暗处仍存在色域裁剪边界，与 LAB L/AB 通道操作并非完全数学等价。

### 观察证据
- 通过 `inspect_document` 拆解两项独立问题：① 明暗层次（黑白骨架）是否立体？② 相邻元素的色相与纯度是否准确可分？
- 通过 `analyze_image` 核查三通道直方图是整体缩在中段（主属明度反差问题），还是单通道明显偏置或提前顶边（主属色偏/溢色风险）。

### 推荐工具
- 明度反差段：`layer.newAdjustmentLayer.curves` 或 Smart Object 上 `filter.cameraRaw`（`pointCurve`、`contrast`）；
- 色彩解耦与微调段：`layer.newAdjustmentLayer.vibrance`、`layer.newAdjustmentLayer.colorBalance`（务必开启 `preserveLuminosity: true`）、`cameraRaw.vibrance` / `saturation` / `hslSat`，以及 `layer.setProps`（控制低 `opacity`）。

### 操作顺序
1. **意图卡双轨拆解**：动滑杆前把“明度层次目标”与“色彩关系目标”分开写清，禁止在同一调整步里同时堆强反差与强饱和。
2. **先立明度骨架**：用温和 `layer.newAdjustmentLayer.curves` 或 `cameraRaw.pointCurve` 拉开主体立体感，此时只盯明暗层次，暂不纠结颜色略微变艳。
3. **定向回收 RGB 耦合增艳**：反差定型后立刻检视高饱和区与人像肤色；若被曲线顺带推艳，先用轻微负向 `cameraRaw.saturation` / `hslSat` 或 `layer.newAdjustmentLayer.vibrance` 把纯度拉回安全水位。
4. **独立执行色彩微调并低不透明度融合**：新建 `layer.newAdjustmentLayer.colorBalance`（`preserveLuminosity: true`）或温和 HSL 调整色彩倾向，通过 `layer.setProps` 下调 `opacity` 精准控制介入比例。

### 风险与典型失败
- **反差与饱和度同向叠加**：同时推高 `contrast`、陡峭 S 曲线与 `saturation`，导致红/蓝通道截断、肤色橘红、花瓣纹理糊成一片。
- **试图在已截断后靠降饱和挽救**：单通道一旦先顶死 255，事后降饱和只会得到发灰发脏的假色块，无法救回原细节。

### 验证与停止条件
- `analyze_image` 确认三通道未现意外高光或暗部剪切；
- `inspect_region` 1:1 检查主体高饱和与浅色过渡带立体感明确、无刺眼溢色即停止。

### 来源定位（书名 / 版本 / 章节）
- *Photoshop LAB Color: The Canyon Conundrum*（Dan Margulis，第 1 版，©2006）：Chapter 1（L219）、Chapter 2（L400–L402）、Chapter 3（L722–L736）、Chapter 14 *Once for Color, Once for Contrast*（L5845–L5858）。

---

## 卡片 2：“峡谷难题”——低饱和相近色群的色彩距离拉开（RGB8 近似路径）

---
id: technique.lab.canyon-conundrum-rgb8-approx.002
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - analyze_image
  - create_checkpoint
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.vibrance
  - cameraRaw.hslHue
  - cameraRaw.hslSat
  - cameraRaw.hslLum
  - cameraRaw.pointCurve
  - layer.newAdjustmentLayer.colorBalance
  - select.colorRange
  - select.modify.feather
  - layer.layerMask.hideSelection
  - layer.layerMask.edit
  - layer.setProps
---

### 适用条件
- 画面存在大片低饱和相近色系（如峡谷红褐与灰褐岩层、草原枯黄与灰绿、古旧木石、阴天微冷暖过渡）导致直出观感单调灰闷，需要模拟人眼同时对比效应拉开色彩距离时。

### 禁用与豁免
- **鲜艳色共存反例**：画面若已含高饱和锚点（艳红花朵、鲜艳晚霞、纯蓝天空或醒目服饰），严禁无保护地全图强拉色彩距离，否则鲜艳区会瞬间溢出色域糊成死块。
- 用户明确要求极简低饱和灰调氛围时豁免。
- **近似偏差声明**：LAB 中可通过旋转 A/B 曲线把窄区间内细微偏绿与偏品红直接双向劈开并配合 `Blend If` 排斥高饱和区；PhotoCraft 在 RGB8 下无 LAB 与 `Blend If`，改以 **`vibrance` + 相邻色段小幅 `hslHue`/`hslSat`/`hslLum` 反向错位 + `select.colorRange` 蒙版保护高饱和点缀**近似实现，分离上限低于 LAB 且 `hslHue` 过猛极易撕出 8-bit 色相断层。

### 观察证据
- 通过 `inspect_document` 确认画面属于“低饱和窄色相聚拢型”，并标出画框内是否存在需要蒙版豁免的少量高饱和主体或中性白/灰参照；
- 通过 `analyze_image` 确认无未修正的明显全局色偏（带着色偏拉色差只会把色偏成倍放大）。

### 推荐工具
- Smart Object 上 `filter.cameraRaw`（`vibrance`、`hslHue`、`hslSat`、`hslLum`、`pointCurve`）+ 可选 `layer.newAdjustmentLayer.colorBalance`（`preserveLuminosity: true`）；
- 高饱和保护隔离：`select.colorRange` + `select.modify.feather` + `layer.layerMask.hideSelection` + `layer.layerMask.edit` + `inspect_effective_mask` + `layer.setProps`。

### 操作顺序
1. **先锚定基线并清除系统偏色**：调用 `create_checkpoint`；若原图整体偏青或偏黄，先做中性校准再谈色彩分离。
2. **用 `vibrance` 唤醒弱饱和潜色**：在 `filter.cameraRaw` 中温和推升 `cameraRaw.vibrance`（约 `+8` 至 `+20`，避免粗暴推 `saturation`），优先放大弱饱和相近色之间的微小色差。
3. **相邻色相带小幅反向错位**：通过 `cameraRaw.hslHue` 将易混的相邻色段做**极克制反向微推**（通常限制在 `±5` 至 `±15`，例：岩壁中红橙略向红稳、黄略向金暖，或草地中绿微向青绿、黄控饱和），同步辅以轻度 `hslSat` 与 `hslLum` 制造明暗微差强化分离感。
4. **隔离保护高饱和点缀与中性区**：若画框中同时存在红花、晴空或人像皮肤且被牵连，立即用 `select.colorRange` 选中保护色域加柔化羽化，挂载 `layer.layerMask.hideSelection`（并用 `inspect_effective_mask` 核验）遮蔽受保护区；最后以低 `opacity` 收敛整体力度。

### 风险与典型失败
- **未先纠偏就分离**：微弱偏色成倍恶化，中性灰石头与白云被染脏。
- **`hslHue` 幅度过大撕出 8-bit 断层**：岩石或树叶交界出现生硬色相阶梯（Posterization）与块状彩噪。
- **连带拉爆鲜艳花朵/皮肤**：背景刚有层次，高饱和主体已单通道溢出丢纹理。

### 验证与停止条件
- `inspect_region` 1:1 检查相近色过渡带、中性灰参照与高饱和保护区：相近色已显现自然冷暖节奏，无色相断层、无彩噪炸裂且白雾/皮肤/花朵未受污染，`analyze_image` 无新单通道剪切即停止。

### 来源定位（书名 / 版本 / 章节）
- *Photoshop LAB Color: The Canyon Conundrum*（Dan Margulis，第 1 版，©2006）：Chapter 1 *The Canyon Conundrum*（L9–L260）、Chapter 2（L506）、Chapter 16 *A Face Is Like a Canyon*（L6870–L6875）；
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 4 章 §4.1–4.7（L2564–L2938）、第 19 章 §19.5（L10688–L10720）。

---

## 卡片 3：*Going Too Far, and Then Coming Back* 分支过推回调法

---
id: technique.lab.going-too-far-and-coming-back.003
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - compare_last_edit
  - create_checkpoint
  - restore_checkpoint
  - create_branch
  - switch_branch
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.vibrance
  - layer.newAdjustmentLayer.hueSaturation
  - layer.newAdjustmentLayer.colorBalance
  - layer.setProps
---

### 适用条件
- 面对无唯一客观数值标准的主观色彩分离、冷暖氛围或局部立体感增强，一次精准猜中最佳参数很难，需要借“刻意略推过头 → 暴露脆弱区 → 大幅回调不透明度”的方法快速定位自然甜点时。

### 禁用与豁免
- Mode B 精确机械指令禁止做过推测试；严禁在破坏性扁平层上过推（失去无损回拉能力）。
- **RGB 8-bit 防硬截断红线**：过推幅度约高于预期 1.5–2 倍即可，**严禁推到把三通道切平为 0 或 255 死块**（硬截断产生的坏边缘在降低 `opacity` 后仍会污染底图）。

### 观察证据
- 过推后用 `compare_last_edit` 与 `inspect_document` 快速识别两项关键情报：① 该调整方向究竟在哪些区域带来了真实层次收益；② 画面中**最先崩坏的薄弱区**在哪里（天空先出噪？皮肤先发红？高光先洗白？）。

### 推荐工具
- 安全锚定与并行对比：`create_checkpoint`、`restore_checkpoint`、`create_branch`、`switch_branch`；
- 独立非破坏性承载层：`layer.newAdjustmentLayer.curves` / `vibrance` / `hueSaturation` / `colorBalance` + `layer.setProps`（回调 `opacity` 至低比例甜点 `0.15–0.50`）。

### 操作顺序
1. **建检查点或分叉护航**：动手前调用 `create_checkpoint`；若同时犹豫多条色彩方向（如清冷分离 vs 暖润分离），用 `create_branch` 并行实验。
2. **在独立调整层上适度过推**：将单层参数推到比预期高约 1.5–2 倍（绝不触碰 0/255 硬剪切），以肉眼直观验明方向是否真正拉开主体层次，并定位最早出现瑕疵的脆弱区。
3. **大幅回调至克制甜点**：确认方向有效后，用 `layer.setProps` 将该层 `opacity` 大幅拉回（例如先降至 `0.20–0.40`），再微调至“关掉图层会觉得略平、打开图层却完全看不出人工痕迹”的平衡点。
4. **切回原图打破视觉适应**：盯过推版本太久会让大脑麻木而回拉不足——务必调用 `switch_branch` 或开关图层对比原图基线；若收益模糊或污染保护区，果断关闭图层或 `restore_checkpoint` 止损。

### 风险与典型失败
- **过推荒谬致 8-bit 不可逆截断**：把通道推成死色块后再降到 15% 不透明度，仍会在过渡带混入生硬断层边缘。
- **未切回原图重置视觉适应**：从极浓版退回一半自以为很克制，实际成片依然严重用力过猛。

### 验证与停止条件
- `inspect_document` 全图与 `inspect_region` 1:1 复检：单独审视成片自然真实无修图感，对照原图又有清晰可辨的层次提升，且最脆弱薄弱区零伪影即停止。

### 来源定位（书名 / 版本 / 章节）
- *Photoshop LAB Color: The Canyon Conundrum*（Dan Margulis，第 1 版，©2006）：Chapter 1 *Going Too Far, and Then Coming Back*（L290–L342）、Chapter 7 *By the Numbers and by the Instinct* / *When to Go Too Far*（L3066–L3104）。

---

## 卡片 4：色域-明度物理耦合边界（防高光洗白与暗黄发脏）

---
id: technique.lab.gamut-lightness-coupling-boundary.004
support: Conceptual
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - restore_checkpoint
---

### 适用条件
- 处理落日强光、亮蓝晴空、高纯度花瓣/红衣、霓虹灯牌或深暗场景暖黄灯光等极端明度与高饱和并存的画面，用于预判物理上限、诊断“高光彩区突然洗白、暗黄发脏成褐、亮红变橘黄”根因并指导止损回退时。

### 禁用与豁免
- 本卡为**物理色域规律与视觉诊断原则（Conceptual）**，不执行任何颜色空间转换或虚构色技巧，仅用于设定预期上限与拦截无效强推。

### 观察证据
- 通过 `analyze_image` 检查单通道（尤见 R 与 B 通道）是否在 255 亮端或 0 暗端出现尖峰截断；
- 通过 `inspect_region` 1:1 观察落日周边云缘、亮光花瓣或强彩霓虹是否已变成突兀惨白斑块、色相偏转（红偏橘、蓝偏青白）或出现白色假晕边。

### 推荐工具
- 诊断：`inspect_document`、`analyze_image`、`inspect_region`；止损：`restore_checkpoint`。

### 操作顺序
1. **建立 RGB8 色域锥体直觉**：在真实 RGB 8-bit 色域中，顶部顶点只能是纯白 `(255,255,255)`，底点只能是纯黑 `(0,0,0)`——**不存在“极亮同时极纯”的颜色**。不同色相天然对应不同最大纯度明度带：黄色最亮、绿与青居中、红与品红偏中暗、纯蓝最暗。
2. **识破并化解不可能诉求**：
   - 面对“落日/花瓣既要极亮又要极艳”：明度推高必然被迫洗白，想要色彩浓郁必须适度压回周边高光亮度，或保留太阳中心合法留白、集中强化外围中亮过渡色来营造视觉璀璨感；
   - 面对“深暗区域加出明快纯黄”：黄色只有在高明度才显得明亮纯正，强行在阴影灌黄只会退化成浑浊脏褐色。
3. **单通道截断即刻止损**：一旦 `analyze_image` 发现高光彩区单通道撞墙 255，停止继续拉饱和度（对 255 像素加饱和完全无效且恶化周边断层），立即回调曝光/高光或 `restore_checkpoint` 重调。

### 风险与典型失败
- **对已触顶 255 的晚霞或花瓣疯狂加饱和**：色彩无法再浓，反而让高光边界裂开刺眼色带与惨白空洞。
- **在暗部硬补黄色**：整片阴影变得泥泞发褐、丧失通透度。

### 验证与停止条件
- `analyze_image` 确认关键彩色主体无非预期的单通道截断，`inspect_region` 1:1 下彩色高光过渡平滑自然、无惨白断裂与脏褐暗部即达到安全边界。

### 来源定位（书名 / 版本 / 章节）
- *Photoshop LAB Color: The Canyon Conundrum*（Dan Margulis，第 1 版，©2006）：Chapter 2 *An Introduction to the Imaginary* / *So Hurry Sundown, Be on Your Way*（L546–L699）、Chapter 5 *Houston, We Have a Problem*（L1835–L1854）。

---

## 卡片 5：`Unsupported` LAB 实操禁区与外部交接协议

---
id: technique.lab.unsupported-ab-channel-zone.005
support: Unsupported
capability_refs:
  - inspect_document
  - search_commands
  - describe_command
  - pause
  - handoff
  - resume
---

### 适用条件
- 当用户或参考教材明确要求执行依赖 LAB 色彩空间本身的实操流程（LAB 转换、AB 通道独立曲线/反相、Man from Mars 劈色、L 通道单独锐化 + AB 通道高斯/表面模糊、`Apply Image` 通道混合、`Channel Mixer`、`Blend If` 或 `Luminosity`/`Color` 模式）时，立即触发本边界卡。

### 禁用与豁免
- **严禁越界假装实现**：绝不编造未注册命令，绝不用 `Overlay` 冒充 `Luminosity`/`Color`，绝不用整层 `filter.blur.gaussianBlur` 冒充 LAB A/B 通道模糊除彩噪。
- 若用户接受视觉目标导向的 RGB8 近似路径，转用本文件卡片 1–3；若用户坚持必须原生 LAB 实操，则必须停止模拟并走外部交接。

### 观察证据
- 对照 `generated/capability-index.json` 的 `pipeline_constraints`（`color_space: "RGB"`, `bit_depth: 8` 及 `unsupported_notable`），或以 `search_commands` / `describe_command` 核验 live 受控能力。

### 推荐工具
- `inspect_document`、`search_commands`、`describe_command`；外部交接链路：`pause` → `handoff`（导出可编辑 `.pcraft`）→ 外部完成后 `resume`。

### 操作顺序
1. 准确识别用户请求中对 LAB 空间、单通道运算或未放行混合模式的依赖。
2. 坦诚向用户说明 PhotoCraft CLI `0.10.0` 当前固定为 RGB 8-bit，不支持 LAB 通道实操，绝不谎称已完成 LAB 处理。
3. 将技术手段还原为真实视觉意图（如“拉开低饱和岩石层次”或“提反差不拉爆肤色”），向用户提供清晰二选一：
   - **选项 A（RGB8 近似执行）**：采用本专题卡片 1–3 的受控近似方案，并事先告知分离上限与耦合偏差；
   - **选项 B（外部软件接力）**：在 PhotoCraft 完成前期基础几何与影调后，调用 `pause` 与 `handoff` 移交外部软件完成 LAB 专属步骤，完成后 `resume` 接回。

### 风险与典型失败
- 硬套 LAB 教程发出非法命令导致报错，或暗中拿全层高斯模糊/错误混合模式破坏整张画面清晰度与色彩。

### 验证与停止条件
- 会话全程零非法命令尝试与零伪 LAB 模拟；用户已明确知晓管线边界并选定 RGB8 近似方案或外部交接路线即停止。

### 来源定位（书名 / 版本 / 章节）
- *Photoshop LAB Color: The Canyon Conundrum*（Dan Margulis，第 1 版，©2006）：Chapter 1（L117–L141）、Chapter 5（L1556–L1854）、Chapter 7（L3141–L3238）、Chapter 8–12（L3260–L5413）、Chapter 14–16（L5930–L6986）；
- 仓库能力真值：`generated/capability-index.json`（`pipeline_constraints`）。
