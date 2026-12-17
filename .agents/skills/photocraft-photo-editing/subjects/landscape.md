# 风光摄影专库（Landscape）

> **题材隔离声明**：本文件仅适用于自然风光、雪山、晨雾、云海、峡谷、森林与水景等户外地貌题材。风光规则中的去雾（`cameraRaw.dehaze`）、天空压暗与地貌微反差策略**严禁串入人像肤质处理**；同时**严禁将建筑题材的 100% 垂直线强制拉直规则串入自然山体或林木构图**。

## 题材决策速览

- **专属视觉重心**：确立清晰的三层空间纵深与视觉落点（典型秩序为“前景适度压沉 → 中景受光主体突出 → 背景天空/云层克制衬托”），让视线自然抵达核心山峰、光线通道或大气氛围，而非被亮白浮云或杂乱亮前景抢戏。
- **保护对象清单**：
  - 晨雾、云海、散射薄光与空气透视距离感；
  - 受光雪峰、冰川与高亮云层内部的细腻微纹理（不打成 255 死白平台）；
  - 非黄金时段（正午冷峻花岗岩、阴天森林、云荫雪面）的真实冷暖现场光感；
  - 自然绿植的暖黄绿生态基底与晴朗天空的平滑 8-bit 渐变（山脊、树冠轮廓无白边/暗晕）。
- **禁忌清单**：
  - 严禁把自然晨雾、水汽当作雾霾强行正向推高 `cameraRaw.dehaze`；
  - 严禁把天空压暗至比地面/水面物理倒影更暗，或在山脊线拉出明显亮/暗光晕；
  - 严禁把所有阴天、正午、冷峻雪山强套“日落金黄高反差”模板；
  - 严禁在画面已含高饱和晚霞或鲜艳主体时全图暴力拉饱和度或色相分离。

---

## 卡片 1：大气氛围保护、非黄金时段光质与三层空间层级

---
id: subject.landscape.atmosphere-and-hierarchy.001
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - create_checkpoint
  - filter.cameraRaw
  - layer.smartObjects.convertToSmartObject
  - layer.smartFilter.setParams
  - layer.newAdjustmentLayer.curves
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.whites
  - cameraRaw.blacks
  - cameraRaw.dehaze
---

### 适用条件
- 任何自然风光后期起手阶段（雪山、晨雾林地、云海、峡谷岩壁、阴天海岸或正午高山地貌），需要确立画面核心表达（氛围感 vs 纹理峻峭感）、保护雪云高光微纹理并规划前/中/后三层主次关系时。

### 禁用与豁免
- Mode A（只读评片）只输出空间层级与保护项诊断，不执行任何编辑；Mode B（精确机械指令）不得触发本卡。
- 若画面确属破坏远山可读性的污染灰霾且用户明确要求“清透锐利远景”，允许小幅度正向使用 `cameraRaw.dehaze`，但不可连带压死近景阴影与破坏远景空气距离感。

### 观察证据
- 通过 `inspect_document` 识别风光“统一思想”：若核心表达是雾气散射、晨曦静谧或阴天柔和线条，低反差与隐没远景即为主体，须显式写入意图卡 `preserve`；同时评估前景、中景主峰与背景白云是否等权发亮导致失去落点。
- 通过 `analyze_image` 核查雪峰受光面与亮云的亮端剪切比例，并用 `inspect_region` 1:1 确认高光区域是否仍保留微弱阶调纹理。

### 推荐工具
- `create_checkpoint` 锚定基线；Smart Object（`layer.smartObjects.convertToSmartObject`）上挂载 `filter.cameraRaw`，克制使用 `cameraRaw.highlights`、`shadows`、`whites`、`blacks` 与双向 `dehaze`；配合独立 `layer.newAdjustmentLayer.curves` 梳理三层影调节奏。

### 操作顺序
1. **先判题材主轴与现场光质**：在意图卡中明确本图属于“大气氛围型”还是“侧光地貌纹理型”；正午冷蓝岩壁、云荫雪面应顺势保留冷峻光质，严禁无脑拉暖套用黄金时段模板。
2. **确立三层主次与雪云微纹理保护**：用温和 `cameraRaw.highlights` 收回雪峰与白云高光细节，留出细腻微纹理而非推成死白；克制提亮 `cameraRaw.shadows`，避免前景与远山一样明亮而抹平立体纵深。
3. **审慎双向控制 `cameraRaw.dehaze`**：
   - 雾景、晨曦、云海默认保持 `dehaze: 0`，或仅在追求画意留白时极轻负向微调柔化远景空气层；
   - 灰霾发闷且需清透时，在基础影调之后小幅正向推进，并随时防止暗部迅速压黑、天空发青紫。
