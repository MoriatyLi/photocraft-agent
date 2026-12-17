# 影调与色彩调整层全量选型与美学决策参考（8 类调整层）

> 适用版本：PhotoCraft CLI `0.10.0`（RGB 8-bit 管线；支持 9 种已实测混合模式：`Normal`/`Multiply`/`Screen`/`Overlay`/`Soft Light`/`Darken`/`Lighten`/`Color`/`Luminosity`，**无** `Linear Light`、`Selective Color`、Lab/CMYK 模式）  
> 融合来源：Dan Margulis（《Photoshop 修色圣典》第5版 & *Photoshop LAB Color*）、李涛（《数码摄影后期高手之路》）、Bruce Fraser 等（*Real World Color Management* 第2版）、Lee Varis（*Skin* 第2版）、Jeff Schewe（《RAW格式数码照片处理专业技法》第2版）、Bruce Barnbaum（《摄影的艺术》）

---

## 一、8 类调整层 + `layer.setAdjustment` 选型矩阵（代码真值对齐 `tonal.py`）

| 命令 ID | 精确参数规格（`tonal.py` 真值） | 何时用 | 何时不用 | 参数与操作风险 |
|---|---|---|---|---|
| `layer.newAdjustmentLayer.curves` | `points` / `red` / `green` / `blue`：各自独立 `2..19` 对整数 `[x,y]`（`0..255`，`x` 严格递增；**左黑 0 → 右白 255 亮光坐标**） | 首选精密影调与校色工具：定锚点锁定局部阶调、按白猫/灰猫/黑猫分配斜率、分通道去交叉色偏，可配合 `Luminosity` 混合模式防色偏或 `Soft Light` 柔光增反差 | 仅需极简单全局暖/冷氛围覆盖时 | `Normal` 模式下 RGB 陡曲线联动推高饱和度；不设锁定锚点会因样条插值拱起邻段；8-bit 折返或过陡立即拉出色带与反相 |
| `layer.newAdjustmentLayer.levels` | `inBlack` `0..253`、`inWhite` `2..255`（`inWhite-inBlack>=2`）、`gamma` `0.01..9.99`、`outBlack`/`outWhite` `0..255`（同用于 `red`/`green`/`blue`）；**或** `eyedropper: {point:"gray", at:[x,y], size?:奇数 1..101}` | 快速收紧端点、温和调中间调非线性重心（`gamma`）、或对确信均匀真中性灰面用平均窗（`size: 5` 或 `11`）做灰点初校 | 复杂 S 曲线保护两端、或画面无可靠中性灰面时（注意：`eyedropper` 是像素采样纠偏，非 Kelvin 色温） | 仅黑/灰/白 3 点无法保护高光肩部；`size: 1` 易采到彩噪；对晨昏光全强度点灰会洗死氛围 |
| `layer.newAdjustmentLayer.exposure` | `exposure` `-20..20` EV、`offset` `-0.5..+0.5`、`gamma` `0.01..9.99` | 极小幅全图亮度微移或配合精细 `gamma` 控中灰 | 8-bit 暗部暴力提亮多档 EV 或大拉正 `offset` | 8-bit 下大 EV 迅速硬裁通道；正 `offset` 直接垫灰黑场，丧失画面骨感与纵深 |
| `layer.newAdjustmentLayer.brightnessContrast` | `brightness` `-150..150`、`contrast` `-50..100`、`legacy: bool` | 仅限非常轻微的非传统（`legacy: false`）中调明暗微润 | 精细端点控制、保护高饱和主体纹理；**严格避开 `legacy: true`** | `legacy: true` 线性硬推如压路机般截断两端细节，易使高饱和红花/黄花糊成平块 |
| `layer.newAdjustmentLayer.vibrance` | `vibrance` `-100..100`、`saturation` `-100..100` | 默认全局增彩/克制降彩入口：`vibrance` 非线性提振低饱和区、保护肤色与已高饱和色；负 `vibrance` 营造“高级灰/德系低饱”而不死灰 | 需彻底去色转黑白（负 `vibrance` 无法归零去色） | 线性 `saturation` 大幅正推极易令单一 RGB 通道触顶 255 糊块，大幅负推则使画面灰脏发死 |
| `layer.newAdjustmentLayer.hueSaturation` | 全局 `hue` `-180..180`、`saturation`/`lightness` `-100..100`；分六色段 `reds`/`yellows`/`greens`/`cyans`/`blues`/`magentas` 同范围；`colorize: true` 时全局 `hue` `0..360`、`saturation` `0..100` | 定向修正单一失真色相（如偏青绿叶、偏紫红肤）、配合蒙版分区净化色域、或 `colorize: true` 做单色调色 | 需精确 8 色区分橙/浅绿时（优先用 `cameraRaw.hsl*`）；大幅改动全局 `lightness`（会直接垫灰黑位或压暗白场） | 8-bit 下大幅拉偏单色相 `hue` 会在色彩过渡带撕裂出色带与杂点；全局 `lightness` 破坏纯黑纯白 |
| `layer.newAdjustmentLayer.colorBalance` | `shadows`/`midtones`/`highlights`：`[青-红, 洋红-绿, 黄-蓝]` 各 `-100..100`；可选 `preserveLuminosity: bool` | 沿视觉对立色轴按暗/中/亮三段分治偏色（解决半端偏色与混合光源）或做柔和三段氛围着色；**默认开启 `preserveLuminosity: true`** | 需精确到窄阶调坐标（如仅修 200–240）时（改用 `curves` 分通道加锚点） | 未开 `preserveLuminosity` 时会连带拉偏明度；三段反向推力过大易在明暗交界产生彩色浑浊过渡 |
| `layer.newAdjustmentLayer.photoFilter` | `filter`: `warming85`\|`warmingLBA`\|`warming81`\|`cooling80`\|`coolingLBB`\|`cooling82` **或** `color: "#rrggbb"`（二选一）；`density` `0..100`、`preserveLuminosity: bool` | 温和模拟光学色温滤镜：用 `warming81`/`85` 轻缓阴天/雪地蓝阴影，用 `cooling80`/`82` 轻收钨丝灯橙黄，或配合局部蒙版统一混合光源 | 严重交叉色偏或单色相精修 | `density` 过高会像蒙一层有色玻璃降低反差与通透感；建议开启 `preserveLuminosity: true` 并配合图层 `opacity` 收束 |
| `layer.setAdjustment` | 仅修改**当前选中调整层**（严禁传 `layer` 参数）；支持以上全部 8 类调整层 | 在已有调整层上无损迭代微调、回调过修幅度 | 未单选目标调整层时 | 叠建多个互相抵消的同类调整层会放大 8-bit 舍入误差；同类修调必须回改原层 |

---

## 二、中文美学指令语义映射表（主观词汇 → 可观测像素/直方图结构）

