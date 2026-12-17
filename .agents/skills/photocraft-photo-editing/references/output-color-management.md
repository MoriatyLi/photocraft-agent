# 色彩管理边界、观看距离与交付输出参考

> 适用版本：PhotoCraft CLI `0.10.0`（RGB 8-bit / sRGB 管线；无 ICC 配置文件管理、无软打样、无 CMYK/Lab 输出）  
> 融合来源：Bruce Fraser 等（*Real World Color Management* 第2版）、Jeff Schewe（*The Digital Print* / *Imprimer ses photographies*，2014），并严格对齐仓库 `interchange.py` 与 `capability-index.json`

---

## 一、输出、缩放与色彩边界速查选型表

| 能力 / 工具 ID | 精确约束（源码真值） | 何时用 | 何时不用 | 核心风险与防损红线 |
|---|---|---|---|---|
| `inspect_document` + `inspect_region` + `analyze_image` | `inspect_document` 大图可能为代理缩放图；`inspect_region` 为 1:1 实像素裁片；`analyze_image` 为未经 ICC 转换的 sRGB 8-bit 渲染像素统计 | 双倍率解耦审片：缩略图判构图/视觉层级/整体反差，1:1 判锐化/光晕/噪点/色带/同时对比剥离，直方图判剪切 | 单凭代理缩略图验收锐化/清晰度，或把固定 RGB 数值当跨设备硬标准 | 忽略代理缩放导致 1:1 锯齿/光晕漏检；孤立盯 200%–300% 盲目数毛误杀自然质感 |
| `create_checkpoint` / `create_branch` / `switch_branch` | 独立保存并重开已验证原生 `.pcraft` 快照；分支互不污染 | 通用主文件（Master）定稿后、进入任何缩图/放大与输出锐化前锁定母版并派生专用交付分支 | Mode A 评片或简单单步 Mode B 指令 | 忘记锁定母版直接缩图或加输出锐化，将永久丢失全分辨率无损主稿并引发后续双重锐化 |
| `image.imageSize` | 整数宽高 `1..16384 px`、总像素 `<= 36 MP`、单轴缩放 `<= 8x`；`resample`: `nearest`\|`bilinear`\|`bicubic`\|`lanczos`；**蒙版与选区固定使用 `bilinear`** | 在交付分支按目标用途一步到位缩图（屏显/网页）或受控放大（通常上限约 200%，连续影调首选 `bicubic` 或 `lanczos`） | 连续影调照片选 `nearest`；先输出锐化再缩放；小步多次反复重采样 | `nearest` 引发斜线锯齿；超限放大瓦解细节并倍增暗部噪点；重采样前锐化导致光晕变脏或高频闪烁 |
| `filter.cameraRaw`（输出锐化/微颗粒） | 仅智能对象；`sharpenRadius` `0.5..3`、`sharpenAmount` `0..150`、`sharpenDetail` `0..100`、`sharpenMasking` `0..100`；`grain*` `0..100`、`seed` `uint32` | 仅在最终交付尺寸定型后施加**唯一一次**受控输出锐化；或高分辨率大图重降噪现塑料感时补极微颗粒 | 尺寸未定型前、主文件内、或已经施过一次输出锐化的文件上二次叠加 | 双重输出锐化造成焦脆锯齿白边；高 `sharpenDetail` 伴随低 `sharpenMasking` 炸裂天空与皮肤颗粒 |
| `export_document` | 向私有输出目录写入全新 **PNG**、**pilot PSD** 或原生 **`.pcraft`**（绝不覆盖旧文件）；PSD 经 `interchange.py` 严格双解码像素/蒙版一致性检验，仅支持无矢量蒙版/剪贴/图层效果的扁平像素、曲线层及仅含高斯模糊的嵌入智能对象 | 通过五维交付前终检后无损导出成片（屏幕交付优先 PNG；继续原生编辑必留 `.pcraft`；仅结构符合要求时导 pilot PSD） | 未完成 1:1 终检或仍存在未关闭测试层/选区/额外通道时直接导出 | 含 Camera Raw/多类调整层/矢量蒙版的文档导 pilot PSD 会触发 fail-closed 拒写以防语义丢失，此时必须保留 `.pcraft` + 导出成品 PNG；避免外部反复重编有损 JPEG |
| **ICC 管理 / 软打样 / CMYK** | **`Unsupported`**（`interchange.py` 导入 RAW 即定为 sRGB 8-bit PNG） | 向用户如实说明边界，建议外部专业色彩管理软件接力印刷/广色域流程 | 任何试图在 PhotoCraft 内伪造 Assign/Convert Profile、软打样或承诺全端 WYSIWYG 的行为 | 混淆 Assign 与 Convert 盲拉无配置文件“盲盒图”放大 8-bit 色偏失真；误导性屏印一致承诺 |

