# Camera Raw 智能滤镜全量能力与美学决策参考（49 字段）

> 适用版本：PhotoCraft CLI `0.10.0`（RGB 8-bit 管线）｜核心入口：`layer.smartObjects.convertToSmartObject` → `filter.cameraRaw` → `layer.smartFilter.setParams`  
> 融合来源：Jeff Schewe（《RAW格式数码照片处理专业技法》第2版）、Martin Evening（*Adobe Photoshop CS4 for Photographers*）、Katrin Eismann（*Addendum to Photoshop Restoration & Retouching* 第2版）、Dan Margulis（《Photoshop 修色圣典》第5版）

---

## 一、RGB 8-bit / sRGB 硬红线（动任何 Camera Raw 滑杆前必读）

1. **导入即量化为 sRGB 8-bit PNG**：源码 `interchange.py` 明确以 `rawpy` 按固定 `camera` 或 `daylight` 白平衡解马赛克，并立即量化为 **sRGB 8-bit PNG** 再送入编辑器。进入编辑器后的 `filter.cameraRaw` 只是作用在 **8-bit 非线性 sRGB 像素**上的智能滤镜，**不是** 12/14-bit 传感器线性 RAW 解码器。
2. **严禁假设传感器级无损高光找回**：当 `analyze_image` 与 1:1 `inspect_region` 显示高光区三通道均已截断至 `255` 时，传感器头顶余量在入编辑器前已永久丢失；猛拉负 `cameraRaw.highlights` 或 `cameraRaw.exposure` 只会把死白压成缺乏纹理的脏灰斑。
3. **严禁假设无损 Kelvin 色温重算**：`cameraRaw.temperature` 与 `cameraRaw.tint`（`-100..100`）属于已施加 sRGB 伽马后的像素级相对偏移；大幅偏推会快速压缩单通道动态范围，并在天空、皮肤等平滑渐变处触发 8-bit 色带。
4. **参数同名 ≠ 与 Adobe 算法响应完全等价（附实测校准结论）**：49 个公开字段已在 `test_camera_raw.py` 中对灰阶/8 色块/高频边缘/彩噪靶标完成真实引擎校准，须特别注意以下实测特性：
   - **`dehaze` 灵敏度极高且猛压中灰**：实测 `dehaze: +60` 会把中灰 `128` 压暗 `-65` 级（超 1 档曝光）并在邻域扩散，实际修图务必以 `+5..+15` 极小步试探；
   - **`shadows` 属于空间局部算子**：不仅提亮暗部，还对中灰有更强联动且带轻度邻域扩散，过猛易在明暗交界产生光晕；`highlights` 则严格聚焦高光；`whites` 对中灰提亮联动较强；
   - **`texture` vs `clarity`**：`texture` 精准增强高频纹理且在平滑区零扰动；`clarity` 影响中频并波及平滑过渡带；
   - **`vibrance` 实测优于 `saturation` 保护肤色与高饱和红**；HSL 8 色段严格按 `[红, 橙, 黄, 绿, 浅绿/Aqua, 蓝, 紫, 洋红]` 顺序且 `Aqua↔Blue`、`Red↔Magenta↔Purple` 存在自然羽化重叠；
   - **`vignetteHighlights` 实测在 `colorPriority` 与 `highlightPriority` 下均显著保护角落亮部**（`hl=80` 比 `hl=0` 少压暗 78 级），而在 `paintOverlay` 下不生效；
   - **`noiseColor` 抑彩噪极强（约 -85%）但大半径会向邻近中性灰边界轻微渗色**，须配合 `noiseColorDetail` 节制使用；`grain` 同 `seed` 严格像素级可复现。
5. **嵌套组完整替换与滤镜蒙版盲区**：调用 `layer.smartFilter.setParams` 更新 `pointCurve*`、`hsl*`、`grade*` 等嵌套组时，必须提供该组的完整结构（如 `grade*` 须含 `hue`/`sat`/`lum` 全部三键，`hsl*` 须为 8 元素数组）；另据引擎实测，`inspect_effective_filter_mask` 渲染智能滤镜蒙版时生效 `density` 但**忽略 `feather`**，需要柔和渐变局部滤镜时请改用独立复制智能对象 + 图层像素蒙版。

---

## 二、智能滤镜生命周期与 49 字段分组速查选型表

### 2.1 智能对象与智能滤镜控制命令（7 条）

| 命令 ID | 参数约束 | 何时用 | 何时不用 | 参数与操作风险 |
|---|---|---|---|---|
| `layer.smartObjects.convertToSmartObject` | 无参数；仅限像素层且无活动选区 | 挂载 `filter.cameraRaw` 或 `filter.blur.gaussianBlur` 前构建非破坏基底 | 存在活动选区时、或仍需直接在该层使用画笔/修复工具时 | 转换后不可直接涂抹/修复，污点清理应在转换前完成或在上方新建空白层跨层取样 |
| `filter.cameraRaw` | 仅智能对象；至少传 1 个合法字段 | 首次为智能对象建立全局基础影调、曲线、HSL、分级、降噪或锐化 | 已有同类 Camera Raw 槽位仅需微调时（应改用 `setParams`） | 盲目叠加多个全局 Camera Raw 槽位会放大 8-bit 舍入误差并引发反差失控 |
| `layer.smartFilter.setParams` | `index` + Camera Raw 参数（或高斯半径） | 在原滤镜槽位无损迭代微调参数、回调过修幅度 | 局部仅传 `grade*` 单个子键或不足 8 项的 `hsl*` | 嵌套组按完整组替换，不完整参数会被直接拒绝 |
| `layer.smartFilter.setVisible` | `index` + `visible: bool` | 快速开关某滤镜槽位做前后 A/B 归因，排查光晕/色偏来源 | 代替正式删除或作为唯一对比手段 | 忘记恢复可见性会导致最终导出漏掉关键调整 |
| `layer.smartFilter.move` | `index` 与 `to`（0 基且不等） | 调整智能对象上多滤镜执行次序（如锐化与柔化/多槽滤镜重排） | 仅有一个滤镜槽位时 | 滤镜重排会改变像素流水线因果顺序，移动后须 1:1 复核 |
| `layer.smartFilter.disableFilterMask` | `enabled: bool`（显式布尔） | 临时对比带/不带智能滤镜蒙版的生效范围 | 智能对象本无滤镜蒙版时 | 切换后须结合 `inspect_effective_filter_mask` 核验（注意其忽略 `feather`） |
| `layer.smartFilter.deleteFilterMask` | 无参数（支持撤销） | 放弃硬边智能滤镜蒙版、改用全层生效或图层像素蒙版方案时 | 仅需临时关闭观察时（应先用 `disableFilterMask`） | 删除即移除整张滤镜蒙版，须确认无需保留蒙版内容 |

### 2.2 Camera Raw 49 字段分组选型矩阵