| 中文美学词 | 核心视觉拆解与像素/直方图特征 | 推荐工具路径与能力等级 | 典型误区与现代克制红线 |
|---|---|---|---|
| **通透 / 清澈 / 去灰闷** | 分两类诊断：① **平而不透**（直方图有效区未展开、黑白场空隙大、中段斜率偏平）；② **脏而不透**（主色通道混入对立互补色，如蓝天混黄/紫、绿树混红/品、晚霞混青） | ① `Native`：黑白场紧扣有效像素边缘 + 中间调微增斜率 + RGB 分通道“加不如减”补色提纯；② `Approximate`：无 `Selective Color`，以 `cameraRaw.hsl*` 去紫外紫边 + `select.sky`/`select.colorRange` 羽化蒙版配 `colorBalance`/`hueSaturation` | 切忌对着发灰画面狂拉 `saturation` 或对清晨薄雾强推 `dehaze` 杀掉空气感 |
| **影调十类**（高/中/低调 × 短/中/长/全长调；软/硬调） | **先影后调**：高调（重心偏右 + 少量暗锚点）、中调（居中平实）、低调（重心偏左 + 小面积主体亮斑）；跨度分短/中/长及 U 型全长调；软调留丰富中间灰，硬调压缩中间灰加大斜率 | `Native`：`analyze_image` 定重心 → `filter.cameraRaw` / `layer.newAdjustmentLayer.curves` 定骨架 → `create_branch` / `switch_branch` 做 A/B 调性竞争 | 严禁把“标准中长调拉满 0–255”当唯一标准强加给雾景、雪景或低调肖像 |
| **高级灰 / 德系低饱 / 干净耐看** | 色彩攻击性低、画面只保留 1–2 个主导色相克制纯度、消除刺眼高纯补色撞击，同时保持暗部洁净与柔和明度起伏（绝非肮脏死灰） | `Native`：适度负向 `vibrance`（保留淡彩感）+ `cameraRaw.hslSat` 压退次要杂色 + 温和中亮调明度与克制反差 | 禁止直接大拉负 `saturation` 变死灰，也不可在未清理暗部彩噪前降饱致“灰而不净” |
| **日系清新 / 空气感** | 轻度偏高调留白、消除硬黑压迫感（暗部端点 `[0, 0]` 轻微上移至 `[0, y]` 压缩黑场）、低饱和淡雅色彩 + 暗部极微弱冷青倾向 | `Native`：`layer.newAdjustmentLayer.curves`（轻抬亮弧 + 左下端点微上移 + 红通道暗部极微降加青）+ 温和低饱和 | 暗部抬过头且失中间调微反差会发白发粉、毫无骨骼立体感 |
| **电影感 / 胶片氛围** | 四大可观测结构：① 柔和动态缓冲（收刺眼高光、微抬黑位防死黑）；② 克制三区冷暖分离（常为阴影微冷青蓝 + 高光微暖琥珀，护肤中调不染绿）；③ 略收敛的饱和度；④ 细腻微颗粒与柔羽化暗角 | `Approximate`（无 16-bit LOG / `.dcp` / 3D LUT）：`cameraRaw.pointCurve` + 四轮 `grade*`（低 `sat` 配 `gradeBalance`/`gradeBlending`）+ 低 `vibrance` + 轻 `grain*`（`grainSize <= 25`）+ 柔暗角 | 严禁宣称加载 LOG/LUT；无视现场光源硬套重手青橙毁肤色；8-bit 暗部高饱和着色秒出彩色色带 |

---

## 三、标准化决策卡（12 张）

## 卡片 1：先影后调——影调十类骨架确立与中间调“中性银”质感分离

---
id: tonal.tone-matrix-and-midtone-luminosity.001
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.setAdjustment
  - filter.cameraRaw
  - cameraRaw.exposure
  - cameraRaw.contrast
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.whites
  - cameraRaw.blacks
  - cameraRaw.clarity
  - cameraRaw.pointCurve
  - cameraRaw.curveLights
  - cameraRaw.curveDarks
  - create_branch
  - switch_branch
---
### 适用条件
- 画面不缺黑与白却显得“发闷”“平板”“缺乏空间纵深”，或暗部岩石/织物/林木与肤质缺乏立体微反差时。
- 用户提出“高调/低调”“软调/硬调”“画意/油画感”或需先确立黑白明暗骨架再定色彩基调时。

### 禁用与豁免
- 严格纪实、证件照或产品标准色还原任务，禁止主观改造成强风格化短调或极端全长调。
- 刻意追求纯粹图形剪影时，禁止强行提亮暗部找质感；若 RGB 8-bit 暗部已严重欠曝充斥噪点，应稳住暗部保洁净而非硬提。

### 观察证据
- `analyze_image` 判定直方图明暗重心（偏左低调 / 居中中调 / 偏右高调）、跨度（短/中/长/U 型全长调）及中间调（约 64–192）与暗部质感区（约 30–90）是否拥挤窄堆。
- `inspect_region` 1:1 审视面部、岩石、织物等中暗调微起伏（相邻微影调差即质感，质感被压扁则空间同步压扁）。

### 推荐工具
- `layer.newAdjustmentLayer.curves`（配 `layer.setAdjustment`）与 `filter.cameraRaw`（基础影调、`curveLights`/`curveDarks`、`pointCurve`、`clarity`）；多调性试探用 `create_branch` / `switch_branch`。

### 操作顺序
1. **先影后调（明度先行）**：动色彩前先定明暗骨架，依主体情绪与客观光线定位影调矩阵（高调必留小暗点作视觉锚、低调必保主体受光亮面；软调留丰富中间灰、硬调压缩中间灰加大斜率）。
2. **展开暗部质感分离再钉稳黑位**：在 `layer.newAdjustmentLayer.curves` 中，若暗部平板，先轻抬暗部质感段（约输入 45–85）建立微反差，再拉稳极暗锚点（约输入 15–25），实现“暗部有立体分离、黑位不发灰”。
3. **塑造中间调“中性银”发光感**：在主承载中灰段（约输入 85–175）温和加大斜率，拉开亮中灰与暗中灰的距离，赋予皮肤曲线、石面与云层温润通透立体感。
4. **分支竞争**：若高调轻盈与低调沉稳两种方向皆成立，用 `create_branch` 分别实现后在缩略图下竞争择优。

### 风险与典型失败
- **只盯黑白两头忽略中间调**：端点拉满但中间调平庸，人像无生气、岩石发灰闷。
- **8-bit 短调过挤或暗部暴提**：过度压缩灰阶引发色阶断层，或暴力拉高阴影爆出粗糙噪点块。

### 验证与停止条件
- `inspect_document` 缩略图下第一情绪与明暗重心贴合意图卡，`inspect_region` 1:1 确认中暗调微质感顺滑立体、无噪点恶化与色带即停。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，人民邮电出版社 2012 第 1 版），Ch 3（L756–L761, L902–L916）、Ch 8（L1866–L1964）、Ch 9（L2186–L2213）、Ch 13（L4004–L4048）；
- 《数码摄影后期高手之路》（李涛），Ch 4.2.1（L1736–L1767）、Ch 10.1–10.8 & 10.10（L4910–L5273, L5393–L5428）。

---

## 卡片 2：曲线斜率对比度预算（白猫/灰猫/黑猫）与 PhotoCraft 左黑右白坐标纪律

---
id: tonal.curve-slope-budget-and-coords.002
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.setAdjustment
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.pointCurve
  - cameraRaw.curveHighlights
  - cameraRaw.curveLights
  - cameraRaw.curveDarks
  - cameraRaw.curveShadows
  - cameraRaw.curveSplits
---
### 适用条件
- 画面端点已大致合理，需要把有限的 8-bit 256 级反差预算精准分配给位于亮调、中间调或暗调的核心主体，或在缺少 `Soft Light` 模式时柔和增强中灰反差时。

### 禁用与豁免
- 亮、中、暗三段同时承载同等重要细节（“三只猫同框”）时，禁止极端陡曲线牺牲任一端，应保持温和调整或拆用局部蒙版。
- 意图卡要求低反差雾景/柔调时，禁用陡 S 曲线；严禁在 8-bit 图像上构造负斜率折返曲线（非特效场景必致反相金属化）。