4. **全图与 1:1 双检**：通过 `inspect_document` 检查缩略图第一视觉落点是否稳停主体，并以 `inspect_region` 检视雪面、云边纹理无断层。

### 风险与典型失败
- **误把自然雾气当灰霾清除**：强拉 `cameraRaw.dehaze` 将富有空间纵深的薄雾毁成僵硬脏暗块，丧失景深空气透视。
- **全图等权提亮**：把阴影与前景全部拉亮，画面扁平无主次，白云反客为主压过受光山峰。
- **雪面与云层过曝打平**：盲目拉高 `whites` 或强 S 曲线，导致 RGB 8-bit 亮端截断为 255 塑料死白块。

### 验证与停止条件
- `inspect_document` 缩略图下前/中/后三层纵深清晰、第一视线直达受光主体或核心氛围；
- `inspect_region` 1:1 确认雪峰与白云保留细腻微纹理、原定保护的雾气与冷暖光感完好，即停止叠加全局反差与去雾。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，人民邮电出版社 2012 年第 1 版）：第 1 章 L436–L441、第 5 章《光线》L1289–L1344、第 6 章 L1574–L1602、第 13 章《神话#6》L4163–L4201；
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 4.4.1（L2369–L2440）、Ch 10.9–10.10（L5280–L5428）。

---

## 卡片 2：天地分区控光、防山脊白边与三层冷暖分离

---
id: subject.landscape.sky-separation-and-warm-cool.002
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - analyze_image
  - select.sky
  - select.modify.feather
  - select.deselect
  - layer.newAdjustmentLayer.exposure
  - layer.newAdjustmentLayer.curves
  - layer.layerMask.revealSelection
  - layer.layerMask.edit
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.pointCurveBlue
  - cameraRaw.pointCurveRed
  - cameraRaw.hslLum
---

### 适用条件
- 风光画面存在明显天地大光比（天空偏亮发白、地面偏暗发闷），需要在压回天空云层层次的同时，自然建立受光暖调与冷空冷影的三层冷暖呼应，且防止山脊、树冠交界产生刺眼白边或暗晕时。

### 禁用与豁免
- 高原晴空本身已呈深邃湛蓝时，禁止继续大幅压暗天空或拉低 `cameraRaw.hslLum` 蓝明度，否则天空发黑失真并引爆 8-bit 色带噪点。
- 若画面不存在明显天空区域，或阴天纯白平天并无云层纹理可挖，禁止强压天空制造脏灰块。

### 观察证据
- 通过 `inspect_document` 核对天空与地面/水面倒影的物理亮度关系（自然光下天空通常不应暗于平静水面的直接倒影），并观察山脊线与树冠边缘复杂度。
- 建蒙版后必须调用 `inspect_effective_mask` 核验 `select.sky` 在山脊、尖峰与枝叶缝隙处的真实有效覆盖，再在 1:1 `inspect_region` 下检查交界是否漏选产生白边或压出暗晕。

### 推荐工具
- 天空隔离压暗：`select.sky` + `select.modify.feather` + `layer.newAdjustmentLayer.exposure` / `layer.newAdjustmentLayer.curves` + `layer.layerMask.revealSelection` + `layer.layerMask.edit`；
- 辅以极克制的 `cameraRaw.hslLum`（蓝/青段）；
- 冷暖分离：独立 `layer.newAdjustmentLayer.curves`（蓝/红分通道）或 Smart Object `filter.cameraRaw` 的 `cameraRaw.pointCurveBlue`、`cameraRaw.pointCurveRed`。

### 操作顺序
1. **天空控光两步走（先选区减曝、后微调蓝明度）**：调用 `select.sky`（视山脊复杂度设置温和 `softness`）并酌情 `select.modify.feather`，新建独立的 `layer.newAdjustmentLayer.exposure`（温和负值）或 `curves` 层挂载 `layer.layerMask.revealSelection` 压回天空整体亮度，立即 `select.deselect`。仅在仍需微雕蓝天深度时才辅以轻度 `cameraRaw.hslLum` 压蓝，严禁靠单拉蓝明度硬压天空。
2. **校验山脊与树冠蒙版衔接**：调用 `inspect_effective_mask` 观察山脊边界；若发现交界过硬或出现亮白缝隙，用 `layer.layerMask.edit` 微调 `feather`/`density` 或降低该调整层 `opacity`（`layer.setProps`），确保天地过渡服从物理光线。
3. **温和分通道曲线拉出三层冷暖呼应**：在日出、日落或晴朗侧光风光中，利用独立 `layer.newAdjustmentLayer.curves`（或 `pointCurveBlue`/`pointCurveRed`）做极柔和的蓝通道 S 形微调（亮部微抬添清冷空气感或按需反向让受光暖云偏金、暗部微下压/微调红青平衡），使“前景暗影—受光中景—远空背景”形成克制冷暖节奏，避免廉价重口“橙青滤镜感”。
4. **1:1 边缘与色带复检**：用 `inspect_region` 抽检山脊线、树梢及晴空渐变带，确保无暗晕、白边与 8-bit 阶调断层。