| 分组 | 字段 ID 与合法范围 | 何时用 | 何时不用 | 核心参数风险 |
|---|---|---|---|---|
| **1. 白平衡与基础影调（8）** | `cameraRaw.temperature` (`-100..100`)、`cameraRaw.tint` (`-100..100`)、`cameraRaw.exposure` (`-5..5`)、`cameraRaw.contrast` (`-100..100`)、`cameraRaw.highlights` (`-100..100`)、`cameraRaw.shadows` (`-100..100`)、`cameraRaw.whites` (`-100..100`)、`cameraRaw.blacks` (`-100..100`) | 建立全图冷暖基线、主曝光落点、宏观反差骨架与非对称亮暗端点收束 | 源图已死白（255）想无损找回细节，或混合光源仅局部偏色 | 8-bit 大幅推拉 `temperature`/`tint` 引发单通道剪切与色带；猛拉 `shadows` 爆暗部噪点与假 HDR 灰平；强 `contrast` 联动推爆饱和度 |
| **2. 局部反差与饱和（5）** | `cameraRaw.texture` (`-100..100`)、`cameraRaw.clarity` (`-100..100`)、`cameraRaw.dehaze` (`-100..100`)、`cameraRaw.vibrance` (`-100..100`)、`cameraRaw.saturation` (`-100..100`) | 温和清除多余灰霾（`dehaze`）、塑造中频立体感（`clarity`）或高频表面质感（`texture`）、优先用 `vibrance` 非线性提振低饱和区 | 晨雾/空气透视保护场景强拉 `dehaze`；人像皮肤强加正 `clarity`；精细 HSL 分色前强推 `vibrance`/`saturation` | 同类反差（`contrast`+曲线+`clarity`+`dehaze`）连叠致伪 HDR 黑边脏晕；`dehaze` 同步压暗全图并拉高蓝青饱和；线性 `saturation` 极易令红花/蓝天单通道顶爆 |
| **3. 参数与点曲线（9）** | `cameraRaw.curveHighlights`、`cameraRaw.curveLights`、`cameraRaw.curveDarks`、`cameraRaw.curveShadows`（各 `-100..100`）；`cameraRaw.curveSplits`（3 个严格递增数 `5..95`）；`cameraRaw.pointCurve`、`cameraRaw.pointCurveRed`、`cameraRaw.pointCurveGreen`、`cameraRaw.pointCurveBlue`（`[]` 或 `2..19` 对递增 `[x,y]` `0..255`） | Basic 影调定型后做四段精细微调，或对特定子区间斜率、交叉亮度色偏做锚点锁定塑形 | 跳过 Basic 直接硬拉大光比；需要带局部蒙版分层调色时（改用 `layer.newAdjustmentLayer.curves`） | 参数曲线与点曲线叠加生效；点曲线不放锁定锚点会因样条插值拱起相邻区；8-bit 过陡斜率立即撕裂色带 |
| **4. 八色 HSL（3）** | `cameraRaw.hslHue`、`cameraRaw.hslSat`、`cameraRaw.hslLum`（各为 8 项数组 `-100..100`，固定顺序：`[红, 橙, 黄, 绿, 浅绿/Aqua, 蓝, 紫, 洋红]`） | 压暗天空蓝/浅绿、纠正发黄草地（黄+绿联动）、微调肤色（橙+红）、消除蓝天紫外紫边、降单色明度救高饱和花瓣纹理 | 同一色相在前景与背景需相反处理时（改用带羽化蒙版的独立调整层） | 相邻色段差值过大（如蓝 `-80`、浅绿 `+40`）在天空与山脊交界扯出 8-bit 色阶断层与彩噪 |
| **5. 四轮色彩分级（6）** | `cameraRaw.gradeShadows`、`cameraRaw.gradeMidtones`、`cameraRaw.gradeHighlights`、`cameraRaw.gradeGlobal`（完整 `{hue 0..360, sat 0..100, lum -100..100}`）；`cameraRaw.gradeBalance` (`-100..100`)、`cameraRaw.gradeBlending` (`0..100`) | 营造克制“暖高光+冷阴影”光氛、电影感冷暖层次、或为黑白/胶片图统一单色调（`gradeGlobal`） | 替代基础白平衡纠偏，或严格纪实色准要求下人为染色 | 高 `sat` 在 8-bit 暗部渐变引发色带与脏斑；忽略 `gradeBalance` 使暖高光渗脏暗部；`setParams` 漏传任一键会报错 |
| **6. 细节锐化与降噪（8）** | `cameraRaw.sharpenAmount` (`0..150`)、`cameraRaw.sharpenRadius` (`0.5..3`)、`cameraRaw.sharpenDetail` (`0..100`)、`cameraRaw.sharpenMasking` (`0..100`)；`cameraRaw.noiseLuminance`、`cameraRaw.noiseLuminanceDetail`、`cameraRaw.noiseColor`、`cameraRaw.noiseColorDetail`（各 `0..100`） | 降噪先于锐化压制彩噪与颗粒；按边缘频率施克制捕获锐化，并用 `sharpenMasking` 护皮肤/天空 | 缩略图倍率盲调；在已机内过锐化图上二次强锐；用锐化救严重脱焦 | 高 `sharpenDetail` 与大半径制造白黑硬晕与脆噪；高 `noiseLuminance` 抹出蜡像塑料感；高 `noiseColor` 导致精细蓝边渗色 |
| **7. 颗粒与暗角（10）** | `cameraRaw.grainAmount`、`cameraRaw.grainSize`、`cameraRaw.grainRoughness`（各 `0..100`）；`cameraRaw.seed`（`uint32` `0..4294967295`）；`cameraRaw.vignetteAmount` (`-100..100`)、`cameraRaw.vignetteMidpoint` (`0..100`)、`cameraRaw.vignetteRoundness` (`-100..100`)、`cameraRaw.vignetteFeather` (`0..100`)、`cameraRaw.vignetteHighlights` (`0..100`)、`cameraRaw.vignetteStyle` (`highlightPriority`\|`colorPriority`\|`paintOverlay`) | 裁切定型后轻微压暗四角聚光（首选 `colorPriority` + 高 `vignetteFeather`）；或重度降噪后加极微颗粒恢复大图有机质感并用 `seed` 复现 | 裁切前做死暗角；偏心主体套居中暗角；大幅缩图或高噪原图叠加颗粒 | `paintOverlay` 罩黑致边角云雪发灰脏；低 `vignetteFeather` 出人工黑圈；`grainSize` 过大（>25）令画面发虚糊边 |

---

## 三、标准化决策卡（11 张）

## 卡片 1：RGB 8-bit / sRGB 管线红线与 16-bit 不可逆边界

---
id: cameraraw.rgb8-sensor-limit.001
support: Unsupported
capability_refs:
  - analyze_image
  - inspect_document
  - inspect_region
  - create_checkpoint
  - restore_checkpoint
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.exposure
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.whites
  - cameraRaw.temperature
  - cameraRaw.tint
---
### 适用条件
- 准备对任何导入 PhotoCraft 的图像（含经 `interchange.py` 由 `.cr3`/`.cr2`/`.nef`/`.arw`/`.dng` 解码入场的文档）调用 `filter.cameraRaw` 找回高光、大幅提亮暗部或校正严重色偏前。
- 用户请求“开启 16-bit 编辑模式”“保留 RAW 线性宽容度精修”，或面对高调画面、柔光肤色渐变、大面积雾景/晴空等窄色阶高危场景时。

### 禁用与豁免
- **硬性底层边界，任何模式（Mode A/B/C）不可豁免**：PhotoCraft 固定运行在 **RGB 8-bit**，无 16-bit 编辑模式与传感器线性 RAW 通道。
- 严禁宣称负 `cameraRaw.highlights`/`exposure` 可从已截断至 `255` 的纯白高光中无损找回细节，严禁宣称 `cameraRaw.temperature`/`tint` 等价于无损 Kelvin 白平衡重算，也严禁向用户建议“把已有 8-bit 文件转 16-bit 来提升画质”。
- 若亮部三通道尚未触顶截断（仍存可见阶调梯度），允许在 8-bit 容差内做温和压缩。

### 观察证据
- 调用 `analyze_image` 检视 R/G/B 通道在 `0` 与 `255` 处的剪切占比，以及高调/柔光图有效像素所占编码宽度（例如高调人像仅占 170–245 不足 80 级时色带风险极高）。
- 调用 `inspect_region` 1:1 观察疑似死白云层、雪地、极暗阴影与平滑渐变面，辨别“尚有纹理的过亮区”与“三通道全 255 的平整死白块”。