### 观察证据
- `inspect_document` 与 `inspect_region` 锁定核心主体归属区间：**亮调（白猫：雪峰/白纱/瀑布，约 180–245）**、**中调（灰猫：常规人像/风景，约 70–185）**、或**暗调（黑猫：深林/暗礁/黑皮毛，约 15–80）**，并确定可承受轻度压缩的“支付区”。
- `analyze_image` 核查目标区间像素堆积宽度与两端空隙。

### 推荐工具
- `layer.newAdjustmentLayer.curves`（`points`，配 `layer.setAdjustment` 与 `layer.setProps` 调 `opacity`）；Smart Object 上对应 `cameraRaw.pointCurve` 与参数四段曲线。

### 操作顺序
1. **牢记 PhotoCraft 坐标方向与零和博弈**：PhotoCraft 曲线严格采用 **左黑 `0` → 右白 `255` 亮光坐标**（点向上拉 `y > x` 为变亮，向下拉 `y < x` 为变暗；**切勿与旧式印刷油墨百分比坐标混淆**）。8-bit 共 256 级，某段斜率变陡（买入反差），其余段必然变平（支付反差）。
2. **按主体匹配曲线形态**：
   - **中调主体（灰猫）**：温和 S 曲线（压暗 3/4 调、提亮 1/4 调，中段斜率 > 45°）；
   - **亮调主体（白猫）**：稳住右上白点，轻压亮段左端锚点使右上段变陡（适度让渡暗部）；
   - **暗调主体（黑猫）**：稳住左下黑点，轻抬暗段右端锚点使左下段变陡（适度让渡亮部）；
   - **锁定非目标区**：在无需变动的阶调放 `y=x` 锚点，垂直微调目标点 `y` 值（少横拖 `x`），全曲线精简在 3–5 点。
3. **柔和增反差双路径（`Soft Light` 或 S 曲线 + `Luminosity`）**：需要柔和增反差时，可直接对曲线层使用 `layer.setProps(blend: "Soft Light", opacity: ...)`，或锚定中灰 `[128, 128]` 微拉 S 形并切 `blend: "Luminosity"` 保护肤色与原色纯度。

### 风险与典型失败
- **迷信“万能 S 曲线”**：在高调雪景或低调黑猫上套 S 曲线，反而把主体放进曲线最平缓区段，越修越糊。
- **RGB 陡曲线连带推爆饱和度**：主曲线斜率过陡导致彩色主体过艳，须按卡片 8 同步监控并回调饱和度。

### 验证与停止条件
- `analyze_image` 确认主体未硬截断且无大面积梳齿断层，`inspect_region` 1:1 确认主体立体清晰、被让渡的次要背景仍自然连贯即停。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第5版）》（Dan Margulis），Ch 2 §2.3–2.6 & §2.10（L1485–L1608, L1759–L1789, L1850–L1864）；
- *Photoshop LAB Color*（Dan Margulis，2006），Ch 1（L137–L140）、Ch 14《Detail, Range, and a Letterform》（L5861–L5886）；
- 《数码摄影后期高手之路》（李涛），Ch 5.1.2–5.3.2（L2596–L2842, L3039–L3255）。

---

## 卡片 3：主体端点优先、极高光剥离与非中性高光保色扩展

---
id: tonal.subject-endpoints-and-non-neutral-highlight.003
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.levels
  - filter.cameraRaw
  - cameraRaw.whites
  - cameraRaw.blacks
  - cameraRaw.pointCurveRed
  - cameraRaw.pointCurveGreen
  - cameraRaw.pointCurveBlue
---
### 适用条件
- 画面发灰缺张力，直方图两端看似触边实则被无关镜面反光点/灯芯/死黑边角占位时。
- 画面偏暗需向上扩展高光动态范围，但最亮重要区域并非纯白中性物（如淡蓝晴空、夕阳暖云、清晨受光暖雪峰、暖色织物）时。

### 禁用与豁免
- **现代校准豁免**：夜景允许大片深黑、雾景/高调灰调允许无纯黑、逆光允许局部镜面溢出，严禁机械拉满 0–255。
- 携带重要纹理的漫反射白区（婚纱蕾丝、雪面纹理、白瓷）禁止直接切平至 255。

### 观察证据
- `analyze_image` 读取三通道两端分布与 0/255 裁切率；`inspect_document` + `inspect_region` 判别最亮端属于“有效漫反射主体高光”还是“无纹理镜面极高光”，以及亮区天然主导色通道（如蓝天 `B > G > R`，暖织物 `R > G > B`）。

### 推荐工具
- `layer.newAdjustmentLayer.curves`（`points` 与分通道 `red`/`green`/`blue`）、`layer.newAdjustmentLayer.levels`（简单两端收紧）、`filter.cameraRaw`（`whites`/`blacks`/`pointCurveRed/Green/Blue`）。

### 操作顺序
1. **剥离无意义极高光**：若金属眩光、水面反光或灯芯拖闷全图，允许故意忽略这些极高光，将白场锚定到**有效主体高光**（常规约 242–250 留细节余量）；若硬切次要亮区太生硬，改用亮端缓坡曲线（保留微斜率而非水平截断）。
2. **区分“移动端点”与“移动内部点”**：端点内移会切掉外侧亮部；若只想提中间调并保留高光微层次，锁定 `[255, 255]` 而改调内部锚点。
3. **非中性高光保色扩展**：扩展淡蓝晴空、暖云或暖织物亮度时，以主导亮通道（蓝天看 B，暖光看 R）接近但不顶死 255（约 245–250）为上限，同步按比例提亮另两通道、**刻意保持原有通道差值**，绝不把三通道拉平变成惨白中性。
4. **阴影锚定**：常规写实场景将需辨结构的暗部留在约 10–18 避免 8-bit 糊死；夜景/深影按意图保留沉黑。

### 风险与典型失败
- **直方图洁癖症**：为保几颗镜面反光压暗全图，照片失去通透与精气神。
- **非中性高光强行拉平**：暖床单、金光雪峰或浅蓝天被漂白失温，单通道提前顶死 255 还会导致色相偏青发脏。

### 验证与停止条件
- `analyze_image` 确认剪切仅来自已确认可放弃的极高光/无关死黑，主体主导亮通道未大面积平顶 255；`inspect_region` 1:1 确认主体高光纹理清晰、冷暖色温完整即停。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第5版）》（Dan Margulis），Ch 2 §2.9（L1697–L1758, L1860）、Ch 3 §3.3, §3.6–3.7, §3.11（L2170–L2187, L2328–L2370, L2506–L2530）、Ch 19（L10650–L10660, L10835–L10850）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，2016 第 2 版），Ch 3《The Histogram》（L1301–L1325）。

---

## 卡片 4：8 类调整层影调分工——分通道曲线优先与暗部非线性伽马/8-bit 防色带护栏

---
id: tonal.per-channel-vs-master-and-gamma-guard.004
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.levels
  - layer.newAdjustmentLayer.exposure
  - layer.newAdjustmentLayer.brightnessContrast
  - layer.setAdjustment
  - filter.cameraRaw
  - cameraRaw.pointCurveRed
  - cameraRaw.pointCurveGreen
  - cameraRaw.pointCurveBlue
---
### 适用条件
- 彩色主体（稻田、绿植、暖建筑、肤色与彩衣）需同步提层次并保色准，或在 `curves`、`levels`、`exposure`、`brightnessContrast` 四类影调调整层间选型时。
- 画面含大面积暗部阴影或低照度柔和灰阶渐变，存在 8-bit 暗部撕裂与色带风险时。