---

## 二、标准化决策卡（7 张）

## 卡片 1：RGB 8-bit 编码值设备相关性与无 ICC 配置文件/软打样硬边界

---
id: output.rgb8-numbers-and-unmanaged-boundary.001
support: Unsupported
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - export_document
---
### 适用条件
- 解读 `analyze_image` 的 RGB 通道统计，或向用户解释为何同一组 RGB 数值在不同屏幕/印刷介质下观感不同。
- 用户要求指定/嵌入/转换 ICC 配置文件（Assign/Convert Profile，如 Adobe RGB、ProPhoto RGB、Display P3、CMYK）、执行印刷软打样（Soft Proofing），或导入疑似缺失配置文件（untagged）导致异常灰淡的图源时。

### 禁用与豁免
- **明确不支持（`Unsupported`）**：PhotoCraft 固定在 **RGB 8-bit**（RAW 经 `rawpy` 解码即量化为 sRGB 8-bit PNG），**不支持** Assign Profile、Convert to Profile、ICC 嵌入/剥离、CMYK 分色、Lab 编辑与印刷软打样。
- **严禁**把脱离光源与设备的固定 RGB 绝对数值（如“肤色 R 必须高于 G 多少”）当作跨图硬指标（仅在用户明确要求特定 sRGB 十六进制纯色覆盖时例外）。
- **严禁**伪造配置文件转换、虚构软打样结果或承诺跨所有未校准设备与纸张“所见即所得（WYSIWYG）”。

### 观察证据
- `analyze_image` 返回的是**未经 ICC 转换的当前渲染 sRGB 8-bit 编码值**，非跨设备绝对物理色度。
- `inspect_document` 若显示整图无故全面低饱和灰淡或沉闷发暗，且用户反馈在专业软件中鲜艳正常，高度提示“宽色域无配置文件盲盒图”被按 sRGB 直接解释。

### 推荐工具
- 观测诊断：`inspect_document`、`inspect_region`、`analyze_image`。
- 受控交付：`export_document`（导出面向非色彩管理通用屏幕最低公分母的 sRGB PNG，或交付 `.pcraft`/合规 pilot PSD 交外部专业色彩管理软件接力）。

### 操作顺序
1. **先判语境再读数值**：先以 `inspect_document` 识别画面光源与主次关系，再用 `analyze_image` 辅助诊断；当数值与肉眼观感冲突时，以 1:1 `inspect_region` 与整图视觉关系为准，不机械按数字拉平通道。
2. **明确披露不支持项**：一旦请求涉及 ICC 转换、广色域保真或 CMYK 印刷软打样，第一时间如实披露 PhotoCraft 边界，严禁用普通调色冒充色彩空间转换。
3. **正确处理无配置文件“盲盒图”**：向用户解释 Assign（改解释不改数）与 Convert（改数保外观）的区别，建议先在外部支持 ICC 的软件中正确分配源空间并转 sRGB 后再导入；仅获用户显式授权“就地按所见视觉修复”时才进入 Mode C。
4. **务实交付声明**：经 `export_document` 导出面向网络/屏幕的 PNG 时，说明其以 sRGB 为通用基线，但不同未校准屏幕的白点与伽马仍会带来适度观感差异。