### 推荐工具
- 边界诊断：`analyze_image`、`inspect_document`、`inspect_region`。
- 止损护栏：`create_checkpoint`、`restore_checkpoint`。
- 受控前段整理：仅在确认尚存有效阶调时，通过 `layer.smartObjects.convertToSmartObject` + `filter.cameraRaw`（`cameraRaw.exposure`、`highlights`、`shadows`、`whites`、`temperature`、`tint`）及 `layer.smartFilter.setParams` 单槽小步收敛。

### 操作顺序
1. 若用户明确要求 16-bit 编辑或极端动态范围 RAW 抢救，第一时间如实说明 PhotoCraft 为 sRGB 8-bit 管线，建议先在外部 16-bit RAW 处理器定型基础影调后再导入。
2. 对已入场图像先建 `create_checkpoint`，结合 `analyze_image` 与 1:1 `inspect_region` 划定可调余量。
3. 对已三通道全 255 的硬死白高光，放弃强压 `highlights`/`whites`（避免压成脏灰片），转而温和保护邻近未裁切过渡带。
4. 提亮阴影与调色温坚持“少层、小步、单槽一次收敛”，不在 8-bit 上反复先压暗再提亮；所有参数变化均以实际像素证据而非 Adobe 经验数字裁决。

### 风险与典型失败
- **死白压灰污斑**：对已截断的纯白天空猛拉 `highlights: -100`，只得到一片死灰硬边脏斑。
- **窄色阶撕裂与暗部爆噪**：8-bit 暗部与高调区可用灰阶本就稀缺，大幅拉升 `shadows` 或狂扭 `temperature` 立刻引发明度阶梯色带与彩色杂斑。

### 验证与停止条件
- 如触及 16-bit/传感器恢复需求，已清晰告知引擎边界；实际调参后 `inspect_region` 1:1 确认渐变平滑、无死白发灰与色带断层，一旦出现画质退化立即 `restore_checkpoint` 或缩减幅度停止。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（*The Digital Negative*，Jeff Schewe，Peachpit Press 2016 第 2 版），Ch 1《Linear Capture / Bit Depth / Raw Versus JPEG》（L382–L430, L705–L769）、Ch 2（L1115–L1140）、Ch 5（L4480–L4516）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Ch 3（L2702–L2733, L3313–L3328）、Ch 5（L4671–L4793）；
- *Addendum to Photoshop Restoration & Retouching*（Katrin Eismann，2003 第 2 版），"Working in 16-bit"（L403–L418）；并严格对齐仓库 `interchange.py`。

---

## 卡片 2：智能对象封装、单槽回改与智能滤镜栈/蒙版管理

---
id: cameraraw.smart-filter-lifecycle.002
support: Native
capability_refs:
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - layer.smartFilter.setVisible
  - layer.smartFilter.move
  - layer.smartFilter.disableFilterMask
  - layer.smartFilter.deleteFilterMask
  - inspect_document
  - inspect_effective_filter_mask
  - inspect_region
---
### 适用条件
- 需要在 PhotoCraft 中挂载 `filter.cameraRaw`（或与 `filter.blur.gaussianBlur` 组合）并全程保持参数、开关与执行次序可逆时。
- 需要排查智能滤镜顺序错误、验证某滤镜槽位是否引入光晕/偏色，或处理已有智能滤镜蒙版的边界问题时。

### 禁用与豁免
- **存在活动选区时不可直接转智能对象**：`layer.smartObjects.convertToSmartObject` 仅接受无选区的像素层。
- **不可在智能对象上直接做画笔/修复涂抹**：污点修复（`paint.spotHealing`/`healingBrush`/`cloneStamp`）必须在转智能对象之前完成，或在智能对象上方新建空白像素层跨层取样执行。
- 严禁通过“复制两个智能对象跑不同 `filter.cameraRaw`”来妄图模拟真 RAW 双重曝光找回已截断 12-bit 高光。

### 观察证据
- 调用 `inspect_document` 检查图层类型（是否为 Smart Object）、滤镜槽位索引 `index`、可见状态及是否存在智能滤镜蒙版。
- 若存在智能滤镜蒙版，调用 `inspect_effective_filter_mask` 核验其真实 8-bit 生效覆盖，并结合 1:1 `inspect_region` 检查滤镜边缘是否因蒙版无羽化而发硬。

### 推荐工具
- 封装与调参：`layer.smartObjects.convertToSmartObject`、`filter.cameraRaw`、`layer.smartFilter.setParams`。
- 栈序与归因：`layer.smartFilter.setVisible`、`layer.smartFilter.move`。
- 滤镜蒙版治理：`layer.smartFilter.disableFilterMask`、`layer.smartFilter.deleteFilterMask`、`inspect_effective_filter_mask`。

### 操作顺序
1. 确认几何构图与基础污点清理已完成、且当前无活动选区，再调用 `layer.smartObjects.convertToSmartObject`。
2. 挂载单个核心 `filter.cameraRaw` 槽位完成全局基础整理；后续任何全局参数修正**一律使用 `layer.smartFilter.setParams` 回改该槽位**，严禁堆叠多个互相抵消的全局 Camera Raw 槽位（注意修改 `pointCurve*`、`hsl*`、`grade*` 时必须传入该组的完整结构）。
3. 当同一智能对象挂有多个滤镜（如 Camera Raw 与高斯模糊或分阶段 Camera Raw）需调整因果顺序时，用 `layer.smartFilter.move` 显式重排 `index → to`，并用 `layer.smartFilter.setVisible` 逐槽开关定位伪影归因。
4. 若文档带有智能滤镜蒙版：先用 `layer.smartFilter.disableFilterMask` 对比蒙版效用；由于当前引擎渲染滤镜蒙版时**忽略 `feather` 标志**，一旦需要柔和渐变过渡，直接用 `layer.smartFilter.deleteFilterMask` 移除硬边滤镜蒙版，改用独立复制智能对象 + 可羽化的图层像素蒙版实现。

### 风险与典型失败
- **多层全局 Camera Raw 叠罗汉**：前后槽位重复拉伸曝光与反差，严重放大 8-bit 量化断层。
- **误以为滤镜蒙版支持羽化**：在局部滤镜上期待羽化平滑过渡，实际渲染出突兀硬切接缝。

### 验证与停止条件
- `inspect_document` 显示智能滤镜栈结构精简无冗余；`inspect_region` 1:1 确认无硬边蒙版接缝与异常伪影即停止。

### 来源定位（书名 / 版本 / 章节）
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Smart Objects & Smart Filters（对齐 `evening.layers.smart-object-filters.012`）与 Ch 3（L3288–L3362）；
- *Addendum to Photoshop Restoration & Retouching*（Katrin Eismann，2003 第 2 版），"Improved Camera RAW"（L305–L396）；并核对 `capability-index.json` 智能滤镜约束。

---

## 卡片 3：白平衡先行与基础影调六滑杆交互顺序

---
id: cameraraw.basic-tone-order.003
support: Native
capability_refs:
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - analyze_image
  - inspect_document
  - cameraRaw.temperature
  - cameraRaw.tint
  - cameraRaw.exposure
  - cameraRaw.contrast
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.whites
  - cameraRaw.blacks
---
### 适用条件
- Mode C 综合后期起步阶段，在 `filter.cameraRaw` 中建立彩色或黑白照片的全局白平衡、整体亮度、宏观反差骨架与亮暗端点基线。
- 尤其适用于同时存在色偏、整体欠/过曝、平光发闷或大光比失衡的底图。

