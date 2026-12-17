# 夜景与弱光摄影专库（Night & Low-Light）

> **题材隔离声明**：本文件仅适用于城市夜景、弱光室内、星空暗夜与高 ISO / 长曝光（含热噪）题材。本专库的深黑保留原则、重度双降噪顺序与极细颗粒补肌理技法**严禁串入低 ISO 日光风光或常规棚拍人像**；同时严禁把日光风光的强提阴影、强去雾（`cameraRaw.dehaze`）与高饱和拉满习惯套入夜景。

## 题材决策速览

- **专属视觉重心**：守住**夜色深邃沉稳的低调骨架**，以受光建筑、街灯、车轨或人物微光作为清晰主落点，在“暗部纯净度”与“主体真实纹理”之间建立克制平衡。
- **保护对象清单**：
  - 合法的夜空深黑与大面积纯阴影氛围（夜景天然属于低调，绝非欠曝故障）；
  - 点光源核心（路灯、车灯、霓虹灯管）的自然光晕过渡（核心允许小面积合法触顶 255）；
  - 暗部受光建筑立面、招牌细字与暗影轮廓的可用真实质感（不因降噪糊成蜡像塑料面）；
  - 城市夜景多光源（暖钠灯 / 冷天光 / 霓虹彩光）的真实冷暖戏剧张力。
- **禁忌清单**：
  - 严禁盲目拉高 `cameraRaw.shadows` 与 `exposure` 把夜景洗成“灰白噪点白昼”；
  - 严禁把 `cameraRaw.noiseColor` 推到极端（如 >50），导致远景细小霓虹与彩色标牌褪色渗边；
  - 严禁追求“绝对零噪点”把 `cameraRaw.noiseLuminance` 拉满抹成塑料油画，或在高噪画面推高 `sharpenDetail` 锐出砂砾；
  - 严禁对高饱和红/蓝霓虹叠加高 `saturation`/`vibrance` 造成 RGB 8-bit 单通道截断色块；
  - 严禁假设存在 PhotoCraft 未提供的 `LuminanceContrast`、`ColorSmoothness` 或第三方 AI 降噪插件。

---

## 卡片 1：合法保留夜景深黑与点光源高光溢出（拒绝死拉暗部）

---
id: subject.night.legitimate-blacks-and-speculars.001
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - create_checkpoint
  - restore_checkpoint
  - filter.cameraRaw
  - layer.smartObjects.convertToSmartObject
  - layer.smartFilter.setParams
  - cameraRaw.exposure
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.blacks
  - layer.newAdjustmentLayer.curves
---

### 适用条件
- 所有夜景、黄昏弱光与室内暗调照片的基础曝光阶段，面对直方图重心天然偏左（暗部像素占比高）且局部灯源右侧触顶 255 时，确立不破坏夜色氛围的合法影调边界。

### 禁用与豁免
- 若画面因严重欠曝导致**核心主体本身**（而非夜空/暗背景）完全不可辨识，允许克制抬升中间调与局部受光区，但仍须紧盯 1:1 暗部噪点上限。
- Mode A 仅输出夜景曝光与噪点诊断，不执行修改；Mode B 机械指令禁止触发。

### 观察证据
- 调用 `analyze_image` 读取直方图，严格遵守铁律：**夜景左侧大量暗像素与右侧极小面积灯芯 255 尖峰均属正常物理曝光**，绝不是需要把直方图拉满 0–255 的故障信号；
- 通过 `inspect_document` 与 `inspect_region` 区分“应当沉黑的夜空/纯背阴面”与“必须保留结构细节的受光建筑/主体”，并核查路灯/霓虹周边的光晕过渡是否已糊成单色色块。

### 推荐工具
- `create_checkpoint` 锚定原图；Smart Object 上 `filter.cameraRaw`（`exposure`、`highlights`、`shadows`、`blacks`）与独立 `layer.newAdjustmentLayer.curves`；过拉伤及氛围时立即 `restore_checkpoint` 回退。

### 操作顺序
1. **将“夜景深黑与灯芯自然亮度”写入 `preserve`**：动手前明确哪些夜空与纯阴影区域合法保持深黑，哪些受光主体需要清晰度。
2. **先控灯光过渡、不强压灯芯成灰**：适度负向调节 `cameraRaw.highlights` 仅用于收回招牌文字、灯罩边缘及建筑高光反射纹理；允许路灯灯芯、车灯核心等极小镜面点光源保留 255 亮白，切忌把所有高光压成脏灰泥块。
3. **极度克制提拉 `cameraRaw.shadows`**：在 RGB 8-bit 管线下，暗部编码阶调最稀疏、噪点信噪比最差；仅按主体可读需要轻幅上抬阴影，一旦 1:1 观察到暗部翻出明显色块与彩噪，立刻止步或改用温和中间调 `curves` 替代。
4. **保持低调对比度节奏**：以整体夜色静谧或璀璨通透为目标，确保成片看起来依然是“真实的夜晚”。