### 风险与典型失败
- **直接猛降 `hslLum` 蓝色压天**：导致山脊与树冠四周浮现僵硬白边/深灰边，并在天空平缓渐变区炸出 8-bit 条纹与暗部彩噪。
- **天空压得比水面反光更暗**：破坏自然光学逻辑，整张风光立即显出强烈伪 HDR 合成感。
- **冷暖曲线过猛**：雪面与白云被染成脏黄或荧光青蓝，丧失干净中性高光参照。

### 验证与停止条件
- `inspect_effective_mask` 显示天空边界过渡自然、未误侵主峰亮面；
- `inspect_region` 1:1 下山脊/树梢无白边暗晕、蓝天平滑无色带、`analyze_image` 无通道新剪切即停止。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，2012 年第 1 版）：第 10 章《扩印》L2676–L2690、L3001–L3016；
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 5.2.1（L2945–L2991）、Ch 10.9（L5280–L5391）。

---

## 卡片 3：自然绿植“保绿控黄”与天空“保青蓝抑紫”

---
id: subject.landscape.foliage-and-sky-asymmetry.003
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.hslHue
  - cameraRaw.hslSat
  - cameraRaw.hslLum
  - layer.newAdjustmentLayer.hueSaturation
  - layer.setProps
  - select.sky
  - layer.layerMask.revealSelection
---

### 适用条件
- 森林、草原、溪谷、梯田或蓝天白云主导的风光照片，对称增加饱和度容易让草木发黄发焦、蓝天偏紫发闷，需要拉开不同树种深浅绿层次并保持晴空干净青蓝时。

### 禁用与豁免
- 秋季金黄银杏/红叶林、日落金光染色草原或用户明确要求“复古暖黄胶片调”时，禁止机械压黄保绿。
- 热带青绿泻湖或晚霞紫红天光场景，禁止套用常规蓝天色相规则。
- **近似偏差声明**：原书（Margulis LAB）靠让 LAB A 曲线比 B 曲线更陡实现对称轴级非对称分离；PhotoCraft 仅支持 RGB 8-bit 且无 LAB 独立对立色轴，本卡改以 8 段 `cameraRaw.hsl*`（`yellow`/`green`/`aqua`/`blue`）或 `hueSaturation` 分区近似调控，过渡边界受 RGB 色相分段限制，若画面含黄色泥土或人物肤色须配合蒙版隔离。

### 观察证据
- 通过 `inspect_document` 判断植被是否出现“黄压倒绿”的枯燥酸黄，或受光嫩叶与暗部树冠混成一片死绿；观察蓝天是否因提色或纠偏而滑向偏品红的紫蓝。
- 用 `inspect_region` 1:1 观察树冠暗部与天空交界，核查是否存在色相断层或边缘漏色。

### 推荐工具
- Smart Object 上 `filter.cameraRaw` 的 8 段混色器（`cameraRaw.hslHue`、`hslSat`、`hslLum`），或独立 `layer.newAdjustmentLayer.hueSaturation`（针对 `yellows`/`greens`/`cyans`/`blues`）；必要时用 `select.sky` + `layer.layerMask.revealSelection` 隔离天空，并通过 `layer.setProps` 控制不透明度。

### 操作顺序
1. **遵循自然生态色相常识**：自然绿植本质偏暖黄绿（绝非纯青蓝），但黄味不可盖过绿意；晴朗蓝天应落在干净青蓝区间而非紫红偏蓝。
2. **绿植非对称“保绿控黄”**：在 `filter.cameraRaw` 中温和提升 `green` 饱和度或将 `yellow` 色相微向绿色侧靠拢、克制 `yellow` 饱和度（避免枯黄发焦）；同时适度错开 `yellow`（多对应受光嫩叶）与 `green`（多对应中暗树冠）的 `hslLum`，制造自然立体的林冠明暗层次。
3. **天空“保青蓝抑紫”**：控制 `blue` 色相微向干净青蓝归位、避免偏紫（`purple` 饱和度保持克制），必要时微调 `blue` 明度增强空间深邃感；若水面倒影或前景蓝色元素被误伤，改用 `select.sky` 挂载独立蒙版限定天空。
4. **回调验收**：通过 `layer.smartFilter.setParams` 或 `layer.setProps` 回调幅度，确保树叶仍保自然阳光暖意，未变成僵硬塑料翠绿。