### 禁用与豁免
- Mode B 精确机械指令严禁触发本流程。
- 若原图白平衡、曝光与端点已符合预视觉化意图卡，跳过对应滑杆，严禁为了“走完流程”而强行全套拉动。
- **跨书顺序冲突裁决**：常规先定白平衡再定影调；但若原片极度欠曝以致肉眼无法分辨色偏，允许先用 `cameraRaw.exposure` 粗略提亮看清色彩，再回校白平衡，随后按现代顺序微调其余影调（优先采用 Schewe PV2012 的 `exposure → contrast → highlights/shadows → whites/blacks` 顺序，优于旧版先锁端点再调中灰的做法）。

### 观察证据
- `inspect_document` 识别全局色偏倾向、主体中间调明暗及光比类型（平光低反差 vs 正午/逆光大光比），寻找画面中未裁切的浅灰参照物（非纯白高光）。
- `analyze_image` 检视三通道直方图重心、首尾空隙与 0/255 裁切占比。

### 推荐工具
- `filter.cameraRaw` 及其单槽更新 `layer.smartFilter.setParams`，依序协同 `cameraRaw.temperature`、`cameraRaw.tint`、`cameraRaw.exposure`、`cameraRaw.contrast`、`cameraRaw.highlights`、`cameraRaw.shadows`、`cameraRaw.whites`、`cameraRaw.blacks`。

### 操作顺序
1. **白平衡定基调（`temperature` / `tint`）**：消除明显不当色偏，同时保留意图卡规定的环境光氛围；白平衡会直接牵动通道裁切与主观亮度，故通常先行。
2. **整体曝光定中灰（`exposure`）**：以核心主体的中间调为锚点设定总体亮度，8-bit 下严控小幅度。
3. **宏观反差定骨架（`contrast`）**：平光闷图适度增 `contrast` 展开 1/4 与 3/4 调；大光比硬光先**降 `contrast`** 压缩硬反差，不可跳过此步直接硬拽后续滑杆。
4. **非对称亮暗细分（`highlights` / `shadows`）**：用负 `highlights` 温和收束未截断亮部 1/4 调，用正 `shadows` 适度展开过暗 3/4 调（严防提灰压平立体感）；低反差画面亦可反配正 `highlights` + 负 `shadows`。
5. **极值端点收口（`whites` / `blacks`）**：前四项基本到位后再微调端点——如强提 `shadows` 后略压负 `blacks` 恢复骨感，压 `highlights` 后微提正 `whites` 找回肩部通透。
6. **耦合回调收敛**：上述参数互相联动，经 `layer.smartFilter.setParams` 小步微调收敛，避免一步拉满。

### 风险与典型失败
- **先锁 `whites`/`blacks` 再动中灰**：前后影调映射互相掣肘，造成反复拉扯与阶调挤压。
- **过度拉升 `shadows` 致假 HDR 平面化**：破坏明暗主次，暗部浮灰发平并暴露 8-bit 颗粒噪点。

### 验证与停止条件
- `inspect_document` 确认主体中灰准确立住、冷暖符合意图卡，`analyze_image` 确认无意外新增大面积通道裁切，即结束基础影调阶段转入曲线或局部精修。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（*The Digital Negative*，Jeff Schewe，2016 第 2 版），Ch 3《Basic Panel — Tone》（L1353, L1431–L1476）、Ch 4《Tone Mapping》（L2868–L3142）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009），Ch 3《Basic panel controls / Suggested order》（L3288–L3362, L3459–L3485）；
- *Addendum to Photoshop Restoration & Retouching*（Katrin Eismann，2003 第 2 版），"Basic settings"（L305–L360）。

---

## 卡片 4：漫反射与镜面端点判定及非破坏性阴影/高光恢复控晕

---
id: cameraraw.endpoint-clipping-and-local-recovery.004
support: Approximate
capability_refs:
  - layer.duplicate
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.exposure
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.whites
  - cameraRaw.blacks
  - cameraRaw.contrast
  - select.colorRange
  - layer.layerMask.revealAll
  - layer.layerMask.revealSelection
  - layer.setProps
  - layer.newAdjustmentLayer.hueSaturation
  - analyze_image
  - inspect_document
  - inspect_region
  - inspect_effective_mask
---
### 适用条件
- 设定高光白场与暗部黑场时，需要区分“必须保留细节的漫反射纹理高光”与“允许自然溢出的镜面高光”，以及是否允许非关键深背景沉黑。
- 逆光剪影主体过暗或强光比局部亮部冲淡，需要对阴影/高光做**局部**非破坏恢复且严防亮/暗光晕（Halo）与脏色时。

### 禁用与豁免
- 雾景、高调人像、暗调夜景与刻意褪色胶片风豁免“直方图撑满 0–255”；严禁为了暗部全亮而抹平剪影与空间立体感。
- **近似偏差声明（`Approximate`）**：PhotoCraft 无 Photoshop 独立的 `Shadow/Highlight`（缺少显式 `Tonal Width`、`Radius` 与内置局部 `Color Correction`）；本卡以 `layer.duplicate` + 智能对象 `filter.cameraRaw`（`shadows`/`highlights`/`contrast`）+ 羽化选区蒙版 + 不透明度 + 独立 `hueSaturation` 调整层近似实现。

### 观察证据
- `analyze_image` 检查 `0`/`255` 裁切比例；`inspect_region` 1:1 审视亮部纹理区（雪面、白纱、皮肤高光）与强明暗交界线（逆光发际、山脊、建筑屋檐），辨别镜面高光与漫反射高光，并排查恢复后是否生出白/黑宽晕或暗部脏色斑。

### 推荐工具
- 端点控制：`filter.cameraRaw`（`exposure`、`highlights`、`whites`、`blacks`、`shadows`）。
- 局部非破坏封装：`layer.duplicate` + `layer.smartObjects.convertToSmartObject` + `filter.cameraRaw` + `select.colorRange` / `layer.layerMask.revealSelection` / `layer.layerMask.revealAll` + `layer.setProps`（不透明度），辅以 `layer.newAdjustmentLayer.hueSaturation` 修正暗部提亮后露出的脏色。

### 操作顺序
1. **区分两类亮区定白场**：对雪峰、婚纱、亮云等携带纹理的漫反射亮部，用 `highlights`/`whites` 保住可分辨阶调；对金属、灯芯、水面眩光等镜面反光，允许其自然贴近 `255`，勿为保无意义反光拖闷全图。
2. **依氛围定黑场**：需扎实纵深或隐藏暗部杂讯时，允许非关键深背景沉近 `0`，无须套用旧印刷习惯强把黑场统一抬灰。
3. **局部非破坏恢复阴影/高光**：若全局 `shadows`/`highlights` 会伤及背景反差，复制工作层转智能对象，仅对该层施加小幅 `shadows`/`highlights`（必要时微补 `contrast` 防发平），并用 `select.colorRange` 或手绘蒙版限定目标主体，经 `inspect_effective_mask` 核验覆盖。
4. **控晕与暗部色偏收口**：立刻 1:1 `inspect_region` 检查强明暗交界；若现光晕，先用 `layer.smartFilter.setParams` 回降幅度再调低图层 `opacity`；若被提亮的暗部冒出刺眼脏色或青蓝杂斑，叠加独立 `hueSaturation`（可配合蒙版）温和压收。

### 风险与典型失败
- **强明暗边界出现廉价 HDR 光晕**：`shadows`/`highlights` 推幅过大，在人物肩颈、山脊或屋檐外圈出明显亮/暗晕带。
- **保守不裁镜面高光致整图发闷**：为救几颗灯泡反光把全图压暗，丧失通透感。
- **暗部提亮爆出脏色与噪点**：原阴影中低信噪比色偏与颗粒一并被放大。