### 风险与典型失败
- **盲拉“盲盒图”放大 8-bit 误差**：在不知真实源空间时强拉饱和度与伽马，造成色相畸变与阶调撕裂。
- **迷信 24-bit 编码与 WYSIWYG 神话**：把自发光屏幕预览当作实体印刷最终标准引发交付纠纷。

### 验证与停止条件
- 诊断报告同时包含数值证据与画面语境说明、零固定 RGB 教条公式；涉及 ICC/CMYK 越界需求时已清晰披露边界并停止越界操作。

### 来源定位（书名 / 版本 / 章节）
- *Real World Color Management*, 2nd Ed.（Bruce Fraser, Chris Murphy, Fred Bunting），Ch 1（L1263–L1271）、Ch 2（L1436–L1596）、Ch 3《The WYSIWYG Myth / Assigning and Converting》（L1786–L1791, L1949–L1993）、Ch 10《Untagged Documents / Non-Color-Managed Internet》（L4700–L4809, L4996–L5117）、Ch 18（L7981–L8043）。

---

## 卡片 2：人眼色适应、同时对比与跨观察环境（照度/屏印）护栏

---
id: output.viewing-context-simultaneous-contrast.002
support: Conceptual
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - export_document
---
### 适用条件
- Mode A 评片、大面积高饱和或极亮/极暗背景下的主体校色（如鲜红/翠绿背景前的人像、深黑背景中的浅色静物），以及交付成片前评估不同观看照度与屏印媒介差异时。

### 禁用与豁免
- **禁止**仅凭被强色背景诱发的同时对比错觉（Simultaneous Contrast）对主体猛加反向补色（例如红背景让中性灰看起来泛青绿，便盲目给主体大加洋红致实际严重偏红）。
- **禁止**声称自发光屏幕上的调色结果可直接等价于反射纸质印刷观感。

### 观察证据
- 对比带完整周遭背景的 `inspect_document` 与紧贴主体、剥离外围强色块的 1:1 `inspect_region`：若两者对主体色相/明暗的主观观感明显不同，即可确诊同时对比错觉。
- 辅以 `analyze_image` 核查整图亮度与色彩重心。

### 推荐工具
- `inspect_region`（紧裁隔离验真）、`inspect_document`（回归全图语境验收）、`analyze_image`、`export_document`（交付附带观察环境边界提示）。

### 操作顺序
1. **剥离干扰验真**：怀疑强色背景中的主体偏色或反差异常时，先用 `inspect_region` 紧裁主体剥离外围强色块，区分“真实像素偏色”与“同时对比视觉错觉”。
2. **克制处理视觉错觉**：若属同时对比而非真实偏色，仅在全图语境下确实妨碍审美时做极微幅补偿，严禁把主体像素拉偏至脱离背景后完全失真。
3. **回归全图终验**：因观众永远在完整画幅语境中看色，最终和谐度必须回到 `inspect_document` 全图确认。
4. **交付环境提示**：调用 `export_document` 交付时，若用户提及打印、展厅强光或暗室观片，简明提醒：强环境照度会提升人眼感知饱和度与反差（Hunt / Stevens 效应），且自发光屏幕与反射纸张在人眼色适应机制上存在天然差异，重要展示应在目标观看亮度下复核或外接校色输出。

### 风险与典型失败
- **追着视觉错觉修偏主体**：对抗背景错觉过度补偿，使人物肤色或灰衣真实严重失真。
- **在极端照度下误判反差**：在过暗或过亮观看假设下把中灰压闷或拉爆，换到常规环境立刻失衡。

### 验证与停止条件
- 主体在 1:1 紧裁下无真实失真、在全图语境下视觉和谐自然，且交付说明已清晰界定屏幕参考与外部物理观看环境的边界即停。

### 来源定位（书名 / 版本 / 章节）
- *Real World Color Management*, 2nd Ed.（Bruce Fraser 等），Ch 1《Opponency / Simultaneous Contrast / Metamerism》（L791–L818, L1004–L1077, L1263–L1271）、Ch 9《Viewing Environment / Monitor-to-print》（L3604–L3685）；
- *Imprimer ses photographies / The Digital Print*（Jeff Schewe，2014），Ch 5《Éclairer les images》（L3738–L3776）。

