# 黑白与单色摄影专库（Monochrome）

> **题材隔离声明**：本文件仅适用于黑白转换、单色影调塑造与银盐/硒调/冷暖分离调色题材。黑白脱离色彩饱和度耦合后，**允许且常需比彩色版更广的影调反差与局部质感幅度**——但此高反差宽容度**严禁回串至彩色人像或低饱和自然风光**；同时，用户未要求转黑白或原图色彩本身构成核心表达时，严禁擅自去色。

## 题材决策速览

- **专属视觉重心**：用纯粹的**灰阶明度分离、线条节奏、光影体量与情绪影调矩阵**取代色相对比，让观者在无色画面中依然清晰感受到主体层级与材质深度。
- **保护对象清单**：
  - 彩色原图在转黑白前的色相“原料库”（始终保留可逆图层/智能滤镜，绝不在前期做不可逆灰度化）；
  - 原本靠色相区分的相邻主体与背景的**灰阶分离度**（防红花绿叶、蓝天白云黏连成同一中灰）；
  - 原蓝天、水面与人像皮肤过渡带的 **RGB 8-bit 平滑阶调**（防重压蓝通道引爆噪点与色带断层）；
  - 高调或低调黑白作品的合法情绪留白/留黑（不强求每张图都机械占满 0–255）。
- **禁忌清单**：
  - 严禁把“单步机械去饱和（直接 `saturation: -100` 且不做分色明度映射）”当成黑白成品；
  - 严禁在 RGB 8-bit 下把 `cameraRaw.hslLum` 单色段（尤其是 `blue`）拉至极端（如低于 -50 至 -80），导致晴空噪点炸裂、色带撕裂与山脊锯齿白边；
  - 严禁假设或调用当前引擎不存在的原生 `Black & White` 调整层、`Convert to Grayscale` 复选框、`Channel Mixer`、`Apply Image`、`Blend If` 或 `Color` 混合模式；
  - 严禁在用户要求“纯净中性黑白”时私自添加分离色调，或在调色时将饱和度推得过高沦为廉价单色染色图。

---

## 卡片 1：黑白媒介表达抉择与“敌友”色相预判

---
id: subject.monochrome.medium-decision.001
support: Conceptual
capability_refs:
  - inspect_document
  - analyze_image
---

### 适用条件
- 决定一张彩色照片是否真正适合转为黑白媒介表达，或在正式动用黑白转换工具之前，评估原彩色画面中哪些物体依赖色相分开、直接去色后会否塌缩黏连时。

### 禁用与豁免
- **媒介抉择前置门禁**：彩色与黑白是两种独立视觉媒介。若原图中的色彩本身构成核心情感或叙事锚点（即使色彩极淡、近乎单色，但去掉色温后情感与区分度显著坍塌），严禁建议或执行转黑白。
- 用户明确指定保留彩色时，绝对不擅自去色。

### 观察证据
- 调用 `inspect_document` 在**彩色原图**上排查两件事：
  1. **去色净收益**：去掉杂乱干扰色后，线条、几何结构、质地与明暗冲突是否反而跃然纸上？
  2. **影调黏连（Tonal Merge）与“敌友关系”**：标出画面中靠色相而非明度分开的关键组合（如红花/红屋 vs 绿叶、蓝天 vs 浅白云、暖岩 vs 灰石、橙肤 vs 绿背景），预判谁该压暗、谁该提亮。
- 调用 `analyze_image` 检视原图整体动态分布与高/低调潜质。

### 推荐工具
- 仅观测与决策：`inspect_document`、`analyze_image`（将最终灰阶分离策略与目标影调写入预视觉化意图卡后再进入卡片 2）。