### 验证与停止条件
- `inspect_region` 1:1 确认漫反射亮部纹理清晰、强明暗交界无明显光晕、提亮暗部无脏色斑且黑位有根基，`inspect_document` 主体与背景分离清晰即停止。

### 来源定位（书名 / 版本 / 章节）
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009），Ch 3《Preserving the highlight detail / When to clip / Hiding shadow noise》（L3363–L3413）；
- *Addendum to Photoshop Restoration & Retouching*（Katrin Eismann，2003 第 2 版），"Shadow/Highlight"（L419–L464）。

---

## 卡片 5：参数四段曲线、分割点与点曲线（含分通道）协同分工

---
id: cameraraw.parametric-vs-point-curve.005
support: Native
capability_refs:
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - layer.newAdjustmentLayer.curves
  - analyze_image
  - inspect_document
  - inspect_region
  - cameraRaw.curveHighlights
  - cameraRaw.curveLights
  - cameraRaw.curveDarks
  - cameraRaw.curveShadows
  - cameraRaw.curveSplits
  - cameraRaw.pointCurve
  - cameraRaw.pointCurveRed
  - cameraRaw.pointCurveGreen
  - cameraRaw.pointCurveBlue
---
### 适用条件
- Basic 面板基础影调已成立，但仍需针对特定亮暗子区间（如压黑后轻保 3/4 调、或在不改整体曝光下强化 1/4 调质感）做精细斜率塑形，或需在 Smart Object 内直接修正随亮度变化的交叉色偏时。

### 禁用与豁免
- **禁止跳过 Basic 面板直接全靠曲线硬拉大光比或严重欠曝**：Basic 影调滑杆具备自适应影调映射，而曲线仅执行固定灰阶映射，二者互补而非替代。
- 若 Basic 面板已完全满足反差与影调分离目标，豁免进入曲线面板（防同类反差叠加）。
- 若需要针对局部区域加像素/矢量蒙版，优先改用独立的 `layer.newAdjustmentLayer.curves`。

### 观察证据
- `inspect_document` 识别 Basic 调后残余的局部阶调问题（如亮部略平、暗部发闷、高光与阴影偏色方向不同）。
- `analyze_image` 定位目标像素落在 0–255 的具体区间及 R/G/B 三通道在亮/暗端的错位。

### 推荐工具
- 四段宏观微调：`cameraRaw.curveHighlights`、`cameraRaw.curveLights`、`cameraRaw.curveDarks`、`cameraRaw.curveShadows` 配三界限点 `cameraRaw.curveSplits`（严格递增 `5..95`）。
- 逐点与分通道精控：`cameraRaw.pointCurve`、`cameraRaw.pointCurveRed`、`cameraRaw.pointCurveGreen`、`cameraRaw.pointCurveBlue`（`[]` 或 `2..19` 对递增 `[x,y]` `0..255`）。

### 操作顺序
1. **Basic 先行、曲线精修**：确保基础曝光与端点稳定后再微调曲线。
2. **先用参数曲线做四段平滑塑形**：按需微调 `curveHighlights`/`curveLights`/`curveDarks`/`curveShadows`（切忌误把 `curveHighlights`/`curveShadows` 等同于具备自适应保护的 Basic `highlights`/`shadows`）；若默认区间边界未对准主体像素重心，调整 `curveSplits` 收窄或展宽四段范围。
3. **高精细度与交叉色偏转用点曲线并设阻挡锚点**：需要精细塑造肩部/趾部斜率用 `pointCurve`，需要修正随亮度变化的交叉偏色用 `pointCurveRed`/`Green`/`Blue`；由于平滑样条插值移动单点会拱起邻段，务必在无需变动的区间放置 1–2 个锁定锚点（如 `[128, 128]`），单条曲线控制点保持精简（一般 4–6 点）。
4. **控制叠加总量**：参数曲线与点曲线会叠加生效；严禁在 Basic 强 `contrast` 上再叠双层陡 S 曲线。

### 风险与典型失败
- **漏设锁定锚点导致全局跑偏**：在点曲线只拖一个点，连带把黑位抬灰或把中性段染偏。
- **8-bit 过陡斜率引发梳齿色带**：平滑天空或皮肤被强陡曲线拉出阶梯断层；分通道大拉绿通道还会连带改变局部明度。

### 验证与停止条件
- `inspect_document` 确认目标子区间层次展开且非目标区未被动漂移，`analyze_image` 与 1:1 `inspect_region` 确认无单通道硬切与色带即停。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（*The Digital Negative*，Jeff Schewe，2016 第 2 版），Ch 3《Tone Curve Panel》（L1495–L1553）、Ch 4（L3007, L3220–L3263, L3564–L3619）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009），Ch 3《Tone Curve panel》（L3565–L3580）。

---

## 卡片 6：去雾、清晰度与纹理的反差叠加克制与空气透视保护

---
id: cameraraw.presence-clarity-dehaze-restraint.006
support: Native
capability_refs:
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - inspect_document
  - inspect_region
  - compare_last_edit
  - cameraRaw.texture
  - cameraRaw.clarity
  - cameraRaw.dehaze
  - cameraRaw.contrast
  - cameraRaw.exposure
  - cameraRaw.temperature
  - cameraRaw.tint
---
### 适用条件
- 画面受灰霾或镜面眩光影响而发灰发闷，或岩石、建筑、织物等中/高频材质缺乏立体微反差，需要温和提升通透感时。
- 反差过硬的画面或粗硬皮肤局部需要轻微负向 `clarity` / 负向 `dehaze` 柔化硬过渡时。

### 禁用与豁免
- **雾景与空气透视红线**：意图卡声明保留清晨薄雾、山岚距离感或逆光柔光氛围时，**严禁把审美薄雾当作灰霾强拉正 `cameraRaw.dehaze`**。
- 人像特写面部禁用较强正 `cameraRaw.clarity`（放大毛孔皱纹、令皮肤油腻暗沉）。
- 严格执行现代校准第 3 条：`contrast`、曲线、`clarity`、`dehaze` 同向叠加超过两项时，必须立刻停下来做全图与 1:1 复核并回调总量。

### 观察证据
- `inspect_document` 区分“削弱主体可读性的灰霾”与“承载空间纵深的空气薄雾”。
- `inspect_region` 1:1 检视山脊/建筑/树冠轮廓、平滑蓝天与人像皮肤，捕捉暗黑宽晕（Halo）、颗粒炸起或伪 HDR 脏灰。

### 推荐工具
- `filter.cameraRaw` 存在感三参数：`cameraRaw.dehaze`、`cameraRaw.clarity`、`cameraRaw.texture`，配合基础 `cameraRaw.temperature`/`tint`/`exposure`/`contrast` 联动回调与 `compare_last_edit` 对照。

### 操作顺序
1. **白平衡先行于 `dehaze`**：先稳定 `temperature`/`tint`，因为色偏会改变去雾算法对大气散射色的估计。
2. **谨慎用 `dehaze` 并同步回补亮度与蓝饱和**：正 `dehaze` 在除雾的同时常压暗全图并拉高蓝/青饱和度与局部对比，调完后必须回调 `exposure`/`shadows`/`highlights`（必要时配 HSL 降蓝饱）维持平衡；反差过硬画面可试小幅负 `dehaze`（约 `-10..-25`）柔化。
3. **区分 `clarity`（中频大面反差）与 `texture`（高频微质感）**：`clarity` 影响宽半径中灰立体感，日常克制起步（约 `+5..+20`），柔化粗硬肌理可轻用负值；需要提振细密表面纹理同时少动大边缘光晕与整体明度时，优先小幅尝试 `cameraRaw.texture` 并 1:1 实测响应。
4. **控制叠加预算**：每上调一项局部反差，主动检查是否应回调前序 `contrast` 或曲线幅度。