### 禁用与豁免
- 主体几乎全为黑白灰中性物时，三通道分布一致，可安全使用 RGB 主曲线。
- **严禁**把线性物理曝光思维套进非线性 8-bit 编码（对已压缩暗部狂拉多档 `exposure` 或正 `offset`），也**严禁**滥用 `brightnessContrast(legacy: true)` 硬裁高饱和主体两端。

### 观察证据
- `analyze_image` 对比 R/G/B 三通道直方图错位程度（如黄花/暖肤在 R/G 亮而在 B 暗），以及暗端 0–50 区间是否像素密集狭窄。
- `inspect_region` 1:1 观察暗部四分之三调与高饱和主体，捕捉灰阶跳跃台阶、色块糊平或彩色杂讯激增。

### 推荐工具
- 首选：`layer.newAdjustmentLayer.curves`（独立 `red`/`green`/`blue` 列表）与 `layer.setAdjustment`（原层迭代微调防多层叠加撕裂）。
- 轻量中灰/端点替代：`layer.newAdjustmentLayer.levels`（借 `gamma` 控非线性中灰重心）与极克制的 `layer.newAdjustmentLayer.exposure`（慎用正 `offset`）或非传统 `layer.newAdjustmentLayer.brightnessContrast(legacy: false)`。

### 操作顺序
1. **先判色道分布定工具**：三通道峰谷明显错位时，优先使用 `curves` 分通道而非仅拉单一主曲线、3 点 `levels` 或粗暴 `brightnessContrast`。
2. **因通道制宜塑形**：针对主体在各通道中的位置分别调优（如绿叶在 G 亮而在 R/B 暗、暖肤在 R 亮而在 G/B 居中），同时盯紧共同中性灰点防斜率失衡引入新偏色。
3. **敬畏人眼对暗部的非线性敏感度**：人眼感知呈对数/幂函数特征，对暗部极细跳阶高度敏感而 8-bit 暗部编码又最稀缺；提亮暗部采用单个 `curves` 或 `levels(gamma)` 小步渐进，需要回调时一律用 `layer.setAdjustment` 修改原层，绝不叠建多层曲线反复拉扯。
4. **避免垫灰黑位**：仅在明确追求胶片褪黑时动黑场输出，日常切忌误加正 `exposure.offset` 抹平立体纵深。

### 风险与典型失败
- **只拉主曲线或用 `legacy: true` 亮度对比度**：饱和红花/黄花主通道瞬间切平变糊，或为了不剪爆某通道被迫放弃主体反差。
- **多层非线性调整叠加撕裂 8-bit 暗部**：阴影与平滑墙面浮现清晰条带台阶与脏噪。

### 验证与停止条件
- `inspect_region` 1:1 核验饱和主体层次更锐利自然、中性灰无新偏色、暗部与四分之三调过渡平滑无色阶跳跃与噪点失控即停。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第5版）》（Dan Margulis），Ch 2 §2.7, §2.11（L1623–L1650, L1715–L1728, L1790–L1844）；
- *Real World Color Management*, 2nd Ed.（Bruce Fraser 等），Ch 1《Non-Linearity》（L1090–L1136）、Ch 2（L1542–L1562）、Ch 6 & Ch 9（L2491–L2500, L3698–L3755）。

---

## 卡片 5：肯定/否定推论多锚点诊偏与人眼色适应氛围保留

---
id: tonal.neutral-inference-and-chromatic-adaptation.005
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.levels
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.photoFilter
  - layer.setAdjustment
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.temperature
  - cameraRaw.tint
---
### 适用条件
- 画面因相机缺乏人眼颜色恒常性而录入令人不适的环境偏色，需客观判别究竟是“需纠正的脏色偏”还是“应保留的物体固有色/现场光氛”，并决定纠偏尺度时。

### 禁用与豁免
- **禁止机械归零抹杀氛围**：日出日落黄金时刻、清晨冷蓝雪山、烛光/霓虹氛围片严禁套用全强度中性归零把画面洗成冰冷实验室白光（仅在商业产品/画作翻拍等明确要求绝对色准时以中性校平为准）。
- 缺乏可靠中性参照物时禁止猜盲中和；局部晒褪色旧照/污渍与已漂白近 `255` 的机内高光严禁当作全局白平衡锚点。

### 观察证据
- `inspect_document` + 多处 `inspect_region` 跨亮/中/暗挑出 **2–4 个相互独立的参照物**（白雪、白衣、灰路面、云层亮部、黑轮胎，剔除污渍与镜面反光）交叉比对。
- `analyze_image` 辅助核查 R/G/B 通道整体错位方向，沿视觉对立色轴定性（红↔青、绿↔品红、蓝↔黄）。

### 推荐工具
- 全局基调：`filter.cameraRaw`（`temperature`/`tint`，RGB 8-bit 相对偏移宜克制）、`layer.newAdjustmentLayer.photoFilter`（`warming81`/`85` 或 `cooling80`/`82` 配 `preserveLuminosity: true`）。
- 精细与快速初校：`layer.newAdjustmentLayer.curves`（分通道）、`layer.newAdjustmentLayer.colorBalance`（`preserveLuminosity: true`）、`layer.newAdjustmentLayer.levels`（确信大片均匀真中性灰时可用 `eyedropper: {point:"gray", at:[x,y], size:5}` 平均窗防单像素噪点误差，事后常需降 `opacity`）。

### 操作顺序
1. **肯定推论**：先锁常识必中性物（积雪、白纱、黑轮胎、纯白文字），排除高光死白与污渍。
2. **否定推论与交叉反证**：若单个物体颜色存疑，核对画面中 2–3 个无关浅灰物；同步同向偏移则确诊系统色偏；若已有确定中性白呈纯白而某窗框微紫，则窗框固有色即淡紫，绝不可中和。
3. **优先消脏偏（绿/品红轴），审美留温（黄/蓝轴）**：坚持“审美正确优先于技术中性”，优先消除令人反感的绿/品红脏偏，黄/蓝冷暖按意图卡保留现场时间与温度感。
4. **开关图层对抗视觉适应**：盯图过久人眼会自动适应偏色，务必通过 `layer.setProps(visible)` 瞬时开关前后比对，并用 `layer.setProps(opacity)` 回拉至既干净又保留氛围的甜点。

### 风险与典型失败
- **误把固有暖墙/褪色污点中性化**：整图被拉向反向冰冷或紫偏。
- **单点 `size: 1` 吸管踩中彩噪**，或全强度吸管把晨光/雪影洗成死灰。

### 验证与停止条件
- `inspect_region` 复检 2–3 处独立参照物与肤色/植被均自洽、无反向偏色，切换显隐对比改善明确且保留现场光氛即停；若多参照物矛盾（提示混合光源），立即停止全局校色转卡片 7。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第5版）》（Dan Margulis），Ch 3 §3.2–3.4, §3.9（L2095–L2229, L2410–L2459）、Ch 9（L5051–L5222, L5470–L5475）；
- *Photoshop LAB Color*（Dan Margulis，2006），Ch 4《It's All About The Center Point》（L1155–L1539）；
- *Real World Color Management*, 2nd Ed.（Bruce Fraser 等），Ch 1（L984–L1029, L1273–L1323）、Ch 2（L1526–L1531）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，2016 第 2 版），Ch 3 & Ch 4《White Balance》（L1369–L1430, L3147–L3192）。

---

## 卡片 6：排除“不可能颜色”与语境化肤色/记忆色诊断护栏

---
id: tonal.impossible-colors-and-contextual-skin.006
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.hueSaturation
  - layer.newAdjustmentLayer.levels
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.temperature
  - cameraRaw.tint