### 风险与典型失败
- **直方图强迫症把夜景修成“阴天白天”**：大拉 `exposure` + `shadows` 让夜空浮起大片脏灰与彩斑，彻底毁掉夜景应有的深邃对比与静谧感。
- **过度压高光致灯源发灰死气**：把点光源核心拉灰，整张夜景显得晦暗无光。

### 验证与停止条件
- `inspect_document` 下夜色深沉稳重、灯光亮而不炸、受光主体层次可读；
- `inspect_region` 1:1 确认暗部未因提亮而翻出严重 8-bit 色块与噪点失控即停止基础曝光拉伸。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，2012 年第 1 版）：第 3 章（L718–L755）、第 11 章《直方图与黑/白点》（L3460–L3565）、第 13 章《神话#4 & #7》（L4115–L4242）；
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 10.5.1 低调黑夜氛围原则（L5016）。

---

## 卡片 2：高感彩色与亮度双降噪顺序（先控彩斑，再最小够用亮度降噪）

---
id: subject.night.dual-denoise-sequence.002
support: Native
capability_refs:
  - inspect_region
  - compare_last_edit
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.noiseColor
  - cameraRaw.noiseColorDetail
  - cameraRaw.noiseLuminance
  - cameraRaw.noiseLuminanceDetail
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
---

### 适用条件
- 高 ISO 夜景、弱光手持或长曝光（>5 秒热噪）照片，在 1:1 视图下暗部天空、阴影墙面与暗窗框显现明显蓝紫/红绿彩色杂斑与黑白灰度颗粒，需要在去噪与保真实纹理之间精准平衡时。

### 禁用与豁免
- 低 ISO 干净曝光、或即将大幅缩图（Downsampling）发布的照片：降采样本身极具抑噪效果，切忌在 1:1 下盲目强降噪导致缩图发软。
- **引擎能力边界声明**：PhotoCraft 的 `filter.cameraRaw` 仅开放 4 个降噪字段（`noiseColor`、`noiseColorDetail`、`noiseLuminance`、`noiseLuminanceDetail`），**无** ACR 的 `LuminanceContrast` 与 `ColorSmoothness` 滑杆，也无外部 AI 降噪插件，严禁引用或假定存在额外降噪参数。

### 观察证据
- 必须通过 `inspect_region` 在 **1:1 原分辨率**下同时抽检两类区域：① 大面积均匀暗部（夜空、暗墙），分别辨认**彩色杂斑（尤见蓝紫斑）**与**明度灰度砂粒**；② 含细小彩色边缘的暗景主体（远处霓虹细字、彩色标志、窗口结构），监控降噪引起的渗色与糊边。
- 牢记锐化与降噪联动铁律：高 `sharpenAmount` 或 `sharpenDetail` 会把暗部颗粒反卷积放大，必须在降噪同步评估。

### 推荐工具
- Smart Object 上 `filter.cameraRaw` 降噪与锐化联动组：`cameraRaw.noiseColor`、`noiseColorDetail`、`noiseLuminance`、`noiseLuminanceDetail`，协同 `cameraRaw.sharpenDetail`、`sharpenMasking`、`sharpenAmount`；以 `inspect_region` 与 `compare_last_edit` 逐轮验收。

### 操作顺序
1. **第一步——先温和清除彩色噪点（`noiseColor` + `noiseColorDetail`）**：彩噪在暗部最为刺眼，先将 `cameraRaw.noiseColor` 推至温和起点（通常 `20–30`，`noiseColorDetail` 保持约 `50`）消除蓝紫/红绿斑块。**严禁把 `noiseColor` 推得过高（如 >50）**，因为色度平滑过强会让远景细小霓虹、彩灯标牌褪色并向周围渗边；若细彩边略有发灰，适度抬高 `noiseColorDetail` 保彩边，若细边仍残彩点则微降之。
2. **第二步——先压低 `sharpenDetail`，再做最小够用亮度降噪**：在高噪夜景中，先将 `cameraRaw.sharpenDetail` 压低（如 `10–25`）并预备高 `sharpenMasking`，避免把随机颗粒当真细节锐化；随后以**“够用即止”的最小幅度**增加 `cameraRaw.noiseLuminance`（常规起点约 `20–30`，极端高 ISO 谨慎升至 `50–70`）。
3. **第三步——用 `noiseLuminanceDetail` 守住建筑/主体微结构**：当较高 `noiseLuminance` 开始抹平砖墙、栏杆或窗框纹理时，适度抬高 `cameraRaw.noiseLuminanceDetail`（如 `60–80`）救回真实边缘纹理（在缺少 `LuminanceContrast` 的约束下，此项与克制 `noiseLuminance` 尤为关键）。
4. **1:1 实时复检止损**：每轮调完均调用 `inspect_region` 核对暗空与建筑纹理，宁可保留极其轻微均匀的自然暗颗粒，也绝不把主体磨成蜡像塑料面。