---

## 卡片 3：像素维度、观看距离（2× 对角线法则）与题材信息频率评估

---
id: output.viewing-distance-and-resolution.003
support: Conceptual
capability_refs:
  - inspect_document
  - inspect_region
  - image.imageSize
  - export_document
---
### 适用条件
- 决定成片的目标像素尺寸、判断原图分辨率能否支撑大幅展示或高分屏浏览，以及评估何种程度的极微颗粒或柔化在真实观看距离下可接受时。

### 禁用与豁免
- **严禁把“一律死守固定 300 ppi”或“脱离观看距离在 200%–300% 下死抠噪点（Pixel-peeping）”当作画质标准**。
- 若明确面向手机/Retina 高分屏近距贴脸浏览、小开本画册或会被专业受众凑近端详的展品，不得借“远距离观看”放松边缘洁净度与锐度把关。

### 观察证据
- 通过 `inspect_document` 读取文档精确宽高像素，对照用户声明的目标用途核算像素余量；用 1:1 `inspect_region` 评估原图对焦实度与高频纹理密度。

### 推荐工具
- 观测评估用 `inspect_document`、`inspect_region`；确需改变像素尺度时再调用 `image.imageSize` 并于终检后 `export_document`。

### 操作顺序
1. **分清“像素维度”与“物理分辨率”**：数字文件本身只有宽高像素数，落地到具体屏幕像素密度或物理尺寸后才产生 ppi 与清晰度感知。
2. **用人眼角分辨力与 2× 对角线法则定基准**：人眼极限角分辨力约 1 角分，常规自然观看距离约等于画面对角线的 **2 倍**——视距约 20 cm 时可分辨约 428 ppi，30 cm 约 286 ppi，45 cm 约 191 ppi，60 cm 降至约 143 ppi。
3. **按观看距离权衡清晰度与噪点**：
   - **近距屏幕 / 小幅细看**：锯齿、压缩伪影、锐化白边与色带一览无余，须严保高有效像素密度、干净降噪与克制小半径锐化；
   - **中远距大图 / 墙面展示**：对极细单像素颗粒容忍度上升，但对宏观反差张力与无结构性伪影（粗晕、脏点、明显拼接痕）要求更高。
4. **按题材信息频率修正**：含密集斜线、建筑窗格、细枝叶的高频画面所需有效像素远高于云雾、柔焦人像等低频画面。

### 风险与典型失败
- **盲目像素焦虑**：把高像素图放大到 300% 死抠正常距离不可见的微粒，过度降噪把真实材质抹成塑料。
- **跨尺度误判像素不足**：低像素源图在小窗看似清晰，直接用于大幅近看却满屏发糊出锯齿。

### 验证与停止条件
- 能结合目标尺寸、预期观看距离与题材频率明确论证“维持原像素 / 缩图 / 受控放大”的依据，且目标尺度下无像素格也无过度涂抹即停。

### 来源定位（书名 / 版本 / 章节）
- *Imprimer ses photographies / The Digital Print*（Jeff Schewe，2014），Ch 3《Taille d'image et résolution / De quelle résolution avez-vous besoin ?》（L2056–L2097）、Ch 5《Évaluer les détails / Imprimer en grand ou en petit format ?》（L3777–L3817, L4219–L4250）。

---

## 卡片 4：通用主文件（Master）→ 专用交付分支隔离与 `image.imageSize` 重采样顺序

---
id: output.master-to-delivery-and-resampling.004
support: Native
capability_refs:
  - create_checkpoint
  - create_branch
  - switch_branch
  - list_checkpoints
  - restore_checkpoint
  - image.crop
  - image.imageSize
  - filter.cameraRaw
  - layer.smartObjects.convertToSmartObject
  - export_document
  - inspect_document
  - inspect_region
---
### 适用条件
- Mode C 综合后期完成通用主文件（Master）后，需要将全分辨率主稿重采样为特定屏幕尺寸或受控放大为大图交付版本时。