---
### 适用条件
- 画面缺乏可靠纯白/中性灰参照物，必须依靠人像肤色、毛发、草木植被、木质、天空等自然记忆色诊断不可信色偏时。
- 人像出现草地反光黄绿发蜡、红通道过冲晒伤红、深肤色暗青发灰或混合光肤色脏暗需自然校准时。

### 禁用与豁免
- **严格执行现代校准第 5 条**：严禁无视人种、日晒、年龄、妆容、文化审美偏好（如清透象牙 vs 自然暖润）与现场光源（夕阳、霓虹、冷冬红颊），对肤色、植被或天空套用任何固定死板的 RGB/CMYK 绝对数值公式。
- 风格化创作明确要求冷调青绿或暖调落日氛围时，仅消除病态偏色（绿肤、紫皮、青绿草），保留氛围倾向。

### 观察证据
- `inspect_region` 1:1 避开腮红口红、镜面油光与深影，重点取样正常受光面部（额头、下巴、颈部、手臂）与主体植被/毛发，同步对照眼白、牙齿与中性衣物防连带跑偏。
- 识别自然界 **RGB 通道红线与冷暖容忍不对称性**（人眼对轻微暖偏容忍度远高于绿/青冷偏）：
  - **正常受光肤色**：通常 `R > G > B`；`G` 过高发绿病态，`B` 逼近或高于 `G` 发紫发青，红通道压倒黄暖呈晒伤红；
  - **自然绿植**：绝大多数天然绿偏黄不偏青，通常 `G` 最高、`R` 次之、`B` 最低；`R <= B` 现假青蓝，`R` 逼近 `G` 现病态黄绿；
  - **棕发与木质**：`R` 明显高于 `G/B` 且 `G >= B`；发绿发紫即不可信偏色。

### 推荐工具
- 环境光全局校正：`filter.cameraRaw`（`temperature`/`tint`）或 `levels` 中性灰平均窗初校；
- 精细对立色纠偏：`layer.newAdjustmentLayer.colorBalance`（`preserveLuminosity: true`）、`layer.newAdjustmentLayer.curves`（分通道）；单一失真色域收口用低幅 `layer.newAdjustmentLayer.hueSaturation`。

### 操作顺序
1. 先区分“全局环境偏色”与“局部肤色/物体偏色”：若白衣、背景墙与皮肤同向偏移，优先全局纠偏。
2. 先自问“该颜色在当前光源下是否可能真实存在？”，仅针对违背自然规律的“不可能颜色”发力。
3. 沿对立色轴小步校正：黄绿肤 → 微加蓝并微减绿；晒伤过红/紫 → 微加绿或回调色温；深肤色暗青灰 → 温和补暖红去青（避硬提黄变浑浊橄榄绿）；偏青草木 → 辅以微幅 `hueSaturation(greens)` 微调，切忌为修肤色把背景草地拉黄或把白衬衫拉蓝。
4. 用 `layer.setProps(opacity)` 留出自然环境光呼吸感，切回原图重置视觉适应后复核。

### 风险与典型失败
- **套用欧美旧印刷肤色公式**：把亚洲象牙肌修成发红“美黑”，或把健康深肤色强行洗白失血。
- **只盯脸颊不看眼白与环境**：面部顺眼了，眼白发黄、白衣泛青或天空发紫。

### 验证与停止条件
- 重置视觉适应后 1:1 复检：绿肤、紫木、青蓝假草、绿天等不可能颜色完全消除，脸/颈/手衔接自然，眼白、牙齿与环境光关系可信即停止。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第5版）》（Dan Margulis），Ch 1 §1.2（L977–L996）、Ch 3 §3.4–3.5 & §3.10（L2231–L2295, L2466–L2500）、Ch 9 §9.1（L5071–L5094）；
- *Skin*（Lee Varis，2010 第 2 版），Ch 3《The Color of Skin》（L1292–L1325, L1467–L1550）。

---

## 卡片 7：阶调分区非均匀色偏分治与混合光源局部冷暖隔离

---
id: tonal.split-tonal-cast-and-mixed-lighting.007
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.photoFilter
  - layer.setAdjustment
  - layer.setProps
  - select.deselect
  - select.colorRange
  - select.modify.feather
  - layer.layerMask.revealSelection
  - layer.layerMask.edit
  - filter.cameraRaw
  - cameraRaw.pointCurveRed
  - cameraRaw.pointCurveGreen
  - cameraRaw.pointCurveBlue
  - cameraRaw.gradeShadows
  - cameraRaw.gradeMidtones
  - cameraRaw.gradeHighlights
---
### 适用条件
- 画面存在随亮度变化的非均匀色偏（如机内白平衡把高光校中性而暗部严重蓝偏/绿偏，或高光发粉而阴影发青）。
- 存在空间混合光源（如室内暖灯光 + 窗外冷天光、阳光暖墙 + 背光冷雪街），单一全局白平衡顾此失彼时。

### 禁用与豁免
- 全图从高光到阴影呈完全均匀单一偏色时，直接全局校正更干净，禁止无端分段引入过渡断层。
- 户外晴天雪地阴影的自然轻微天光蓝若符合氛围，仅轻度缓和，禁止洗成死灰。
- **近似偏差声明（`Approximate`）**：PhotoCraft 无 LAB 通道明度选区、图层 `Blend If` 混合颜色带与 ACR 局部白平衡画笔；本卡以 `colorBalance` 三段、`curves` 阻挡锚点，以及 `select.colorRange` + 大羽化蒙版配 `colorBalance`/`photoFilter` 近似隔离，须格外防范选区过硬造成色带或彩边。

### 观察证据
- `inspect_region` 分别抽检高光（约 200–245）、中调（约 90–165）、阴影（约 15–65）或不同光源区；一旦全局校偏触发“跷跷板效应”（校好一端另一端立刻反向偏色），即确诊需分区治理。
- `analyze_image` 核查 R/G/B 通道在亮暗两端的非对称错位。

### 推荐工具
- **无硬边明度分段首选**：`layer.newAdjustmentLayer.colorBalance`（`preserveLuminosity: true` 分调 `shadows`/`midtones`/`highlights`）、`layer.newAdjustmentLayer.curves`（分通道加锁定锚点）、或 Smart Object 上 `pointCurveRed/Green/Blue` 与 `gradeShadows/Midtones/Highlights`。
- **空间/强明度隔离**：`select.deselect` → `select.colorRange`（`highlights`/`midtones`/`shadows` 或取样）→ `select.modify.feather` → `layer.layerMask.revealSelection` / `layer.layerMask.edit` 配 `colorBalance` 或 `photoFilter`（如 `cooling80`/`82` 或 `warming81`/`85`），并经 `inspect_effective_mask` 核验。

### 操作顺序
1. 先标定“正常需锁定保护区”与“待修偏色区”。
2. **首选平滑无硬边分治**：
   - 用 `colorBalance`（开 `preserveLuminosity`）仅微调目标段（另两段归 `[0,0,0]`）；
   - 或用 `curves` 在偏色通道的正常阶调放 1–2 个阻挡锚点（如 `[128,128]`、`[220,220]`）遏制样条溢出，再对偏色段做 `3–12` 编码单位的温和偏移（暖高光常微抬 R + 微降 B，冷阴影反之）。
3. **混合光源空间隔离**：全局白平衡优先服务核心主体，再针对另一光源区建羽化选区蒙版，挂 `colorBalance` 或 `photoFilter` 单独拉回冷暖，并用 `inspect_effective_mask` 确认蒙版平滑无硬切。
4. 用 `layer.setProps(opacity)` 收束融合度。