### 风险与典型失败
- **先降明度不管彩噪**：暗部看似平滑，却布满扎眼的紫红/青蓝大块彩斑。
- **`noiseColor` 过猛**：细小彩色招牌与远处霓虹色彩被抽干、渗成灰脏晕块。
- **追求 1:1 绝对零噪**：`noiseLuminance` 拉满把暗部建筑、地面与皮肤彻底涂成塑料油画。
- **高噪点叠加高 `sharpenDetail`**：把随机颗粒锐成刺眼点彩砂纸。

### 验证与停止条件
- `inspect_region` 1:1 下蓝紫彩斑基本消失且细小彩色边缘未褪色渗边；明度噪点收敛为克制均匀微质感、主体建筑/人物有效轮廓完整未塑料化，`compare_last_edit` 净收益明确即停止。

### 来源定位（书名 / 版本 / 章节）
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 7.6 & 7.6.1 双噪点清除顺序（L4110–L4231）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 1 章（L565–L627）、第 3 章 *Detail Panel — Noise Reduction*（L1710–L1788）。

---

## 卡片 3：暗部补黑场防发灰 + 极细定 `seed` 颗粒破塑料感

---
id: subject.night.blackpoint-and-deterministic-grain.003
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - compare_last_edit
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - layer.newAdjustmentLayer.levels
  - cameraRaw.blacks
  - cameraRaw.grainAmount
  - cameraRaw.grainSize
  - cameraRaw.grainRoughness
  - cameraRaw.seed
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenMasking
---

### 适用条件
- 高 ISO 夜景完成双降噪后，出现两类常见收尾问题时使用：① 降噪后夜空与纯阴影仍略微发灰浮起、残留微弱暗噪；② 重度明度降噪导致平滑夜空或墙面出现“涂抹蜡像/塑料感”，需要恢复自然摄影微肌理。

### 禁用与豁免
- **大幅缩图交付时无需加颗粒**：最终输出大幅降采样会把极细颗粒完全抹掉，徒增计算与色阶扰动。
- **禁止靠暴力拉死 `blacks` 掩盖主体阴影里的噪点**：暗部补黑场只针对本就该沉黑的夜空与纯暗背阴，不可把需要保留层次的建筑暗部压成死黑。

### 观察证据
- 通过 `analyze_image` 核查暗端是否整体浮在灰区而缺乏立足黑点；
- 通过 `inspect_region` 1:1 观察降噪后的夜空与阴影墙面是否显出“过于干净却像油漆/塑料”的不自然平滑感，以及主体边缘是否因降噪略微发软。

### 推荐工具
- 暗部补黑场：`filter.cameraRaw` 的 `cameraRaw.blacks` 或独立 `layer.newAdjustmentLayer.levels`（轻收 `inBlack`）；
- 确定性极细颗粒破塑料感：`filter.cameraRaw` 的 `cameraRaw.grainAmount`、`grainSize`、`grainRoughness` + **显式锁定无符号 32 位整数 `cameraRaw.seed`**；
- 轮廓微锐化回补：`cameraRaw.sharpenAmount`（低幅）+ `cameraRaw.sharpenMasking`（高值）。

### 操作顺序
1. **暗部补黑场藏残噪、定夜色骨架**：噪点本质是暗部浮起的杂亮/彩斑；完成降噪后，适度负向收紧 `cameraRaw.blacks`（或用 `levels` 轻收黑场），让夜空与纯阴影沉实发黑而不发灰，残余暗部浮噪即可自然隐退。务必对照 `inspect_region` 确保不吞噬有效暗部结构。
2. **按需叠加极细低量颗粒破塑料感（必锁 `seed`）**：仅当重度降噪后平滑区域出现明显塑料涂抹感且交付大尺寸观看时，施加远小于原噪点团块的极细颗粒（参考起点：`grainAmount` 10–25、极小 `grainSize` 4–18、`grainRoughness` 50–65，切忌 `grainSize` 过大反向糊化细节），并**显式设定固定 `cameraRaw.seed`**（例如 `20261217`），确保后续 `layer.smartFilter.setParams` 微调或分支 A/B 对比时颗粒分布完全确定可复现，不会随机跳动干扰肉眼评估。
3. **高蒙版轻度回补轮廓锐化**：降噪会轻微软化边缘，最后仅以低强度 `cameraRaw.sharpenAmount` 配合高 `cameraRaw.sharpenMasking`（如 `65–85`）微补灯光建筑轮廓，确保沉黑夜空与暗墙零回噪。