### 禁用与豁免
- **严禁未留存全分辨率主文件检查点/分支就直接向下缩图覆盖原稿**（缩图不可逆丢弃像素）。
- **严禁先做输出锐化再调用 `image.imageSize`**：重采样会破坏既有单像素锐化边（放大把旧晕拉粗成脏边，缩小令旧锐化叠成刺眼锯齿与摩尔纹）。
- **严禁对连续影调照片使用 `resample: "nearest"`**（仅限 UI 截屏/像素画）；严禁超出 `image.imageSize` 硬上限（`1..16384 px`、`<= 36 MP`、单轴 `<= 8x`，且蒙版与选区固定使用 `bilinear`）。
- 仅要求单次机械裁剪/缩放导出的 Mode B 任务无需强制构建复杂多分支母版体系。

### 观察证据
- 缩放前用 `list_checkpoints` 与 `inspect_document` 核实主文件快照、精确宽高像素与是否带精细蒙版；缩放后必须用 1:1 `inspect_region` 抽检高频斜线（屋脊、电线、栏杆）、平滑渐变与蒙版边缘，确认无阶梯锯齿、放大爆噪或蒙版错位。

### 推荐工具
- 母版隔离：`create_checkpoint`、`create_branch`、`switch_branch`、`list_checkpoints`、`restore_checkpoint`。
- 重采样：`image.imageSize`（连续影调摄影首选 `bicubic` 或 `lanczos`）。
- 交付收尾：交付分支内单次 `filter.cameraRaw` 输出锐化 → `export_document`。

### 操作顺序
1. **锁定通用主文件（Master）**：确保主文件已按“几何裁切 → 1:1 去污 → 克制采集锐化与降噪 → 全局与局部影调/色彩”定型且未混入特定尺寸缩放或输出锐化，立刻调用 `create_checkpoint` 并用 `create_branch` 派生本次专用交付分支（如屏幕分支 / 大图分支）。
2. **一步到位受控重采样**：
   - **缩图（屏幕/网页）**：调用 `image.imageSize`（`bicubic` 或 `lanczos`）一步缩至目标像素，记住缩图会自然抑制噪点；
   - **受控放大（大图输出）**：干净对焦实的源图常规安全放大上限约至原边长 **200%**（超过须结合远观看距离或低频题材审慎评估），采用 `bicubic` 或 `lanczos` 一步插值（优于多次小步阶梯缩放），并预判放大必然同步放大底层噪点。
3. **重采样后才做单次输出锐化**：在最终像素尺度下 1:1 检查软度，再按卡片 5 执行唯一一次输出锐化，随后 `export_document`。
4. **复用母版派生多规格**：如需再出另一尺寸，通过 `switch_branch` 或 `restore_checkpoint` 回到干净 Master 重新派生，永不从已缩图/已输出锐化的交付件二次派生。

### 风险与典型失败
- **母版被交付操作污染**：直接覆写主稿，换尺寸时陷入不可挽回的低像素与双重锐化灾难。
- **错选 `nearest` 或盲目放大 >250%**：高频斜线碎成锯齿，底层噪点放大成麻点。

### 验证与停止条件
- `list_checkpoints` 确认干净主文件完好，`inspect_document` 确认交付分支命中精确像素尺寸，`inspect_region` 1:1 确认斜线平滑无锯齿、蒙版贴合无错位即进入输出锐化或导出。

### 来源定位（书名 / 版本 / 章节）
- *Imprimer ses photographies / The Digital Print*（Jeff Schewe，2014），Ch 3《Préparer le fichier maître RVB / Redimensionnement et rééchantillonnage》（L1409–L1441, L2098–L2180）、Ch 5（L3818–L3877）、Ch 6《Le flux d'impression》（L4447–L4560）。

---

## 卡片 5：三阶段锐化纪律与最终尺寸定型后单次受控输出锐化