### 操作顺序
1. **媒介必要性评审**：在意图卡中明确写清“为何本图用黑白优于彩色”（或明确否定转黑白、保留彩色）。
2. **列明彩色原图的“敌友清单”**：趁彩色信息尚在眼前，记下必须拉开灰阶的主次色相（例如：压暗蓝天凸显白云与暖石；提亮或稳住橙肤与红唇防斑驳；压暗干扰色块将其隐入背景）。
3. **预判滤镜连锁副作用**：提醒自己“压暗蓝色会同步影响阴影中的冷蓝反光，提亮绿色会连带影响含黄绿的受光草地”，据此提前决定全图分色是否足够、还是需要局部蒙版分担。

### 风险与典型失败
- **先去色再凭记忆猜色相**：一上手就全图去饱和，看不到原色分布，导致后续乱调曲线却永远分不开已经撞成同一灰阶的红与绿。
- **盲目跟风把靠色彩取胜的作品硬转黑白**：画面瞬间失去情绪灵魂。

### 验证与停止条件
- 意图卡中已清晰写明：转黑白的表达理由、核心需要拉开灰阶的色相对照组、以及预期影调基调（高调/中调/低调/全长调），即可进入执行卡。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，2012 年第 1 版）：第 6 章《色彩》（L1403–L1441）、第 7 章《黑白滤镜》（L1664–L1744）；
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 7 章 §7.1–7.6 黑白“敌友分明”原则（L4163–L4365）。

---

## 卡片 2：严禁机械去色——`cameraRaw.hslLum` + `temperature`/`tint` 分色明度分离

---
id: subject.monochrome.panchromatic-hsl-separation.002
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - compare_last_edit
  - create_checkpoint
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.hslLum
  - cameraRaw.hslSat
  - cameraRaw.hslHue
  - cameraRaw.temperature
  - cameraRaw.tint
  - cameraRaw.noiseLuminance
  - cameraRaw.noiseColor
  - layer.newAdjustmentLayer.hueSaturation
  - layer.setProps
---

### 适用条件
- 将彩色照片转为层次分明的黑白影像，需要主动控制不同原始色相映射后的灰阶明暗（数码模拟传统红/橙/黄/绿/蓝光学黑白滤镜与全色胶片响应），涵盖风光压天提绿、人像平滑肤色、建筑突出石材与天空反差等场景。

### 禁用与豁免
- **严禁把单步全局 `saturation: -100` 当作黑白转换终点**（固定权重去色极易造成灰平黏连）。
- **引擎近似声明**：PhotoCraft 当前没有原生 `Black & White` 调整层、`Convert to Grayscale` 开关、`Channel Mixer` 或 `Apply Image` 单通道混合。本卡通过 **Smart Object `filter.cameraRaw` 八段 `hslLum` + `temperature`/`tint` 白平衡权重杠杆 + 顶层去色层**近似实现全色黑白转换。注意：HSL 按色相带分段而非线性 RGB 通道加权，在 RGB 8-bit 下大幅拉扯相邻色段极易产生边缘锯齿、噪点放大与色带断层，必须严格限幅并 1:1 复核。

### 观察证据
- 转黑白前确保已完成几何定型、清污修复与基础曝光平衡，保留完整彩色信息作“原料库”；
- 调整后调用 `inspect_region` **1:1 重点抽检原蓝天渐变、水面与人物脸颊**，排查蓝通道拉暗引爆颗粒噪点或 8-bit 断层，并核查红/橙肤色过渡是否平滑无斑驳。

### 推荐工具
- **推荐路径 A（解耦保序双层法，最稳妥）**：底图转 Smart Object（`layer.smartObjects.convertToSmartObject`）挂 `filter.cameraRaw` 调 8 段 `cameraRaw.hslLum` + `temperature`/`tint`（不在此处去饱和），顶层独立叠加 `layer.newAdjustmentLayer.hueSaturation`（全局 `saturation: -100`）作为实时灰阶监看与输出层——100% 保证“先分色明度映射、后转黑白”，且随时可用 `layer.setProps(visible)` 关顶层回看原色分布；
- **备选路径 B（单滤镜全色法）**：在单 `filter.cameraRaw` 中将 8 段 `cameraRaw.hslSat` 全设 `-100`（保留色彩底层维度）并配合 `hslLum`/`hslHue`/`temperature`/`tint` 调控——**务必以 `compare_last_edit` 实测确认 `hslLum` 生效**；
- 蓝通道抑噪辅助：`cameraRaw.noiseLuminance`、`cameraRaw.noiseColor`。