### 风险与典型失败
- **黑场收过头吞掉主体暗细节**：夜空黑了，但建筑底座、人群衣物或暗巷纹理全部死黑糊死。
- **未锁定 `seed` 或 `grainSize` 过大**：每次微调参数颗粒位置随机跳变干扰质检，或粗大颗粒反向弄糊真实细节。
- **未拉高 `sharpenMasking` 就补锐化**：把刚刚压稳的夜空噪点重新全部锐化翻出。

### 验证与停止条件
- `inspect_document` 下夜景沉稳深邃不发灰；
- `inspect_region` 1:1 确认暗空与阴影纯净自然无塑料涂抹感、关键灯光轮廓紧实且夜空零回噪，`compare_last_edit` 净收益清晰即停止。

### 来源定位（书名 / 版本 / 章节）
- 《数码摄影后期高手之路》（李涛，第 2 版）：Ch 7.6.1 暗部补黑场隐藏残余噪点（L4110–L4231）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 3 章 *Effects Panel — Grain*（L2027–L2040）、第 4 章 *Backlit Subjects*（L3102–L3115），结合 PhotoCraft `cameraRaw.seed` 确定性参数规范。

---

## 卡片 4：霓虹 / 点光源过饱和色块防控与混合色温秩序

---
id: subject.night.neon-saturation-and-mixed-cast.004
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.temperature
  - cameraRaw.tint
  - cameraRaw.hslSat
  - cameraRaw.hslLum
  - cameraRaw.vibrance
  - layer.newAdjustmentLayer.colorBalance
  - layer.setProps
---

### 适用条件
- 城市街道、夜市、霓虹灯牌或混合室内外弱光夜景，同时存在暖钠灯、冷蓝天光、偏绿荧光灯与高纯度红/蓝/紫霓虹，容易在 RGB 8-bit 下出现霓虹溢色糊成无纹理色块或混合光源色温脏乱时。

### 禁用与豁免
- 严禁把所有混合夜景光源机械拉成单一“完美中性白平衡”（会扼杀暖灯冷夜的戏剧张力）。
- 严禁为追求“赛博绚丽”在夜景中暴力推高 `saturation` 或叠加陡峭曲线，导致红/蓝霓虹单通道瞬间触顶 255 丢失字迹与光晕层次。

### 观察证据
- 通过 `analyze_image` 检查红（R）或蓝（B）通道是否在 255 亮端出现单通道尖峰截断；
- 通过 `inspect_region` 1:1 放大观察霓虹灯管、彩色灯箱与被彩光映照的墙面/路面，判断是否已糊成毫无渐变纹理的死艳荧光块。

### 推荐工具
- `filter.cameraRaw`：`cameraRaw.temperature`、`tint`（确立整体主色温基准）、`cameraRaw.hslSat` 与 `hslLum`（定向收敛过艳霓虹色段）、克制 `cameraRaw.vibrance`；
- 分明度冷暖梳理：`layer.newAdjustmentLayer.colorBalance`（务必 `preserveLuminosity: true`）+ `layer.setProps`。

### 操作顺序
1. **确立主次冷暖秩序而非强求全图绝对中性**：用 `temperature` 与 `tint` 消除令人不适的病态荧光绿/脏紫底色，保留“深蓝冷夜空 ↔ 暖黄街灯”的真实氛围对比。
2. **定向约束霓虹单通道溢色**：若 1:1 发现红色、蓝色或品红霓虹牌糊成死艳色块，适度降低对应色段的 `cameraRaw.hslSat`（并视情况微调该色段 `hslLum` 留出灯管周边亮阶过渡），切忌继续叠加全局饱和度。
3. **分明度微梳理混合光**：若暗部偏脏绿或高光过黄，可用 `layer.newAdjustmentLayer.colorBalance`（`preserveLuminosity: true`）分别在 `shadows` 与 `highlights` 轻幅校准，并调低 `opacity` 保持真实现场感。

### 风险与典型失败
- **RGB 8-bit 单通道溢色糊死**：霓虹招牌文字与灯管轮廓变成无层次红块或蓝块，且边缘泛出廉价荧光色晕。
- **过度去暖或过度橙青化**：夜景街灯失去真实质感，或暗部夜空被强行染成浑浊蓝绿。

### 验证与停止条件
- `analyze_image` 确认非灯芯彩色灯牌区域无新增单通道大面积截断；
- `inspect_region` 1:1 下霓虹文字与灯光光晕渐变自然清晰、冷暖光源层次可信即停止。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，2012 年第 1 版）：第 6 章色彩克制与冷暖和谐；
- *Photoshop LAB Color*（Dan Margulis，2006）：Chapter 2 RGB 色域-明度耦合与高饱和通道截断原理（L546–L699）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 3 章 HSL 精准控色与白平衡审美表达。