### 风险与典型失败
- **曲线缺阻挡点导致样条反拱**：拉暗部却把原本正常的高光拱出反向色偏。
- **`select.colorRange` 羽化不足致彩晕断层**：亮暗交界或冷暖交界浮现生硬灰边/反转边。
- **人像中调大动绿通道**：既易把肤色染绿/品红，又会因绿通道明度权重高而连带改变亮度。

### 验证与停止条件
- `inspect_effective_mask` 确认过渡柔顺；`inspect_region` 1:1 同时抽查正常区、偏色区与交界处，确认目标色偏消除且保护区无串色与色带即停。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第5版）》（Dan Margulis），Ch 3 §3.8（L2393–L2408）、Ch 9 §9.4–9.7（L5223–L5254, L5429–L5452）、Ch 19 §19.6（L10724–L10769）；
- *Photoshop LAB Color*（Dan Margulis，2006），Ch 7《The Partial Cast and Its Cure》（L3105–L3235）、Ch 14（L5975–L5995）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，2016 第 2 版），Ch 4《White Balance (Local) / Color Curves》（L3193–L3263, L3586–L3619）。

---

## 卡片 8：RGB 8-bit 下的明度-色彩解耦（`Luminosity` / `Color` 混合模式与反差-饱和控稳）

---
id: tonal.luma-chroma-decouple-approx.008
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.vibrance
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.photoFilter
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.contrast
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.pointCurve
  - cameraRaw.vibrance
  - cameraRaw.saturation
  - cameraRaw.hslSat
---
### 适用条件
- 画面同时存在影调反差问题与色彩饱和/偏色问题，或在大力拉高/压低 `contrast`、曲线反差后，画面连带出现过饱和发焦（如肤色通红、花瓣糊块）或冲淡发灰时。

### 禁用与豁免
- 纯黑白创作不涉及彩色过饱和联动。
- **能力边界声明（`Approximate`）**：PhotoCraft 无 Lab 色彩空间，但经实测已原生放行 **`Luminosity`** 与 **`Color`** 混合模式（可在调整层上用 `layer.setProps(blend: "Luminosity" | "Color")` 切换）；相比真 LAB 仍受 RGB 8-bit 色域裁剪约束（极高明度提升仍会在 RGB 色域边界裁切饱和度），因此仍建议结合“先影调后色彩 + `preserveLuminosity: true` + 按需微补 `vibrance`”控稳。

### 观察证据
- `analyze_image` 对比加反差前后 R/G/B 单通道剪切率变化，排查是否因反差联动把某单色通道推至 `255` 或 `0`。
- `inspect_region` 1:1 审视肤色、晚霞与高饱和主体，辨别反差提升是否连带诱发不自然过艳或暗淡。

### 推荐工具
- 影调阶段：`filter.cameraRaw`（`contrast`/`highlights`/`shadows`/`pointCurve`）或 `layer.newAdjustmentLayer.curves`。
- 色彩解耦回补：`layer.newAdjustmentLayer.vibrance`（或 `cameraRaw.vibrance`/`saturation`/`hslSat`），以及自带 `preserveLuminosity: true` 的 `layer.newAdjustmentLayer.colorBalance` 与 `layer.newAdjustmentLayer.photoFilter`。

### 操作顺序
1. **诊断先行拆双账**：先在意图卡中写清“哪些是明度反差问题，哪些是色相/饱和问题”，不混在一层曲线里盲扯。
2. **先定影调反差，延后做饱和决策**：在 RGB 管线中，增 `contrast`/陡 S 曲线必然同步拉高饱和度，降 `contrast`/压高光提阴影必然同步冲淡色彩；务必先让整体影调反差稳定，再决定增减色彩，严禁先拉高饱和再猛加反差。
3. **原生 `Luminosity` 曲线 + 轻度饱和回调**：将反差曲线层用 `layer.setProps(blend: "Luminosity")` 隔离色彩漂移；若在 `Normal` 模式下需要部分联动增艳但肤色/局部过艳，紧跟一层轻度负向 `layer.newAdjustmentLayer.vibrance`（或对溢出色相压低 `cameraRaw.hslSat`）温和回调。
4. **原生 `Color` 混合模式与保明度调色**：做纯色偏矫正或色彩风格叠加时，可将校色曲线/色彩层切为 `layer.setProps(blend: "Color")` 锁住明度骨架，或优先使用自带 `preserveLuminosity: true` 的 `colorBalance` / `photoFilter`。

### 风险与典型失败
- **反差与饱和双叠爆色**：先加 `vibrance`/`saturation` 再加 `contrast` 和 S 曲线，肤色变胡萝卜橙、晚霞红通道糊平。
- **单通道改色拉塌明度**：未开 `preserveLuminosity` 或狂拉绿通道曲线，修完色偏发现画面整体变暗变平。

### 验证与停止条件
- `inspect_region` 1:1 确认主体立体反差达标且肤色/高饱和色块纹理不糊不焦，`analyze_image` 无新增单通道硬截断即停。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，2016 第 2 版），Ch 3（L1439, L1467–L1474）、Ch 4《High-Contrast Lighting》（L2906–L2926）；
- *Photoshop LAB Color*（Dan Margulis，2006），Ch 1（L219）、Ch 2（L400–L402）、Ch 3（L722–L736）、Ch 14《Once for Color, Once for Contrast》（L5845–L5858）；并对齐 `capability-index.json` 混合模式约束。

---

## 卡片 9：“通透感”双因拆解——补色减法提纯与无可选颜色的分色近似

---
id: tonal.transparency-subtractive-and-selective-approx.009
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - analyze_image
  - compare_last_edit
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.hueSaturation
  - layer.newAdjustmentLayer.colorBalance
  - select.sky
  - select.colorRange
  - select.modify.feather
  - layer.layerMask.revealSelection
  - layer.layerMask.hideSelection
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.blacks
  - cameraRaw.whites
  - cameraRaw.dehaze
  - cameraRaw.pointCurve
  - cameraRaw.pointCurveRed
  - cameraRaw.pointCurveGreen
  - cameraRaw.pointCurveBlue
  - cameraRaw.hslHue
  - cameraRaw.hslSat
  - cameraRaw.hslLum
---
### 适用条件
- 用户要求画面“通透”“清澈”“去灰脏”，且画面因杂光、灰霾或互补色混杂导致色彩发浑（“脏而不透”），或多组互补主体色（如蓝天与金秋黄绿林木并存、远景天空泛紫外紫边）相互牵制时。

### 禁用与豁免
- 需保留晨雾、雨雾或逆光空气感的画面，禁止强去雾与过度补色提纯。
- 含大面积肤色的画面慎用全局单通道曲线大改色，须加蒙版隔离肤色；存在真实紫色主体（花朵、晚霞、服饰）时，禁止把紫色饱和度一刀切清零。
- **近似偏差声明（`Approximate`）**：PhotoCraft 无 Photoshop 原生 `可选颜色（Selective Color）` 调整层，无法按 CMYK 油墨百分比在单色域内独立增减补色；本卡通过“RGB 补色曲线 + Camera Raw 8 色 HSL + 羽化选区蒙版独立 `colorBalance`/`hueSaturation`”组合近似实现，需严防邻近色段差值过大或蒙版过硬引发色断。

### 观察证据
- 先判“平而不透”（仅端点/反差未展开）还是“脏而不透”（主色混入对立互补色：蓝天混黄/紫、绿植混红/品、晚霞混青）；结合 `analyze_image` 查清三通道有效像素边界，用 `inspect_effective_mask` 核查分区隔离边缘。