### 操作顺序
1. 先 `create_checkpoint` 存档，搭建路径 A 的两级非破坏性黑白栈（底层 Smart Object + 顶层 `hueSaturation(saturation: -100)`）。
2. **按题材映射八段 `cameraRaw.hslLum`（模拟全色滤镜）**：
   - **风光 / 建筑**：适度压低 `blue` / `aqua`（模拟黄/橙/红滤镜压暗晴空、凸显白云与石材建筑），温和提亮或错开 `yellow` / `green`（注意自然绿植多含黄，错开二者可拉开嫩叶与暗冠层次）；
   - **人像**：精细调节 `orange`（主控肤色明度）与 `red`（唇色与局部泛红），保持 `red`/`orange`/`yellow` 相邻滑杆平滑衔接，避免把皮肤撕出暗斑。
3. **善用隐藏杠杆 `temperature` / `tint`**：在去色前微调白平衡色温与色调，可整体平移不同色相落入各灰阶带的权重，快速柔滑微调全局灰度分布。
4. **严守蓝通道爆噪与相邻色相跨度红线**：压低 `blue` 明度通常控制在克制区间（警惕低于 -50 在 8-bit 天空炸出严重颗粒与断层），相邻色相（如 `aqua` 与 `blue`）跨度尽量平滑；若天空仍起噪，及时温和补 `noiseLuminance` / `noiseColor` 或改由卡片 5 分区曲线分担。

### 风险与典型失败
- **直接拉死 `blue` 明度（如 -70 至 -100）**：把本来信噪比最差的蓝色通道噪点彻底炸到前台，并在晴空渐变与山脊/楼顶交界撕出条纹色带与亮白锯齿边。
- **人像中 `red` 与 `orange` 反向拉扯过猛**：面部红润区与普通肤色边界发花、显脏显老。
- **多通道同步大幅上推或下压**：引起高光死白或阴影死黑硬裁切。

### 验证与停止条件
- `inspect_document` 下原彩色“敌友”主体在纯灰阶中清晰分离、层次通透；
- `inspect_region` 1:1 确认原蓝天渐变与肤色过渡平滑无爆噪、无 8-bit 断层，即完成灰阶映射进入影调定型。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，2012 年第 1 版）：第 7 章（L1664–L1744）、第 11 章（L3598–L3603）；
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 7 章 §7.1–7.10（L4163–L4540）；
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 6.1.6–6.1.7（L3373–L3503）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009）：Chapter 6 *Smarter black and white conversions* / *HSL grayscale conversions*（L5794–L5934）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 3 章（L1591–L1617）、第 4 章 *Panchromatic Response*（L3426–L3619）。

---

## 卡片 3：黑白专属更广影调反差空间与高 / 低调自由度

---
id: subject.monochrome.expanded-contrast-latitude.003
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.contrast
  - cameraRaw.clarity
  - cameraRaw.curveHighlights
  - cameraRaw.curveLights
  - cameraRaw.curveDarks
  - cameraRaw.curveShadows
  - cameraRaw.pointCurve
  - layer.newAdjustmentLayer.curves
  - layer.setProps
---

### 适用条件
- 完成分色灰阶转换后，进入黑白影调骨架塑形阶段：利用黑白脱离色彩饱和度耦合的独特优势，建立比彩色版更有张力的全局与中灰微反差，同时按情绪把控高调/中调/低调端点自由度时。

### 禁用与豁免
- **禁止把此卡的强反差、强 `clarity` 幅度照搬回彩色人像或自然彩色风光**（彩色下会立刻引发肤色发橘、高饱和溢色与硬黑脏边）。
- 宁静晨雾黑白、柔美高调人像或极简留白黑白，严禁机械把直方图拉满纯黑 0 和纯白 255。