---
id: output.final-single-output-sharpening.005
support: Approximate
capability_refs:
  - image.imageSize
  - layer.duplicate
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - filter.blur.gaussianBlur
  - layer.smartFilter.setParams
  - layer.smartFilter.setVisible
  - layer.layerMask.hideAll
  - paint.stroke
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenRadius
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
  - cameraRaw.noiseLuminance
  - cameraRaw.noiseLuminanceDetail
  - inspect_region
  - compare_last_edit
---
### 适用条件
- 统筹全流程三阶段清晰度管理（采集锐化 → 按需创意局部锐化/柔化 → 交付输出锐化），特别是交付分支在 `image.imageSize` 锁定最终尺寸后执行唯一一次输出锐化时。

### 禁用与豁免
- **严禁将输出锐化执行两次**（不可先全尺寸重锐一次、缩图后再锐一次，也不可导出后再交带自动强锐化的外部环节）。
- **严禁在尺寸未定型前施加输出锐化**，也严禁将其写入通用主文件（Master）。
- **近似偏差声明（`Approximate`）**：PhotoCraft 无 Photoshop 的 `Unsharp Mask` + `Fade Luminosity` + `High Pass` + `Blend If` 配方，也无 Lightroom 导出内置自动输出锐化；本卡在交付分支顶层智能对象上用单次受控 `filter.cameraRaw` 精准转译。

### 观察证据
- 阶段 1/2/3 均强制通过 1:1 `inspect_region`（配 `compare_last_edit`）同时审视高频轮廓（眼睫、岩石、建筑边）与低频平滑区（天空、皮肤、暗背景），严禁在缩略图倍率下凭感觉定锐化。

### 推荐工具
- 阶段 1（采集）与阶段 3（输出）：智能对象上 `filter.cameraRaw`（`sharpenRadius`、`sharpenAmount`、`sharpenDetail`、`sharpenMasking`，配 `noiseLuminance`/`noiseLuminanceDetail` 视作“第五根锐化滑杆”协同控噪；用 `layer.smartFilter.setParams` / `setVisible` 微调与归因）。
- 阶段 2（按需创意分离）：`layer.duplicate` + 智能对象轻幅 `filter.cameraRaw` 锐化主体或 `filter.blur.gaussianBlur` 轻柔背景 + `layer.layerMask.hideAll` + `paint.stroke` 精准限定。

### 操作顺序
1. **阶段 1（采集锐化，位于 Master）保持保守**：仅补偿轻微光学/采样发软，1:1 绝不可见亮/暗双边光晕，为后续编辑留足安全余量。
2. **阶段 2（创意锐化，可选）按意图取舍**：无明确主体/背景清晰度分离需求时直接跳过，避免叠层。
3. **阶段 3（输出锐化，仅在交付分支且滞后于 `image.imageSize`）**：
   - **数字屏幕直视交付（缩图/网页/4K 屏）**：采用**极小半径 `sharpenRadius`（`0.5–0.8`）** + 克制 `sharpenAmount` + 较高 `sharpenMasking`（约 `40–80` 严锁轮廓），确保像素清脆不锯齿；
   - **高分辨率大图输出**：可略放宽半径（`0.8–1.2`）并压低 `sharpenDetail` 防晕圈，若经受控放大同步暴露了底噪，联动微补 `noiseLuminance`（配 `noiseLuminanceDetail`）压稳颗粒。
4. 用 `layer.smartFilter.setVisible` 瞬时开关复核增益，确保不是过度叠加。

### 风险与典型失败
- **一步到位式前期暴力锐化**：严重污染中途修图与降噪，缩图或放大后炸出刺眼白边与摩尔纹。
- **高 `sharpenDetail` 缺控噪**：即便低感图也会在天空与肤面激起虫蚀状颗粒。

### 验证与停止条件
- 交付最终像素尺寸下 1:1 `inspect_region` + `compare_last_edit` 确认主体轮廓清脆利落、无白黑双边晕圈、平滑天空与皮肤未见颗粒反弹即停止并转终检。

### 来源定位（书名 / 版本 / 章节）
- *Imprimer ses photographies / The Digital Print*（Jeff Schewe，2014），Ch 3《Un flux de production dédié à l'accentuation / Capture / Creative / Output》（L1669–L1775, L1945–L2047）、Ch 6（L4504–L4507, L4537–L4556）。