### 推荐工具
- 补色曲线：`layer.newAdjustmentLayer.curves`（或 `cameraRaw.pointCurve*`）配轻度 `cameraRaw.blacks`/`whites`/`dehaze`。
- 分色近似：`cameraRaw.hslHue`/`hslSat`/`hslLum`（8 色段），串扰严重时加 `select.sky` / `select.colorRange` + `select.modify.feather` + `layer.layerMask.revealSelection` / `hideSelection` 挂 `colorBalance` 或 `hueSaturation`。

### 操作顺序
1. **先治“平而不透”**：微调端点紧扣直方图有效像素起止边缘（切忌越过有效区硬裁），必要时极轻幅 `dehaze` 拂去表层灰霾。
2. **遵循“加不如减”补色提纯**：依据三组互补关系（**红↔青、绿↔品、蓝↔黄**），通过温和压制主色中的互补色杂讯提纯，而非狂拉主色饱和度：
   - 蓝天去黄灰（蓝通道去黄或红通道暗/中微降加青）；
   - 绿植去红闷（红通道微降加青、绿通道紧扣有效区、按需蓝通道微降带出鲜嫩支持色黄）；
   - 暖晚霞去青灰（蓝通道温和微降增暖黄、红通道避青干扰）。
3. **清理紫外线紫杂色与八色分工**：若远景或蓝天泛紫脏，在 `cameraRaw.hslSat` 轻降紫/洋红（观察不伤真紫物），微调蓝 `hslHue` 归正天蓝；同步微调蓝/浅绿与黄/绿的色相明度分离。
4. **跨区串扰隔离**：蓝天与暖前景相互打架时，用 `select.sky` 或 `select.colorRange` + 充分 `select.modify.feather` 隔离，分别挂独立 `colorBalance`/`hueSaturation` 分区净化。

### 风险与典型失败
- **加法思维狂拉饱和**：对发灰蓝天猛推蓝色饱和，只放大黄灰杂色与 8-bit 噪点。
- **HSL 单段极值或硬选区**：树冠与蓝天交界出现色阶断裂、彩边与马赛克噪点。

### 验证与停止条件
- `compare_last_edit` 确认色彩变“干净清澈”而非“廉价刺眼”；`analyze_image` 无单通道新剪切，`inspect_effective_mask` 过渡柔顺，`inspect_region` 1:1 检查天空与树冠交界无色断彩边即停。

### 来源定位（书名 / 版本 / 章节）
- 《数码摄影后期高手之路》（李涛），Ch 5.1.4（L2843–L2942）、Ch 6.1.1–6.1.5（L3271–L3372）、Ch 9.1–9.5.2（L4528–L4897，含紫外紫边清理技巧 L4822–L4826）。

---

## 卡片 10：sRGB 单通道剪切防护、克制饱和与高级灰/日系空气感构造

---
id: tonal.gamut-clipping-and-saturation-restraint.010
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.vibrance
  - layer.newAdjustmentLayer.hueSaturation
  - layer.newAdjustmentLayer.curves
  - filter.cameraRaw
  - cameraRaw.vibrance
  - cameraRaw.saturation
  - cameraRaw.hslSat
  - cameraRaw.hslLum
---
### 适用条件
- 画面含鲜红/明黄花瓣、晚霞、霓虹、艳丽服饰或高饱和蓝天，调色时易触发 sRGB 单通道撞墙剪切。
- 用户要求“干净”“高级灰”“德系低饱”“日系清新空气感”或避免廉价糖水过饱和时。

### 禁用与豁免
- 用户明确要求浓郁复古胶片或高饱和节日商业色时，豁免低饱和基线，但仍须守住非光源主体不单通道糊块的底线；霓虹灯芯或太阳中心等极小面积高光点允许溢出。
- **近似偏差声明（`Approximate`）**：PhotoCraft 锁定在 sRGB 8-bit 且无 ICC 渲染意图（Perceptual 感知压缩）引擎，本卡以 `vibrance` + 分色相 `hslSat`/`hslLum` + 柔和 `curves` 滚降人工近似“保相对色彩关系、防单通道硬裁”。

### 观察证据
- `analyze_image` 检出某一通道（常见 R 或 B）在 `255` 或 `0` 处剪切率突增而另两通道仍有余量；`inspect_region` 1:1 观察花瓣/服饰纹理是否塌陷为塑料平块或发生色相偏折（黄变橙、蓝变紫）。
- `inspect_document` 检查是否存在杂乱高纯补色撞击抢夺主体焦点。

### 推荐工具
- `layer.newAdjustmentLayer.vibrance` / `cameraRaw.vibrance`（默认优先于线性 `saturation`）、`cameraRaw.hslSat`/`hslLum` 与 `layer.newAdjustmentLayer.hueSaturation`（分色区）、`layer.newAdjustmentLayer.curves`（柔和滚降与空气感暗部压缩）。

### 操作顺序
1. **单通道防撞墙（保关系重于绝对鲜艳）**：增艳默认小幅用 `vibrance`；若某高饱和色区已逼近 255 发平，用 `cameraRaw.hslSat`（或 `hueSaturation` 对应色段）微降该色饱和并微调 `hslLum` 释放被压平的内部褶皱纹理，配合曲线柔和肩部滚降。
2. **构造“高级灰 / 德系低饱”**：用适度负 `vibrance`（保留淡雅色意而非变死灰）或 `hslSat` 压退次要杂色，全图仅留 1–2 个主色调的克制纯度，配合明度微提与温和软调反差提升耐看度。
3. **构造“日系清新 / 空气感”**：先用 `curves` 轻微提亮留白、极轻幅上移左下黑场端点 `[0, 0] → [0, y]` 消除重黑压迫（严防发白失骨），降低整体饱和度并在红通道暗部极微降加青，削弱色彩攻击性。
4. **先净暗部再降饱**：降饱和前确认暗部无严重脏色偏与彩噪，防止“灰而不净”。

### 风险与典型失败
- **单通道剪切塑料化**：R 通道顶死 255 使红花内部层次彻底消失。
- **全局 `saturation` 一刀切大降**：整图变成沉闷死灰；或暗部抬过头变白雾无骨。

### 验证与停止条件
- `analyze_image` 确认非光源主体的单通道剪切受控或回落；`inspect_region` 1:1 确认高饱和纹理细腻无偏折、肤色自然、低饱画面通透耐看即停。

### 来源定位（书名 / 版本 / 章节）
- *Real World Color Management*, 2nd Ed.（Bruce Fraser 等），Ch 1（L1287, L1330）、Ch 2（L1653–L1724）、Ch 3《Rendering Intents》（L1878–L1948）、Ch 12（L6265–L6278）；
- 《数码摄影后期高手之路》（李涛），Ch 4.2.4（L1974–L2020）、Ch 5.2.2（L2992–L3064）、Ch 6.1.6（L3458–L3461）、Ch 10.6.2 & 10.7.2（L5208–L5262）。

---

## 卡片 11：四轮色彩分级与 RGB 8-bit 电影感近似构造（无 LOG / 3D LUT 边界）

---
id: tonal.color-grading-and-cinematic-approx.011
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - compare_last_edit
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.colorBalance
  - cameraRaw.contrast
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.pointCurve
  - cameraRaw.vibrance
  - cameraRaw.gradeShadows
  - cameraRaw.gradeMidtones
  - cameraRaw.gradeHighlights
  - cameraRaw.gradeGlobal
  - cameraRaw.gradeBalance
  - cameraRaw.gradeBlending
  - cameraRaw.grainAmount
  - cameraRaw.grainSize
  - cameraRaw.grainRoughness
  - cameraRaw.vignetteAmount
  - cameraRaw.vignetteFeather