### 观察证据
- 通过 `analyze_image` 观察黑白直方图形态是否契合目标影调情绪（全长调戏剧反差 / 低长调沉稳深邃 / 高长调轻盈通透 / 中短调静谧克制）；
- 通过 `inspect_region` 1:1 检查高光白区（雪、云、白墙）与深暗部纹理是否因曲线过陡而出现 8-bit 阶调断裂或死白死黑平台。

### 推荐工具
- 去色层之上的独立 `layer.newAdjustmentLayer.curves`（精准拉陡主体所在灰阶区段，且支持 `layer.setProps` 回调 `opacity`），或底层 Smart Object `filter.cameraRaw` 中的 `cameraRaw.contrast`、`clarity`、`pointCurve` 与参数曲线组（`curveHighlights`、`curveLights`、`curveDarks`、`curveShadows`）。

### 操作顺序
1. **确立黑白影调基调**：对照预视觉化意图卡决定是否需要扎实黑点与通透亮白，或刻意保留高调缺黑 / 低调缺白的情绪空间。
2. **释放黑白专属的影调张力**：脱离色彩干扰后，适当加强 `cameraRaw.contrast`、`clarity` 或在顶层 `layer.newAdjustmentLayer.curves` 拉出更鲜明的 S 型曲线，并善用参数曲线 `curveLights` / `curveDarks` 雕琢 1/4 调与 3/4 调微反差，让在彩色中看似“偏强”的质感在黑白里恰好立住视觉骨力。
3. **把最陡斜率留给主体灰阶**：遵循曲线斜率预算——如果主体位于中灰到亮灰（如建筑石面或云海），将该段曲线略拉陡并容忍非关键边角微平，而非粗暴全段拉爆。
4. **1:1 核验 8-bit 阶调完整性**：检查平滑灰阶过渡带（天空、暗背景、皮肤）无梳状断层（Posterization）与明显明暗硬晕。

### 风险与典型失败
- **彩色反差习惯过保守**：仅转灰不重塑影调，成片显得软绵无力、缺乏黑白应有的雕塑光影感。
- **直方图强迫症拉死两端**：毁掉高调雾景或低调沉思作品的微妙灰阶呼吸感。
- **过猛叠加 `clarity` + 陡 S 曲线**：在 RGB 8-bit 下让建筑与山脊轮廓产生黑晕与灰阶断层。

### 验证与停止条件
- `inspect_document` 缩略图下黑白骨架硬朗清晰、视觉落点与影调情绪完全成立；
- `inspect_region` 1:1 确认关键受光面与暗部留有质感、平滑灰阶无 8-bit 断层即停止反差叠加。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 4 章 *Optimized B&W Tone Mapping*（L3426–L3619）；
- 《摄影的艺术》（Bruce Barnbaum，2012 年第 1 版）：第 3 章（L718–L755）、第 11 章（L3528–L3565）；
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 10.3 黑白影调曲线（L4971–L4990）。

---

## 卡片 4：无 `Color` 模式下的单色与分离调色（银盐暖调 / 硒调 / 冷调）

---
id: subject.monochrome.split-and-silver-toning.004
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.gradeGlobal
  - cameraRaw.gradeHighlights
  - cameraRaw.gradeMidtones
  - cameraRaw.gradeShadows
  - cameraRaw.gradeBalance
  - cameraRaw.gradeBlending
  - layer.newAdjustmentLayer.colorBalance
  - layer.setAdjustment
  - layer.setProps
---

### 适用条件
- 黑白明暗影调完全定型后，希望赋予作品类似暗房暖调银盐纸、古典棕褐（Sepia）、冷调铂金或硒调（Selenium，暖高光配微冷阴影）等克制情感色彩倾向，以增强空间纵深与工艺质感时。