---

## 卡片 6：屏幕/大图输出迁移——双倍率解耦审片、尺幅反差错觉与微颗粒平衡

---
id: output.screen-transfer-scale-and-grain.006
support: Conceptual
capability_refs:
  - inspect_document
  - inspect_region
  - filter.cameraRaw
  - cameraRaw.contrast
  - cameraRaw.noiseLuminance
  - cameraRaw.grainAmount
  - cameraRaw.grainSize
  - cameraRaw.grainRoughness
  - cameraRaw.seed
---
### 适用条件
- 将传统暗房/印刷输出质检规律迁移到电脑/移动端屏幕展示与高分辨率大图交付决策时，专门纠偏“缩放代理图判锐化”“小图显硬大图显平”及“强降噪后大图塑料蜡像感”。

### 禁用与豁免
- 严禁在 PhotoCraft 中强行模拟纸白、ICC 软打样或针对灯箱色温（D50/D65）做硬件转换；本卡仅迁移跨媒介普适的人眼视觉规律。
- 原始噪点较重或极小尺寸缩略图交付禁止额外添加人造颗粒。

### 观察证据
- 交替采集两种尺度证据：① `inspect_document` 全图缩略视角（判整体影调骨架、视觉落点与反差力度）；② `inspect_region` 1:1 实像素视角（判光晕、脏点、噪点与材质塑料感），绝不以单一倍率定终局。

### 推荐工具
- 双倍率核验：`inspect_document` + `inspect_region`。
- 大图重降噪质感补救：智能对象 `filter.cameraRaw` 中极轻量的 `grainAmount`、`grainSize`、`grainRoughness`（配固定 `seed`）。

### 操作顺序
1. **严格执行双倍率解耦审片**：
   - 锐化、降噪、污点与边缘洁净度**只能在 1:1（`inspect_region`）** 判定，绝不在 `<100%` 缩放代理图上误判“够干净”，也不在 `200%–300%` 极端放大下误杀正常输出锐化；
   - 明暗节奏、反差张力与视觉重心**必须在全图正常视野（`inspect_document`）** 判定。
2. **修正“小图显硬、大图显平”的尺幅错觉**：相同像素数据在紧凑小缩略图下总比大画幅成片更显反差与锐利；面向高分辨率大图交付时，需核实中灰微反差与暗部锚点在大视野下是否依然立得住（既不低估大图平淡风险，也不无据猛堆 `contrast`）。
3. **重度降噪后的大图微颗粒平衡（按需）**：若高感大图经较强 `cameraRaw.noiseLuminance` 清净丑陋杂讯后在皮肤/水面显出蜡像光滑感，可叠加极轻微细腻 `grainAmount`（约 `5..15`、`grainSize <= 25`、适中 `grainRoughness` 并固定 `seed`）打破人造塑料感、恢复有机摄影肌理。

### 风险与典型失败
- **缩略图误判清晰度**，导出大图惊现重光晕、色带与漏修灰尘；或**沉溺 1:1 局部迷失**，切回全图发现主体毫无重心。
- **只重降噪不护肌理**：大图观看人物皮肤与渐变天空呈廉价磨皮蜡像感。

### 验证与停止条件
- `inspect_document` 全图视角重心明确、反差舒展自然，且 `inspect_region` 1:1 视角边缘洁净、肌理真实无塑料涂抹感即达标。

### 来源定位（书名 / 版本 / 章节）
- *Imprimer ses photographies / The Digital Print*（Jeff Schewe，2014），Ch 3《Réduction du bruit + Ajout de grain / Affichage à l'écran》（L1819–L1832, L2035–L2055）、Ch 5（L3738–L3817）、Ch 6（小样与大画幅反差差异，L4577–L4584）。

---

## 卡片 7：五维交付前终检清单与 `export_document` 防损复核

---
id: output.pre-delivery-five-point-checklist.007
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
- 任何作品在调用 `export_document` 交付最终成片前的**必经终检门禁**；同样适用于重大阶段收尾前的系统质量验收。