### 风险与典型失败
- **伪 HDR 脏黑硬边**：`clarity` 与 `dehaze` 双高叠加，物体轮廓圈出粗黑脏边、云层变灰黑。
- **抹杀空间层次**：强行去雾把前景与远山黏成一片平硬高反差。

### 验证与停止条件
- `compare_last_edit` 与 1:1 `inspect_region` 确认高反差交界无宽黑/白晕、暗部未因去雾压死、远景空气纵深自然保留，画面刚呈现“擦净镜头般的克制通透”即停止。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（*The Digital Negative*，Jeff Schewe，2016 第 2 版），Ch 3《Presence / Dehaze》（L1477–L1488, L2041–L2080）、Ch 4（L2970–L2975, L3124–L3133, L3750–L3760）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009），Ch 3《Clarity / Negative clarity》（L3486–L3515）；并补充 PhotoCraft `cameraRaw.texture` 字段实测边界。

---

## 卡片 7：自然饱和度、八色 HSL 精修与四轮色彩分级防冲突

---
id: cameraraw.vibrance-hsl-and-color-grading.007
support: Native
capability_refs:
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - analyze_image
  - inspect_document
  - inspect_region
  - compare_last_edit
  - cameraRaw.vibrance
  - cameraRaw.saturation
  - cameraRaw.hslHue
  - cameraRaw.hslSat
  - cameraRaw.hslLum
  - cameraRaw.gradeShadows
  - cameraRaw.gradeMidtones
  - cameraRaw.gradeHighlights
  - cameraRaw.gradeGlobal
  - cameraRaw.gradeBalance
  - cameraRaw.gradeBlending
---
### 适用条件
- 影调与白平衡稳定后，在 `filter.cameraRaw` 内部完成全局色彩提振、八色相定向精修（天空、草木、肤色、高饱和花朵）或克制的四轮氛围分级时。

### 禁用与豁免
- **禁止“强 `vibrance`/`saturation` + 精细 HSL + 重度四轮分级”三层硬叠**：前置大幅拉高 `vibrance`/`saturation` 会挤压色彩间距，显著削弱后续 HSL 与色彩分级的精确度，并快速触发 8-bit 单通道溢色。
- 严格纪实或色准优先任务豁免四轮色彩分级；需彻底去色转黑白时，负 `vibrance` 无法归零去色（仅呈褪色感），须用 `saturation: -100` 或黑白专库方案。

### 观察证据
- `inspect_document` 识别真实物体跨色段构成（天然绿植多跨 **黄 + 绿**、天空跨 **浅绿 Aqua + 蓝**、肤色跨 **红 + 橙**）与画面高/暗调冷暖层次。
- `analyze_image` 核查红/蓝单通道是否临近 `255` 饱和剪切；`inspect_region` 1:1 观察花瓣、天空渐变与肤色有无色块塌陷或交界断层。

### 推荐工具
- 全局色彩：`cameraRaw.vibrance`（默认优先）、`cameraRaw.saturation`（仅极小幅全局统一增减）。
- 八色精修：`cameraRaw.hslHue`、`cameraRaw.hslSat`、`cameraRaw.hslLum`（8 项数组：`[红, 橙, 黄, 绿, 浅绿, 蓝, 紫, 洋红]`）。
- 四轮氛围分级：`cameraRaw.gradeShadows`、`cameraRaw.gradeMidtones`、`cameraRaw.gradeHighlights`、`cameraRaw.gradeGlobal`（完整 `{hue, sat, lum}`），配 `cameraRaw.gradeBalance` 与 `cameraRaw.gradeBlending`。

### 操作顺序
1. **全局增艳首选 `vibrance`**：非线性优先提振低饱和区、相对保护肤色与已高饱和通道；若计划深度使用 HSL 分色，保持 `vibrance`/`saturation` 为 `0` 或极微值。
2. **八色 HSL 成对联动与以明度救纹理**：
   - 调整绿植同步微调黄+绿，调天空同步微调浅绿+蓝，调肤色同步看红+橙（微转红可去面部粉/品红偏），切忌相邻色段拉差过大撕裂 8-bit 渐变；
   - 对即将溢出的红/橙/黄高饱和花瓣或过亮蓝天，轻降对应 `hslLum`（并微收 `hslSat`）可有效释放被压平的内部纹理。
3. **四轮色彩分级按需克制收尾**：
   - 仅需统一单色基调（如暖调黑白或轻胶片底色）优先用 `gradeGlobal`（低 `sat` 约 `5..18`）；
   - 需要“暖高光 + 冷阴影”层次时再分别设 `gradeHighlights` 与 `gradeShadows`（低 `sat` 约 `8..25`），用 `gradeMidtones` 温和衔接、用 `gradeBalance` 防止暖高光渗脏暗部、用 `gradeBlending` 柔化交界（`setParams` 务必传完整三键）。

### 风险与典型失败
- **只动“绿”不动“黄”**：调草木却漏掉黄色段，画面斑驳断层。
- **线性 `saturation` 爆单通道 + HSL 断层**：蓝天出现阶梯色带，高饱和花朵糊成塑料块，四轮高饱和染色让白高光发脏。

### 验证与停止条件
- `analyze_image` 无新增单通道饱和剪切，`inspect_region` 1:1 确认肤色健康、高饱和纹理完整、天空无色带，`compare_last_edit` 呈现自然光氛跃升即停。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（*The Digital Negative*，Jeff Schewe，2016 第 2 版），Ch 3《Presence / HSL / Split Toning》（L1489–L1494, L1560–L1584, L1618–L1648）、Ch 4（L3264–L3384, L3490–L3557）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009），Ch 3《Vibrance and Saturation / HSL / Recovering out-of-gamut colors》（L3516–L3619）。

---

## 卡片 8：捕获锐化时机、边缘频率分流与平滑区保护

---
id: cameraraw.edge-frequency-sharpening.008
support: Native
capability_refs:
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - layer.layerMask.revealAll
  - paint.stroke
  - inspect_region
  - inspect_effective_mask
  - compare_last_edit
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenRadius
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
  - cameraRaw.clarity
---
### 适用条件
- 主要影调、端点与色彩修正基本定型，且完成基础彩噪/明度降噪后，需要对偏软的画面执行受控捕获锐化（Capture Sharpening）或增强主轮廓清晰度时。

### 禁用与豁免
- **禁止在大幅曲线/去雾前提前重锐化**（后续影调会急剧夸大晕边与噪点）；**禁止在机内已明显锐化的 JPEG 上二次强锐化**（默认 `sharpenAmount: 0` 起步）。
- **禁止脱离 1:1 `inspect_region` 仅凭缩略图盲调锐化**；禁止用锐化挽救严重脱焦或机震拖影。
- **现代克制校准**：摒弃传统印刷教材的极高“贪婪锐化”配方，人像皮肤、晴空、平静水面与散景背景原则上应受 `sharpenMasking` 或蒙版严格保护。

### 观察证据
- 必须用 `inspect_region` 1:1 同步抽查两类区域：① 核心轮廓边缘（眼睫、建筑线、树枝、岩石）；② 易损平滑或细密区（皮肤毛孔、晴空、暗部噪点、微妙树皮/草皮纹理），辨别主导边缘频率及原图是否已有既有机内白边。

### 推荐工具
- `filter.cameraRaw` 锐化四参数：`cameraRaw.sharpenRadius`、`cameraRaw.sharpenDetail`、`cameraRaw.sharpenMasking`、`cameraRaw.sharpenAmount`（配合 `layer.smartFilter.setParams` 迭代）。
- 缺乏明确硬边的柔和起伏大面（海浪、云雾山体）：改用低幅 `cameraRaw.clarity`（约 `+5..+18`）塑体，而非强拉锐化。
- 若全局遮罩仍难兼顾局部皮肤/背景保护：在独立复制的锐化智能对象上用 `layer.layerMask.revealAll` + `paint.stroke` 涂黑保护区，并用 `inspect_effective_mask` 验收。