### 禁用与豁免
- 用户明确要求“纯粹中性黑白（Neutral B&W）”时，严禁私自添加任何着色。
- **引擎边界与图层顺序红线（`Approximate`）**：PhotoCraft **不支持 `Color` 混合模式，也不支持 `Blend If`**，严禁照搬教程的 `Color` 模式调色层或双曲线 `Blend If` 配方。此外，若你采用卡片 2 的“顶层 `hueSaturation(saturation: -100)` 去色层”结构，**任何着色层必须位于去色层之上**（放在去色层下面会被直接洗回无色！）；若在单 `filter.cameraRaw` 内使用色轮分级，须确认该滤镜位于去色之后或实测 `compare_last_edit` 验证色轮着色未被内部去饱和抹掉。

### 观察证据
- 着色前先通过 `inspect_document` 判定作品属于高调、中调还是低调，以决定 `gradeBalance` 的偏移方向；
- 着色后用 `analyze_image` 核查两端黑白端点是否因着色被推离或裁切，并用 `inspect_region` 检视中灰过渡带是否纯净平滑。

### 推荐工具
- **路径 A（去色层之上的独立调整层，层级逻辑最清晰）**：在顶层 `hueSaturation(-100)` **上方**新建 `layer.newAdjustmentLayer.colorBalance`，分别轻调 `shadows` / `midtones` / `highlights` 并**强制开启 `preserveLuminosity: true`**（因无 `Color` 模式，必须靠此参数尽力守住黑白明度骨架），再用 `layer.setProps` 将 `opacity` 回调至克制区间；
- **路径 B（Camera Raw 精准色轮分级）**：在确认不被上方去色层洗掉的前提下，使用 `filter.cameraRaw` 的 `cameraRaw.gradeGlobal`（统一银盐暖/冷调），或组合 `gradeHighlights` + `gradeShadows`（保持 `lum: 0` 保护明度）+ `gradeBalance` + `gradeBlending`。

### 操作顺序
1. **影调定型后再着色**：调色只是点睛收尾，绝不能替代前面的黑白明暗塑形。
2. **按目标暗房质感选择低饱和配色起点**：
   - **银盐暖调（Warm Silver）**：极低饱和 `gradeGlobal` 微暖米黄/琥珀，或仅给 `gradeHighlights` 轻暖并负偏 `gradeBalance` 保持暗部中性沉稳；
   - **棕褐 + 硒双调色（Sepia / Selenium）**：`gradeHighlights` 设暖棕黄（`hue` 约 40–55，低 `sat` 5–18，`lum: 0`）+ `gradeShadows` 设极淡冷青蓝或深硒紫（`hue` 约 225–250，更低 `sat` 5–12，`lum: 0`）；
   - **纯冷调（Cold Tone）**：`colorBalance(preserveLuminosity: true)` 或色轮赋予极淡青蓝，适合雪山、极简建筑与冷静纪实。
3. **按高/低调校准切点与柔和度**：高调图暗部极少，应向阴影侧微调 `cameraRaw.gradeBalance` 令冷调暗部隐约显现；低调图反之，向高光侧微调 `gradeBalance` 防止阴影色吞没全部中灰。设置较高 `cameraRaw.gradeBlending`（`50–80`）确保冷暖在中间调无痕衔接。
4. **暗部克制复核**：阴影着色务必比高光更克制，守住黑白片厚重深黑骨架；通过 `layer.setProps` 回调不透明度至“若隐若现的质感倾向”而非明显染色感。

### 风险与典型失败
- **把着色层放错在去色层下方**：参数拉满画面依然全灰，误判工具失效。
- **饱和度过重或忘开 `preserveLuminosity: true`**：作品沦为俗艳廉价的棕色/蓝色滤镜图，同时破坏原本调好的黑白反差与高光层次。
- **阴影染色过浓**：暗部发浑发紫，失去银盐暗部的深沉通透感。

### 验证与停止条件
- `inspect_document` 下呈现克制高级的银盐暖/冷/硒调气韵而非明显人工染色；
- `analyze_image` 确认原黑白两端无新裁切、`inspect_region` 中灰平滑无断层即停止。