---
### 适用条件
- 基础白平衡与曝光准确的前提下，需要塑造克制“暖高光 + 冷阴影”光氛、黑白双调/暖调相纸感，或用户请求“电影感 / 电影色调 / 胶片氛围”时。

### 禁用与豁免
- **严禁声称或尝试 16-bit LOG 转换、`.dcp` 配置文件替换或 3D LUT 加载**（均属 `Unsupported`）。
- 严格纪实、商业色准图豁免色彩分级；严重欠曝或暗部高噪原图禁用强分离着色与大颗粒叠加，以防 8-bit 暗部色带崩溃。
- **近似偏差声明（`Approximate`）**：本卡在 sRGB 8-bit 内通过柔和曲线缓冲 + 四轮 `grade*` 分级 + 低饱和 + 细腻颗粒近似电影色调的可观测视觉结构，不等价于 16-bit LOG 宽容度或 3D LUT 跨通道查找表。

### 观察证据
- `analyze_image` 确认原片曝光准确、中间调信息饱满；`inspect_document` 识别场景真实光源逻辑与冷暖主轴；调色后用 `compare_last_edit` 与 1:1 `inspect_region` 检查暗部色带及肤色安全。

### 推荐工具
- `filter.cameraRaw` 四轮色彩分级（`gradeShadows`/`gradeMidtones`/`gradeHighlights`/`gradeGlobal`，每轮必传完整 `{hue, sat, lum}`；配 `gradeBalance` 与 `gradeBlending`）、`pointCurve`、`vibrance`、`grain*`、`vignette*`；辅以 `layer.newAdjustmentLayer.curves` 与 `colorBalance`。

### 操作顺序
1. **建立柔和动态缓冲**：适度收住刺眼高光、微提关键阴影，在 `pointCurve` 上做柔和 S 形并极轻微抬高黑场端点（防硬切死黑），保留电影感中灰顺滑度。
2. **区分“单色调统一”与“冷暖分离分级”**：
   - 统一底色（黑白暖/冷调或轻胶片基调）优先仅用 `gradeGlobal`（低 `sat` 约 `5..18`）；
   - 冷暖呼应（如阴影微偏青蓝、高光微偏琥珀暖黄）分设 `gradeShadows` 与 `gradeHighlights`（极低 `sat` 约 `8..25` 起步），含人物时确保 `gradeMidtones` 严守肤色不染青绿，用 `gradeBalance` 阻止暖高光渗脏暗部、用 `gradeBlending` 柔化交界。
3. **收敛饱和度与可选胶片收尾**：微降 `vibrance` 去掉数码糖水味；按需加极轻 `grainAmount`（`grainSize <= 25` 防画面发虚，适中 `grainRoughness`）及高羽化轻暗角收边。

### 风险与典型失败
- **8-bit 暗部高饱和着色出彩带**：缺乏 LOG 冗余，阴影 `sat` 过高秒出阶梯脏斑。
- **套路化强青橙毁肤色**：无视现场光源硬套浓烈青橙，人脸蜡黄、阴影发绿脏。

### 验证与停止条件
- `compare_last_edit` 呈现克制自然的冷暖叙事氛围而非廉价滤镜感，`inspect_region` 1:1 确认暗部无色带、肤色自然、颗粒细腻不糊边即停。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，2016 第 2 版），Ch 3《Split Toning Panel》（L1618–L1648）、Ch 4（L3264–L3303, L3490–L3557）；
- 《数码摄影后期高手之路》（李涛），Ch 4.4.2–4.4.3（L2444–L2526）、Ch 6.1.7（L3470–L3500）、Ch 11.1–11.3（L5475–L5652）。

---

## 卡片 12：光学色温滤镜（`photoFilter`）与单色着色（`hueSaturation` `colorize`）克制用法

---
id: tonal.photo-filter-and-monochrome-colorize.012
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - compare_last_edit
  - layer.newAdjustmentLayer.photoFilter
  - layer.newAdjustmentLayer.hueSaturation
  - layer.setAdjustment
  - layer.setProps
  - layer.layerMask.revealSelection
---
### 适用条件
- 需要像在镜头前加装传统光学温/冷滤镜（如 81/85 暖调、80/82 冷调）一样，对整图或局部蒙版区域施加极温和、统一的色温氛围过渡，而不想改动复杂曲线或白平衡时。
- 需要为已去色或特定风格画面做均匀的单色调着色（如复古棕褐、冷蓝单色），或局部统一杂乱背景色相时。

### 禁用与豁免
- 面对多阶调方向相反的交叉色偏时，禁止靠单层 `photoFilter` 硬盖（转卡片 7 用 `colorBalance` 或分通道 `curves`）。
- 启用 `hueSaturation(colorize: true)` 会将整层所有像素统一映射至单一色相，严禁在需要保留多色层次的常规写实彩色照片上无蒙版开启。

### 观察证据
- `inspect_document` 评估全图或目标局部的冷暖统一需求；施加后用 `compare_last_edit` 与 `inspect_region` 检查是否因浓度过高导致画面蒙雾、亮部白场染脏或反差发平。

### 推荐工具
- `layer.newAdjustmentLayer.photoFilter`：6 种经典光学预设（`warming85`/`warmingLBA`/`warming81`/`cooling80`/`coolingLBB`/`cooling82`）或自定义 `color: "#rrggbb"`（二选一），配合 `density`（`0..100`）与 `preserveLuminosity: true`。
- `layer.newAdjustmentLayer.hueSaturation`（`colorize: true`，全局 `hue: 0..360`、`saturation: 0..100`），配合 `layer.setAdjustment` 微调与 `layer.setProps(opacity)` 收束。

### 操作顺序
1. **光学冷暖微润（`photoFilter`）**：
   - 缓和阴天/阴影蓝偏优先试 `warming81` 或 `warming85`，温和压制室内钨丝灯橙黄试 `cooling80` 或 `cooling82`；
   - 默认开启 `preserveLuminosity: true`，`density` 从低值（约 `10–25`）起步，若仅作用于局部混合光源则配羽化 `layer.layerMask.revealSelection`。
2. **克制单色调色（`hueSaturation` `colorize`）**：
   - 仅在单色风格创作或局部单色背景统一时设 `colorize: true`，选定目标 `hue`（0–360）并保持低 `saturation`（约 `8–25`），严防过艳失真；
   - 若需高光与阴影呈现不同冷暖双调，改用卡片 11 的四轮色彩分级（`gradeGlobal`/`gradeHighlights`/`gradeShadows`）而非单色 `colorize`。
3. 用 `layer.setProps(opacity)` 与开关可见性对比确认不损伤反差通透度。

### 风险与典型失败
- **`photoFilter` 浓度过高起雾**：高 `density` 像罩上一层染色玻璃，削弱白场通透感与局部层次。
- **`colorize: true` 误开破坏多色画面**：瞬间抹掉原图全部自然色相差异。

### 验证与停止条件
- `compare_last_edit` 与 `inspect_region` 确认冷暖过渡自然、亮部未显脏雾、明度骨架未受破坏即停。

### 来源定位（书名 / 版本 / 章节）
- *Real World Color Management*, 2nd Ed.（Bruce Fraser 等），Ch 1《Color Constancy / Opponency》（L984–L1029, L1273–L1292）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，2016 第 2 版），Ch 4《Warm/Cold Toning》（L3490–L3557）；并严格对齐仓库 `tonal.py` 参数真值。