### 操作顺序
1. **打破滑杆界面顺序，先按边缘频率定 `sharpenRadius`**：
   - 高频精细纹理（风光、建筑、树叶、织物）：小半径 `0.6–1.0`，紧贴细边防粗晕与细节糊脏；
   - 低频柔和轮廓（人像面部、柔焦主体）：略宽半径 `1.1–1.8`，避开细微毛孔与微噪点，集中强化眼睫等主轮廓。
2. **次调 `sharpenDetail` 平衡光晕抑制与反卷积**：人像/高噪图压低至 `10–25` 强抑光晕与颗粒；低感精细风光审慎提至 `30–50`（调高会显著放大噪点，须与降噪联动）。
3. **抬高 `sharpenMasking` 排除平滑区**：干净风光低遮罩（`0–25`），人像与大片天空/含噪图抬至 `50–80` 仅锁强边缘；但**高噪画面切忌推到极端遮罩**，否则无锐化平滑区与强锐化边之间会产生不自然的“波纹褶皱感（Rippling）”。
4. **最后设定“音量键” `sharpenAmount`**：克制起步（常规约 `25–55`），以 1:1 刚显利落且无亮/暗双边光晕为上限。

### 风险与典型失败
- **皮肤鳄鱼皮与白粉斑**：低 `sharpenMasking` + 高 `sharpenDetail` 全图锐化人像，毛孔皱纹炸裂。
- **高频风光用大半径**：草皮树叶变糊变脏，边缘生出粗厚白边。

### 验证与停止条件
- `inspect_region` 1:1 配合 `compare_last_edit` 验收：主体焦点边缘紧实清晰、无白黑硬晕、皮肤光滑自然、天空与暗部无颗粒炸起与波纹畸变，即刻停止。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（*The Digital Negative*，Jeff Schewe，2016 第 2 版），Ch 3《Detail Panel — Sharpening》（L1649–L1726）、Ch 4《Maximizing Image Detail》（L3620–L3776）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009），Ch 4《Capture sharpening / Detail panel》（L4117–L4288）；
- 《Photoshop 修色圣典（第5版）》（Dan Margulis），Ch 6 §6.1–6.8（L3619–L3943）、Ch 17 §17.1–17.6（L9611–L9884）。

---

## 卡片 9：高反差边缘亮暗晕带分离控制（`Darken` / `Lighten` 双层控晕）

---
id: cameraraw.halo-split-darken-lighten.009
support: Native
capability_refs:
  - layer.duplicate
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - layer.setProps
  - inspect_region
  - compare_last_edit
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenRadius
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
---
### 适用条件
- 高反差轮廓边界（雪山山脊与蓝天、深色建筑/枝干与亮天、逆光发丝、浅色主体亮边）在已调高 `cameraRaw.sharpenMasking` 与压低 `sharpenDetail` 后，1:1 下仍显**亮晕带（刺眼白边）漂白质感**，而暗晕带却有助于轮廓利落时。

### 禁用与豁免
- 常规单层克制锐化在 1:1 `inspect_region` 下已无可见白边/黑边时，豁免双层控晕（保持图层栈简洁）。
- 极端暗调场景若主问题在于暗边过黑而非亮边刺眼，则反过来压低 `Darken` 层不透明度、保留少量 `Lighten` 层。
- 可结合已实测开放的 `Luminosity` 混合模式（配合 `Darken`/`Lighten` 控晕）只作用于明度而隔离锐化彩边，高锐化幅度下仍须 1:1 复查硬边缘。

### 观察证据
- 调用 `inspect_region` 1:1 聚焦高反差交界线两侧，分别识别“亮侧发白泛光（亮晕带）”与“暗侧加深勾边（暗晕带）”，判断哪一侧破坏了真实材质与空气过渡。

### 推荐工具
- `layer.duplicate`、`layer.smartObjects.convertToSmartObject`、`filter.cameraRaw`（`sharpenAmount`、`sharpenRadius`、`sharpenDetail`、`sharpenMasking`）、`layer.setProps`（`blend: "Darken"` / `"Lighten"` 及独立 `opacity`）。

### 操作顺序
1. **先做参数级控晕**：优先用 `cameraRaw.sharpenMasking` 锁边并压低 `cameraRaw.sharpenDetail`，确认单层内已压至合理下限但白边仍显眼时再启动双层法。
2. **构建独立锐化层并分离亮/暗晕带**：基于当前定型像素（或智能对象）执行 `layer.duplicate` 生成两个同参数锐化智能对象层（确保 `sharpenRadius`/`Amount`/`Masking` 一致）。
3. **分别指定混合模式与不对称不透明度**：
   - 将一层设为 `layer.setProps(blend: "Darken")`（仅保留使边缘变暗的暗晕带，常规 `opacity` 约 `0.6–0.9`）；
   - 将另一层设为 `layer.setProps(blend: "Lighten")`（仅保留亮晕带，大幅下调 `opacity` 至约 `0.15–0.45`，甚至 `0` 完全关闭刺眼白边）。
4. **1:1 对比收敛**：用 `inspect_region` 与 `compare_last_edit` 复核山脊、树梢与发丝，既消除了发假白边，又未把暗侧勾出笨重黑框。

### 风险与典型失败
- **盲目套高锐化指望双层兜底**：底层锐化半径过大或 `Amount` 过爆时，仅靠 `Darken` 也会在亮天背景中勾出粗黑死线。
- **双层参数不同步**：两层锐化参数后期只改了一层，导致亮暗边错位。

### 验证与停止条件
- `inspect_region` 1:1 检视高反差交界：白边光晕显著收敛或消除、暗侧轮廓自然紧实、无彩色边缘伪影即停止。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第5版）》（Dan Margulis），Ch 6 §6.9《牛顿第三定律不过如此》（L3972–L4039）、§6.10–6.11（L4137–L4152）、Ch 17 §17.6（L9843–L9847）；
- 协同参考《RAW格式数码照片处理专业技法》（Jeff Schewe，2016 第 2 版），Ch 3《Sharpening — Masking》（L1690–L1715）。

---

## 卡片 10：明度/彩色降噪权衡与防塑料感确定性微颗粒（含 `seed`）

---
id: cameraraw.denoise-and-grain-balance.010
support: Native
capability_refs:
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - inspect_region
  - compare_last_edit
  - cameraRaw.noiseColor
  - cameraRaw.noiseColorDetail
  - cameraRaw.noiseLuminance
  - cameraRaw.noiseLuminanceDetail
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
  - cameraRaw.grainAmount
  - cameraRaw.grainSize
  - cameraRaw.grainRoughness
  - cameraRaw.seed
---
### 适用条件
- 高 ISO 夜景、弱光抓拍，或提亮暗部阴影后暴露出明显彩色杂斑与明度颗粒噪点，需要在“洁净”“保细节”与“防蜡像塑料感”之间取得平衡时。
- 或需要在重度降噪后的高分辨率大图、或胶片风格创作中叠加细腻、可确定性复现的微颗粒时。

### 禁用与豁免
- **降噪优先于锐化**：切忌带着高 `sharpenAmount` / `sharpenDetail` 强提暗部后再盲目压噪。
- 低 ISO 干净曝光且最终大幅缩图发布的照片，降采样本身具强抑噪效果，切忌在 1:1 下过度强降噪，且**大幅缩图交付无需添加补偿颗粒**（缩图会直接抹平极细颗粒）。
- 禁止为了掩盖暗部噪点而无理由把 `blacks` 强行拉死成纯黑糊块（除非意图卡本身追求深黑背景）。