### 来源定位（书名 / 版本 / 章节）
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009）：Chapter 6 *Split color toning with Color Balance* / *Camera Raw Split Toning*（L5859–L5950）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 4 章 *Warm Toning / Split Toning / Cold Toning*（L3426–L3619）；
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 10.3 黑白分离色调（L4971–L4990）。

---

## 卡片 5：分区差异化黑白滤镜与克制局部留色

---
id: subject.monochrome.local-filter-and-spot-color.005
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - select.sky
  - select.colorRange
  - select.modify.feather
  - select.deselect
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.hueSaturation
  - layer.layerMask.revealSelection
  - layer.layerMask.hideSelection
  - layer.layerMask.edit
  - paint.stroke
  - layer.setProps
---

### 适用条件
- 两类进阶黑白需求：① 单一全图 `hslLum` 滤镜存在不可兼顾的副作用（例如压暗晴空蓝色时连带把阴影冷反光或蓝衣压死），需要对天空与地面/主体施加分区差异化黑白影调控制；② 用户明确要求“局部留色（Spot of Color，仅保留单一视觉焦点色彩、其余转黑白）”的创意表达时。

### 禁用与豁免
- 除非用户明确要求局部留色，否则严禁主动制作“黑白配一朵红花”式局部留色效果（易显俗套）。
- **近似偏差声明**：PhotoCraft 无法像传统暗房多滤镜曝光或通道计算那样直接把两套不同 `B&W` 调整层按通道混合；本卡以“全局温和 `hslLum` 定大局 + `select.sky`/`select.colorRange` 羽化像素蒙版包裹的局部 `curves` 层（或带蒙版的去色 `hueSaturation` 层）”近似实现分区差异化控制。

### 观察证据
- 通过 `inspect_document` 确认全图分色产生副作用的具体区域，或在局部留色任务中明确唯一需要保留色彩的焦点边界；
- 建蒙版后必用 `inspect_effective_mask` 校验选区过渡，再在 1:1 `inspect_region` 下检查灰阶与留色边界是否渗色或产生亮白光晕。

### 推荐工具
- 分区黑白影调：`select.sky` / `select.colorRange` + `select.modify.feather` + 独立 `layer.newAdjustmentLayer.curves` + `layer.layerMask.revealSelection` + `layer.layerMask.edit` + `paint.stroke`；
- 局部留色：顶层 `layer.newAdjustmentLayer.hueSaturation`（`saturation: -100`）+ `layer.layerMask.hideSelection`（或全白蒙版上黑色 `paint.stroke` 精准擦出唯一留色主体）+ `layer.setProps`。

### 操作顺序
1. **分区差异化影调**：先用卡片 2 做温和无爆噪的全局黑白基线（保住人像或地面细节，不为了天空硬拉死蓝通道），再用 `select.sky` 或 `select.colorRange` 加柔和羽化单独压暗天空或提亮局部主体，配合 `inspect_effective_mask` 确保山脊/建筑边无晕边。
2. **克制局部留色（仅当用户明确要求）**：在彩色基准顶层建 `hueSaturation(saturation: -100)`，用 `select.colorRange` 或精细手绘蒙版（`paint.stroke`）仅将唯一焦点主体在蒙版中涂黑以显露原色，清除多余散落同色杂点（避免背景碎片也漏出颜色），并用极小羽化收紧边缘防彩边溢漏。

### 风险与典型失败
- **局部留色漏掉边缘或残留背景同色碎点**：主体边缘露出一圈灰边或背景角落莫名冒出几块彩色杂斑，破坏画面统一感。
- **天空局部曲线羽化不当**：在黑白高反差下，选区边界的白边/黑晕比彩色图更加刺眼。

### 验证与停止条件
- `inspect_effective_mask` 确认蒙版边界干净、无背景杂色泄漏；
- `inspect_region` 1:1 检查分区交界与留色边缘自然无晕边、无色带即停止。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，2012 年第 1 版）：第 7 章分区黑白滤镜思路（L1664–L1744）；
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 6.1.6–6.1.7 保留单一焦点色彩（L3373–L3503）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 4 章局部单色留色蒙版原则（L3426–L3619）。