### 风险与典型失败
- **大幅挪移 `green`/`yellow` 色相**：把森林草地扭成缺乏生机的“荧光绿”或诡异青蓝色，或把画面里的暖黄土路/金光石块误染成绿。
- **过度压暗或拉艳 `blue`**：天空渐变出现 RGB 8-bit 断层条纹与山脊白边。

### 验证与停止条件
- `inspect_region` 1:1 检查草地受光面、暗部树冠与晴空交界：植被深浅绿层次分明、蓝天纯净无紫闷、无 8-bit 色带且未污染土路或金光，即停止调整。

### 来源定位（书名 / 版本 / 章节）
- *Photoshop LAB Color: The Canyon Conundrum*（Dan Margulis，第 1 版，©2006）：Chapter 2（L449–L452）、Chapter 3 *LAB and the Greens of Nature*（L866–L915）、Chapter 4（L1414–L1420）。

---

## 卡片 4：低饱和相近地貌色群的层次分离（峡谷 / 岩层 / 阴天）

---
id: subject.landscape.low-chroma-terrain-separation.004
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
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
  - layer.newAdjustmentLayer.vibrance
  - layer.newAdjustmentLayer.hueSaturation
---

### 适用条件
- 峡谷岩壁、戈壁荒漠、雪地碎石滩或阴天远山等色彩普遍偏淡且聚拢在相近色系（如灰褐、土黄、暗赭、灰绿）的风光照片，现场肉眼能辨识丰富冷暖层次而直出画面显得单调发灰时。

### 禁用与豁免
- 画面已存在高饱和色块（艳红晚霞、高纯度花海、鲜艳冲锋衣）时，严禁全图强提色分离，否则鲜艳区立刻单通道溢出糊成色块。
- 用户明确要求“极简低饱和冷灰氛围”或“柔和灰调晨雾”时豁免。
- **近似偏差声明**：PhotoCraft 在 RGB 8-bit 下无 LAB 空间，无法通过旋转 A/B 曲线把同一片灰褐岩土内的微妙偏绿与偏品红直接“劈开”；本卡以 `cameraRaw.vibrance`（优先抬升弱饱和区）配合相邻色相带（`red`/`orange`/`yellow`/`green`）在 `hslHue`/`hslSat`/`hslLum` 中的温和错位近似拉大色彩距离，分离上限低于 LAB，务必控制色相偏移幅度以防 8-bit 断层。

### 观察证据
- 通过 `inspect_document` 确认全图缺乏高饱和锚点、主色相集中在窄区间（岩石、泥土与灌木糊成灰黄一片）；
- 通过 `analyze_image` 确认三通道直方图未触顶且无未解决的明显全局偏色。

### 推荐工具
- `create_checkpoint` 留底；Smart Object 上 `filter.cameraRaw`（`cameraRaw.vibrance`、`hslHue`、`hslSat`、`hslLum`、`pointCurve`），或独立 `layer.newAdjustmentLayer.vibrance` 与 `hueSaturation`。

### 操作顺序
1. **先纠全局偏色、再做色彩分离**：先锚定 `create_checkpoint` 并消除系统性偏色（切忌带着青偏或黄偏强拉色差，否则偏色会成倍放大）。
2. **用低幅 `vibrance` 唤醒弱饱和色差**：轻推 `cameraRaw.vibrance`（如 +8 至 +20，而非粗暴拉 `saturation`），优先激活低饱和岩土中的隐藏色相信息。
3. **相邻色相带温和错位**：在 `cameraRaw.hslHue` / `hslSat` / `hslLum` 中，将相邻易混主色群做小幅反向拉开（例如红褐岩与土黄岩的 `red`/`orange`/`yellow` 轻度错开色相 ±5 至 ±15 与明度，灰绿灌木独立微提纯），避免所有色相同步变艳。
4. **配合局部微反差并守住中性灰**：以温和 `cameraRaw.pointCurve` 强化岩层纹理立体感，并检查云雾、雪块、灰石等中性区域是否被染脏。

### 风险与典型失败
- **未纠偏就强分色**：轻微环境偏色被同步放大，全图染上浑浊偏色。
- **`hslHue` 扭动过大或误用全局 `saturation`**：在 RGB 8-bit 岩石过渡带撕裂出块状色相断层与块状彩噪，画面呈假渲染感。

### 验证与停止条件
- `inspect_document` 下相近地貌显现自然可辨的冷暖与明暗节奏，仍具真实岩石/土壤材质；
- `inspect_region` 1:1 检查岩壁纹理与中性云雾无彩噪炸裂、无色相断层与白雾偏色即停止。

### 来源定位（书名 / 版本 / 章节）
- *Photoshop LAB Color: The Canyon Conundrum*（Dan Margulis，第 1 版，©2006）：Chapter 1 *The Canyon Conundrum*（L9–L206、L225–L260）、Chapter 2（L506）、Chapter 16（L6870–L6875）。