### 观察证据
- `inspect_region` 1:1 聚焦暗部阴影与蓝色通道易发噪区，严格区分两类噪声：① **彩噪**（洋红/绿色斑块与摩尔纹）；② **明度噪点**（黑白粗细颗粒），并检查高感降噪后皮肤/岩石是否已开始变蜡涂抹。

### 推荐工具
- 彩噪治理：`cameraRaw.noiseColor`、`cameraRaw.noiseColorDetail`（0..100）。
- 明度降噪：`cameraRaw.noiseLuminance`、`cameraRaw.noiseLuminanceDetail`（0..100，注：PhotoCraft 无 `LuminanceContrast` 字段）。
- 锐化联动与微颗粒平衡：`cameraRaw.sharpenAmount`/`sharpenDetail`/`sharpenMasking`；`cameraRaw.grainAmount`、`cameraRaw.grainSize`、`cameraRaw.grainRoughness`（0..100）及确定性随机数 `cameraRaw.seed`（`0..4294967295`）。

### 操作顺序
1. **先除彩噪（`noiseColor` + `noiseColorDetail`）**：彩噪最毁观感且去除成本最低；先用温和 `noiseColor` 清理红绿/蓝黄杂斑，但在富含蓝色精细边缘或高频小彩块的画面中**严禁拉满**，并用 `noiseColorDetail` 保护细微色彩边界防“串色渗边（color bleed）”。
2. **再克制平滑明度噪点（`noiseLuminance` + `noiseLuminanceDetail`）**：将 `noiseLuminance` 视作锐化的协同平衡杆，循序上调至消除刺眼粗糙杂讯即可，同时以 `noiseLuminanceDetail` 守住毛孔、岩石与织物微纹理，宁可保留极轻微自然底噪也绝不抹成塑料。
3. **联动回调锐化**：若此前调高了 `sharpenDetail` 导致噪点反噬，先降 `sharpenDetail`、抬适度 `sharpenMasking`，再微调 `noiseLuminance`。
4. **按需以确定性微颗粒打破蜡像感**：仅当高感图经较强明度降噪后在大图上显出人造光滑感（或明确需胶片质感）时，先去净丑陋数码彩噪，再叠加极轻量 `grainAmount`（约 `5..15`）、较小 `grainSize`（通常 `<=25` 防画面发虚）、适中 `grainRoughness`，并显式固定 `cameraRaw.seed`（如整数种子）保证跨次渲染与 A/B 对比时颗粒形态完全一致可复现。

### 风险与典型失败
- **彩噪拉满致边缘渗色**：精细彩色轮廓串色并软化蓝色细节。
- **明度降噪过度变塑料蜡像**：皮肤失去真实肌理、树叶岩壁糊成水彩块。
- **`grainSize` 过大导致发虚**：大颗粒吞噬主体微细节，且未固定 `seed` 时难以稳定复现对比。

### 验证与停止条件
- `inspect_region` 1:1 结合 `compare_last_edit` 确认暗部无明显彩色斑块、彩色边界无渗色、材质保留自然肌理无涂抹塑料感即停止。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（*The Digital Negative*，Jeff Schewe，2016 第 2 版），Ch 1（L565–L627）、Ch 3《Noise Reduction / Grain》（L1710–L1788, L2027–L2040）、Ch 4（L3102–L3115）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009），Ch 4《Noise removal in Camera Raw / Color bleed caution》（L4414–L4470）；
- *Addendum to Photoshop Restoration & Retouching*（Katrin Eismann，2003 第 2 版），"Detail Settings"（L360–L390）；并结合 `camera_raw.py` `seed` 规范。

---

## 卡片 11：裁切后暗角三样式选型与边角高光防灰

---
id: cameraraw.post-crop-vignette-styles.011
support: Native
capability_refs:
  - image.crop
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - inspect_document
  - inspect_region
  - cameraRaw.vignetteAmount
  - cameraRaw.vignetteMidpoint
  - cameraRaw.vignetteRoundness
  - cameraRaw.vignetteFeather
  - cameraRaw.vignetteHighlights
  - cameraRaw.vignetteStyle
---
### 适用条件
- 画面最终裁切定型后，四角存在偏亮杂物或边角空泛分散视线，需要轻微压暗四周、将注意力自然收束向中景/中心主体时；或温和补偿轻度镜头暗角时。

### 禁用与豁免
- **严格先裁切、后暗角**：尚未完成 `image.crop` 前严禁定死暗角，否则裁切后四角亮度失衡。
- 当主体位于画幅极边角或需要非对称偏心聚光时，禁止硬套居中全局 `vignette*` 把主体一起压暗（改用带偏心羽化蒙版的局部压暗曲线层）。

### 观察证据
- `inspect_document` 缩略图审视画框四角是否存在抢眼高亮区把视线拖出画外。
- 施加暗角后用 `inspect_region` 1:1 抽查四角云层、雪地、浅色天空或高饱和色块，排查是否发灰发闷或变脏。

### 推荐工具
- `image.crop`（先定构图）+ `filter.cameraRaw` 暗角全组：`cameraRaw.vignetteStyle`、`cameraRaw.vignetteAmount`、`cameraRaw.vignetteMidpoint`、`cameraRaw.vignetteRoundness`、`cameraRaw.vignetteFeather`、`cameraRaw.vignetteHighlights`。

### 操作顺序
1. **先选混合样式 `vignetteStyle`**：
   - **默认首选 `colorPriority`**：实测压暗四角时维持角部色彩纯正，且与 `highlightPriority` 一样完全支持 `vignetteHighlights` 显著保护角落亮部不发灰；
   - **按需选用 `highlightPriority`**：同样支持 `vignetteHighlights` 保护角落高光，高饱和角部需 1:1 核验色彩是否偏浓；
   - **通常规避 `paintOverlay`**：实测不顾内容均一罩黑/罩白，`vignetteHighlights` 不会生效，极易产生肮脏灰边。
2. **克制设定 `vignetteAmount`**：自然聚光通常落在 `-10` 至 `-30` 之间，以“看不出刻意加了暗角、关掉后才觉得四周变散”为黄金尺度；补偿轻度镜头暗角时仅小幅给正值。
3. **高羽化防黑圈**：将 `vignetteFeather` 设为较高值（如 `65–100`）彻底抹去起止硬边；按主体占比微调 `vignetteMidpoint`（调低向中心收拢，调高退向边角）与 `vignetteRoundness`（控制椭圆与贴框圆角矩形）。
4. **用 `vignetteHighlights` 救角落亮部**：四角含雪地、白云或灯光时，在 `colorPriority`/`highlightPriority` 下调高 `vignetteHighlights`（如 `40–100`），防止边角亮区变灰发脏。

### 风险与典型失败
- **隧道黑圈效应**：大幅负 `vignetteAmount` 配低 `vignetteFeather`，四周圈出一圈廉价黑框。
- **误选 `paintOverlay` 或未设高光保护**：角落云朵与积雪被染成死灰脏块。

### 验证与停止条件
- `inspect_document` 缩略图下视觉自然汇聚于主体且看不出暗角起止边界，`inspect_region` 确认角部高光洁净、色彩未脏污即停止。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（*The Digital Negative*，Jeff Schewe，2016 第 2 版），Ch 3《Effects Panel — Post-Crop Vignetting》（L1986–L2025）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009），Ch 3《Post Crop vignetting control》（L3664–L3683）；
- *Addendum to Photoshop Restoration & Retouching*（Katrin Eismann，2003 第 2 版），"Advanced Settings"（L391–L396）。