### 禁用与豁免
- Mode A 只读评片严禁调用 `export_document` 或修改文档。
- Mode B 精确机械指令的终检仅核对用户指定操作的准确性与零副损伤（如裁切无白边、尺寸精准），严禁借终检擅自追加调色或锐化。

### 观察证据
- 严禁仅凭参数记录口头宣告合格，必须齐备四源实证：① 多区域 1:1 `inspect_region`；② 全图 `inspect_document` 与元数据；③ `analyze_image` 三通道直方图与 0/255 裁切数据；④ `compare_last_edit` / `list_history` 变更记录。

### 推荐工具
- 终检四件套：`inspect_region`、`inspect_document`、`analyze_image`、`compare_last_edit`。
- 留档与防损导出：`create_checkpoint`、`list_history`、`export_document`。

### 操作顺序
逐项过关以下 **五维交付前终检清单**（任意一项不通过即回改并复检，全部通过后才可导出）：
1. **维度一｜1:1 边缘与瑕疵巡检（`inspect_region`）**：按“主体核心 → 高反差交界（天际线/建筑边/发际） → 平滑渐变（天空/皮肤/暗背景） → 四角边沿”系统抽查，排查锐化光晕、8-bit 色带、漏修传感器尘点及修复重复纹理/渗色晕斑。
2. **维度二｜画幅四边与横平竖直复核（`inspect_document`）**：沿四条边缘巡视一周，确认无旋转残留三角底色边、无半截闯入边缘的碎条杂物、地平线与建筑主垂直线端正。
3. **维度三｜缩略图视觉平衡与保护区核查（`inspect_document`）**：退回全图审视第一视觉落点、明暗节奏与色彩统一性，逐条核对预视觉化意图卡中的所有 `preserve` 保护对象未被误伤，且所有临时测试图层/选区均已清理。
4. **维度四｜关键高光保留与暗部压黑核查（`analyze_image`）**：核验 0/255 剪切率——不迷信“完美钟形直方图”，但必须确认非镜面关键漫反射高光未意外顶死 255（宜留安全细节余量约 245–250 以内）、关键暗部纹理未被误压死成 0 值黑块。
5. **维度五｜终态检查点与 `export_document` 防损核验**：
   - 导出前先 `create_checkpoint` 留存终态原生快照；
   - 按用途选择无损格式调用 `export_document`（写入私有输出目录全新文件，绝不覆盖原图）：通用屏幕/成品交付导出 **PNG**；长期留存可编辑母版务必导出原生 **`.pcraft`**；仅在文档结构满足 `interchange.py` 严控白名单（无活动选区/额外通道/图层效果/矢量蒙版/剪贴，且仅含像素层、曲线调整层与仅带高斯模糊的嵌入智能对象）时才导出 **pilot PSD**（若触发 fail-closed 拒写，切勿强行扁平化破坏母版，应保留 `.pcraft` 并另导无损 PNG）；
   - 核实返回文件路径、像素尺寸与格式准确无误，并提醒外部流转勿对有损 JPEG 反复打开再编辑造成代际劣化。

### 风险与典型失败
- **漏检边缘碎条与角落尘点**：全程紧盯主体，出大图后角落惊现黑尘或 2 px 白边。
- **跳过终检导出误开测试层**，或盲目期望含 Camera Raw/多调整层的文档无损转出 pilot PSD。

### 验证与停止条件
- 五维终检均具工具观测实证且零缺陷，`export_document` 成功写出独立新文件并核实规格无误，即可向用户汇报交付路径并结束任务。

### 来源定位（书名 / 版本 / 章节）
- *Imprimer ses photographies / The Digital Print*（Jeff Schewe，2014），Ch 3（L1464–L1502, L1588–L1604）、Ch 6（步骤 3 100% 去污巡检、步骤 13 Examen final 终检、步骤 15 成品零缺陷原则与避免二次编辑 JPEG，L4488–L4503, L4557–L4601, L4655–L4665）；并严格对齐仓库 `interchange.py` PSD 防损校验规范。
