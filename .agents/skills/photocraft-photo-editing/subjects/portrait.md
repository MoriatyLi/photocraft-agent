# 人像摄影专库（Portrait）

> **题材隔离声明**：本文件仅适用于人像、肖像、皮肤色调、五官修饰与人物锐化题材。**严禁将风光的强去雾（`cameraRaw.dehaze`）、强正值 `clarity`/`texture`、高反差全域锐化或建筑的硬几何拉直规则串入人像**；人像修饰必须以“真实皮肤纹理 + 人物神态与自然年龄尊严”为最高护栏。

## 题材决策速览

- **专属视觉重心**：第一视觉落点优先服务于**人物眼神光、五官立体光影结构与自然健康的气色过渡**；任何修饰都应“看得见变干净、看不出修图痕迹”，确保面部与颈部、手部在色相与质感上统一衔接。
- **保护对象清单**：
  - **眼睛全区**：虹膜纹理、瞳孔、眼神光、自然眼白与睫毛清晰度；
  - **唇、齿与发丝**：唇纹质感、自然齿色（防染黄或漂死白）、发丝与背景自然过渡；
  - **真实皮肤毛孔梯度**：鼻梁/下颌较细滑、脸颊/口周肌理更丰富的天然差异；
  - **个体特征与年龄尊严**：标志性痣、合理岁月皱纹、成熟男性肌理及不同人种的原生肤色深浅。
- **禁忌清单**：
  - 严禁套用早期欧美印刷教材的固定白人 RGB/CMYK 肤色数值模板；
  - 严禁对人脸大面积拉正 `cameraRaw.clarity` 放大毛孔皱纹，或大幅拉负糊成蜡像塑料脸；
  - 严禁未加蒙版全局改动 `reds`/`yellows` 导致红唇发黄、眼白/白衣变色；
  - 严禁伪造当前引擎不支持的**频率分离、液化（严禁用 `edit.transform.warp` 冒充）、`High Pass`、表面模糊或 `Soft Light` 50% 灰层**。

---

## 卡片 1：光影结构先行（按浅 / 深肤色区分面部立体塑形）

---
id: subject.portrait.tonal-structure-first.001
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - create_checkpoint
  - layer.newAdjustmentLayer.curves
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.exposure
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.whites
  - cameraRaw.blacks
  - cameraRaw.pointCurve
  - cameraRaw.saturation
---

### 适用条件
- 所有人像后期（棚拍、自然光、逆光、不同深浅肤色）在正式校正肤色之前，需要先确立额头、鼻梁、颧骨受光面到下颌、眼窝阴影面的立体光影骨架时。

### 禁用与豁免
- Mode A 只读评片仅评估明暗体积，不执行修改；Mode B 机械指令禁止触发。
- 原图曝光与面部立体衰减已非常理想时，直接跳过影调塑形，保护原始光影。

### 观察证据
- 通过 `inspect_document` 判断面部是否发灰扁平，并按**肤色深浅区分立体塑形机制**：
  - **较浅肤色**：主要依赖柔和阴影衰减勾勒五官结构，核心风险是高光油亮死白或把阴影提太亮变成平光大饼脸；
  - **较深肤色**：高度依赖额头、颧骨、鼻梁与肩部受光面的高光反光建立体积感，切忌盲目压暗高光使其发闷发死。
- 通过 `analyze_image` 核查面部高光是否已大面积顶死 255，或深色头发/服装暗部是否糊成死黑。

### 推荐工具
- `create_checkpoint` 留底；独立 `layer.newAdjustmentLayer.curves`（复合通道温和塑形 + `layer.setProps` 调 `opacity`），或 Smart Object 上 `filter.cameraRaw`（`exposure`、`highlights`、`shadows`、`whites`、`blacks`、`pointCurve`），必要时配极轻负向 `cameraRaw.saturation` 抵消反差上升连带的橘红过冲。

### 操作顺序
1. 在意图卡中明确人像光影气质与需保护的眼神光、高光微纹理和有细节暗部。
2. 先立整体明暗结构：用温和 `cameraRaw.exposure`/`highlights`/`shadows` 或 `layer.newAdjustmentLayer.curves` 拉开受光面与阴影面层次；允许镜面眼神光局部逼近 255，但大面积受光皮肤必须留住细腻过渡。
3. **浅肤色策略**：温和收敛过亮油光区，保留下颌线、鼻翼与眼窝的自然阴影衰减，切勿猛拉 `shadows`。
4. **深肤色策略**：保护额头/颧骨高光面的通透亮度，如需提亮整体观感，优先温和抬升中间调与受光带，切忌把高光压平。
5. **先定反差再回调耦合饱和度**：RGB 下拉陡曲线会连带推高肤色红橘纯度；若反差定型后面部偏橘红，先微降 `cameraRaw.saturation` 再进入下一步肤色校准。

### 风险与典型失败
- **先调肤色后大改反差**：后续拉曲线立刻令调好的肤色发橘发红，被迫反复返工。
- **过度拉高 `shadows`**：抹掉五官立体衰减，并把面部暗部 8-bit 噪点翻出。
- **压暗深肤色高光**：令深肤色人物失去神采与雕塑光泽，显得灰暗发泥。

### 验证与停止条件
- `inspect_document` 缩略图下面部光线方向明确、体积感立体；
- `inspect_region` 1:1 检查额头/脸颊高光过渡与下颌阴影平滑无截断、皮肤微纹理完整即停止。

### 来源定位（书名 / 版本 / 章节）
- *Skin: The Complete Guide to Digitally Lighting, Photographing, and Retouching Faces and Bodies*（Lee Varis，第 2 版，©2010）：Chapter 2 *Beauty Light Variations for Dark-Skinned Subjects* / *Rembrandt Lighting*（L909–L935）、Chapter 3 *Zone System: Contrast and Tone* / *Keep Saturation in Mind*（L1242–L1391）、Chapter 4（L1673–L1676）。

---

## 卡片 2：结合光源与肤色多样性的偏色诊断（拒绝单一固定数值模板）

---
id: subject.portrait.contextual-cast-diagnosis.002
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.levels
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.temperature
  - cameraRaw.tint
---

### 适用条件
- 人像因钨丝灯、草地/彩墙环境反光、混合光源或数码红通道过冲出现可疑肤色偏色（发黄发绿、晒伤红、暗青发灰），需要结合现场光质与个体肤色自然校准时。

### 禁用与豁免
- **严格遵守现代校准第 5 条**：严禁无视人种肤色多样性、妆容、文化审美偏好（清透象牙 vs 暖润小麦 vs 健康深肤）及现场氛围光（夕阳金光、烛光、阴天清冷），把所有人脸套进固定 RGB/CMYK 数值模板。
- 用户明确要求特定冷暖氛围人像时，只消除病态偏色（如泛绿、发紫、死灰），保留氛围冷暖倾向。

### 观察证据
- 警惕肉眼“色彩恒常性”导致的偏色麻木：结合画面中已知中性参照（白衣、中性灰背景，避开腮红/口红与油光区）并跨**额头、颈部、手臂**多部位综合比对。
- 辨识三类典型异常：绿植/暖墙反光导致的**黄绿发蜡**；数码红通道过冲导致的**晒伤过红/发紫**；弱光阴影或深肤色缺暖导致的**暗青发灰**。

### 推荐工具
- 全局环境光源校正：`filter.cameraRaw`（`cameraRaw.temperature`、`tint`）或 `layer.newAdjustmentLayer.levels`（对可靠中性灰面用平均窗吸管校偏后调低 `opacity`）；
- 分明度精细纠偏：`layer.newAdjustmentLayer.colorBalance`（务必 `preserveLuminosity: true`）或分通道 `layer.newAdjustmentLayer.curves`（遵循红-青、绿-品红、蓝-黄对立色关系）。

### 操作顺序
1. 先区分“全局光源偏色”与“局部肤色异常”：若白衣、背景灰墙与皮肤同向偏色，优先用 `temperature`/`tint` 或中性灰参考做全局校正。
2. 按对立色逻辑小步微调：黄绿发蜡 → 温和加蓝微减绿；晒伤过红/偏紫 → 温和微加绿或微调色温避免红压倒暖黄；深肤色暗青发灰 → 适当补暖红去青，切忌硬加黄变成浑浊橄榄色。
3. 全程以额头、颈部与手臂中调肤色为准，同时核查眼白、牙齿与白衣是否被连带染偏。
4. 用 `layer.setProps` 适度回调校色层 `opacity`，保留现场真实环境光呼吸感。

### 风险与典型失败
- **机械套用固定白人肤色数值**：把清透浅肤修成发红“美黑”，或把健康深肤洗白失真。
- **只盯脸部不顾眼白与衣物**：面部变暖但白衬衫和眼白一起发黄发绿。

### 验证与停止条件
- 切回基准检查点重置视觉适应后再看成片：病态偏绿、晒伤红或死灰消除，脸/颈/手色相自然统一，眼白、牙齿与环境光关系可信即停止。

### 来源定位（书名 / 版本 / 章节）
- *Skin*（Lee Varis，第 2 版，©2010）：Chapter 3 *Neutral Color* / *Opponent Colors* / *The Family of Man* / *Cultural and Personal Color Bias*（L1292–L1325、L1467–L1550）。

---

## 卡片 3：先色相均匀去泛红，再空白顶层跨层点修保毛孔

---
id: subject.portrait.color-unify-before-blemish-retouch.003
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - create_checkpoint
  - layer.newAdjustmentLayer.hueSaturation
  - layer.layerMask.hideAll
  - layer.layerMask.revealSelection
  - layer.layerMask.edit
  - paint.stroke
  - select.colorRange
  - select.modify.feather
  - select.deselect
  - layer.new.layer
  - layer.renameLayer
  - layer.setProps
  - paint.spotHealing
  - paint.healingBrush
  - paint.cloneStamp
  - filter.cameraRaw
  - cameraRaw.hslHue
  - cameraRaw.hslSat
  - cameraRaw.hslLum
---

### 适用条件
- 人物脸颊、鼻翼、额头或颈部同时存在成片泛红/局部黄暗不均，以及临时性青春痘、小红点、碎发丝与需温和淡化的眼袋折痕，希望**最大限度保住真实毛孔纹理**时。

### 禁用与豁免
- 永久性个人特征（标志性美人痣、疤痕、长者皱纹）除非用户明确要求，默认保留；正常腮红、自然红唇与红色饰品必须通过蒙版完全排除。
- Mode B 仅清理用户明确指定的局部瑕疵，严禁擅自修全脸。
- **近似偏差声明**：PhotoCraft 的 `layer.newAdjustmentLayer.hueSaturation` 使用固定 `reds`/`yellows` 预设分段，无 Photoshop 彩虹色带自定义滑块窄裁功能，因此去红/去黄暗调整**必须搭配像素蒙版**精确限定在泛红或暗黄皮肤区，防止误伤嘴唇与正常红润气色。

### 观察证据
- 通过 `inspect_region` 1:1 区分“纯色彩不均（红斑/红血丝/口周黄暗）”与“物理凹凸瑕疵（痘点/杂发）”；先解决色相不均往往可化解大半视觉瑕疵，从而大幅减少后续像素涂抹对毛孔的破坏。

### 推荐工具
- **第一步（肤色均匀）**：独立 `layer.newAdjustmentLayer.hueSaturation`（`reds` 轻向橙黄移 `hue`、轻降 `saturation`、极微抬 `lightness`；局部发黄另起层调 `yellows`）+ `layer.layerMask.hideAll` + 软边白色 `paint.stroke`（或 `select.colorRange` + `select.modify.feather` + `layer.layerMask.revealSelection` 后擦除眼唇）；备选 `filter.cameraRaw` 的 `hslHue`/`hslSat`/`hslLum`；
- **第二步（无损点修）**：新建普通空白顶层 `layer.new.layer`（`{}`）+ `layer.renameLayer`，按场景选用 `paint.spotHealing`（`sampleAllLayers: true`）、`paint.healingBrush`（`sampleLayer: "currentAndBelow"` 或 `"all"`）与 `paint.cloneStamp`。

### 操作顺序
1. 先 `create_checkpoint` 留底；**先统一色相，再做像素点修**。
2. **局部去泛红/黄暗**：建 `hueSaturation` 调整 `reds`（切忌把 `lightness` 推高致皮肤发白发灰），立即 `layer.layerMask.hideAll` 并以低硬度中低流量白色 `paint.stroke` 仅刷出泛红脸颊/鼻翼/痘印；用 `inspect_effective_mask` 确认嘴唇、眼睛与红色衣物处于全黑保护，再用 `layer.setProps` 微调 `opacity`。
3. **空白顶层跨层点修**（切勿在背景底图直接涂改；跨层取样要求普通顶层工作层）：
   - 零星痘点：用 `paint.spotHealing`（`proximityMatch`/`contentAware`），笔刷 `size` 略大于瑕疵本身即可，避开发际线、眉毛与唇缘；
   - 紧贴高反差边缘（眉边、唇缘、发际线）：改用 `paint.cloneStamp` 防止修复画笔把深色毛发吸进皮肤；
   - 眼袋或较长碎发：单独再建一层空白层，用 `paint.healingBrush` 显式指定同质感干净皮肤 `source` 覆盖，随后立刻用 `layer.setProps` 将该层 `opacity` 下调至 `0.35–0.65`，放回部分自然折痕避免“假人感”。
4. 大面积清理须频繁变换 `source` 采样点，杜绝重复印章纹理。

### 风险与典型失败
- **未加蒙版全局动 `reds`**：把嘴唇、耳廓与健康腮红洗成惨黄病态色。
- **跳过色相统一直接大面积涂抹**：反复叠加修复/仿制画笔把毛孔糊成一片油泥。
- **100% 抹平眼袋**：人物瞬间显假像塑料蜡像，失去真实神态。

### 验证与停止条件
- `inspect_effective_mask` 证实嘴唇、眼周及红衣零误伤；
- `inspect_region` 1:1 检查皮肤色相均匀、真实毛孔颗粒连续无重复图案、眼袋经降不透明度后自然立体即停止。

### 来源定位（书名 / 版本 / 章节）
- *Skin*（Lee Varis，第 2 版，©2010）：Chapter 5 *Basic Image Repair* / *The Clone Stamp* / *Hue/Saturation Color Repair*（L1948–L2074）；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009）：Chapter 8 非破坏性空白顶层修复原则。

---

## 卡片 4：眼 / 唇 / 齿 / 发丝强制保护与柔光/蒙版暗沟柔化

---
id: subject.portrait.contour-soften-and-feature-protection.004
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.exposure
  - layer.layerMask.hideAll
  - layer.layerMask.revealAll
  - layer.layerMask.edit
  - paint.stroke
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.texture
  - cameraRaw.clarity
---

### 适用条件
- 需要温和淡化泪沟、法令纹或眉间深阴影折痕，同时 100% 保留皮肤毛孔与按人物年龄/性别设定的自然肌理，并严格保护眼睛、嘴唇、牙齿与发丝不受任何柔化或肤色调色波及时。

### 禁用与豁免
- 长者肖像中的岁月皱纹与成熟男性的阳刚肌理默认**不得抹平**，仅在必要时极轻柔和最突兀的深暗阴影线。
- 泛红发炎色斑应先走卡片 3 做色相统一，不可单靠提亮掩盖。
- **能力边界声明**：PhotoCraft 无原生 Dodge/Burn 笔刷，但已原生开放 `Soft Light`（50% 灰 `#808080` 严格恒等）与 `Luminosity` 混合模式（**仍严禁用 `Overlay` 冒充 50% 灰层**，否则会剧烈推高局部饱和度令皮肤发橘发脏）；本卡可选用“全黑像素蒙版包裹的温和 `curves`/`exposure` 提亮层（按需切 `Luminosity`）+ 极低流量软边白色 `paint.stroke`”，或“50% 灰 `Soft Light` 层极低流量涂抹”温和减淡暗沟，提亮幅度必须严格克制。

### 观察证据
- 通过 `inspect_region` 1:1 识别皱纹或眼袋显疲惫的真正成因：多数并非纹理本身，而是凹陷沟壑内一条细窄深暗带；同时核对眼白、虹膜、唇纹、牙齿、发丝与领口纹理，确认其处于受保护清单内。

### 推荐工具
- 暗沟温和提亮：`layer.newAdjustmentLayer.curves`（仅微抬中暗调弧度，不动 255 亮端）或极轻正向 `layer.newAdjustmentLayer.exposure` + `layer.layerMask.hideAll` + 低硬度（`0.0..0.15`）极低流量（`0.05..0.12`）白色 `paint.stroke` + `layer.layerMask.edit`（`feather`）+ `layer.setProps`（`opacity`）；
- 全局保护与极轻质感微调：`layer.layerMask.revealAll` + 黑色 `paint.stroke` 擦除眼唇齿发丝；谨慎评估极轻负向 `cameraRaw.texture`（严禁对皱纹皮肤推正 `cameraRaw.clarity` 或大幅拉负糊脸）。

### 操作顺序
1. **按人物语境落定修饰边界**：长者重在健康气色与眼神活力、保留皱纹；成熟男性重在去油光/泛红、留肌理；青年人像仅淡化疲惫暗影、守毛孔梯度。
2. **保护区全黑隔离**：任何涉及肤质柔化或面部调色的调整层/效果层，均通过像素蒙版用黑色 `paint.stroke` 彻底排除**眼睛、睫毛、眉毛、唇纹、牙齿与发丝轮廓**，并用 `inspect_effective_mask` 确认零覆盖。
3. **沿暗沟中心精准微提亮**：建温和提亮 `curves` 层后立即 `layer.layerMask.hideAll`，使用小半径、低硬度、极低流量白色 `paint.stroke` **严格沿泪沟/法令纹最深暗线轻扫**，切忌扫到旁边本已明亮的颧骨皮肤（否则会连亮边一起抬亮，反而加剧反差）。
4. **羽化与回调**：用 `layer.layerMask.edit` 轻加羽化，并用 `layer.setProps` 回调 `opacity`，保留 40%–60% 原生解剖立体过渡。

### 风险与典型失败
- **误用 `Overlay` 模拟柔光灰层**：导致眼下与法令纹周围饱和度骤升发橘发脏。
- **柔化层忘擦眼唇齿发丝**：整张人像瞬间发闷失焦、眼神浑浊无神。
- **笔刷过大过硬扫出暗沟**：留下明显发白发灰的条状亮痕。

### 验证与停止条件
- `inspect_effective_mask` 确认眼、唇、齿、发丝处于完全保护状态；
- `inspect_region` 1:1 下皮肤毛孔完整、暗沟柔和自然却未失去立体结构、无发白条痕与面部颈部割裂感即停止。

### 来源定位（书名 / 版本 / 章节）
- *Skin*（Lee Varis，第 2 版，©2010）：Chapter 5 *Basic Image Repair* / *Beauty Retouching* / *Subtle Retouching*（L1994–L2013、L2189、L2267、L2336–L2353）；Chapter 7（L3043、L3098）。

---

## 卡片 5：高 `sharpenMasking` 护肤锐化与防外缘“剪纸感”光晕

---
id: subject.portrait.masking-sharpen-anti-cutout.005
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - layer.duplicate
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenRadius
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
  - layer.layerMask.hideAll
  - layer.layerMask.edit
  - paint.stroke
  - layer.setProps
---

### 适用条件
- 人像所有曝光、肤色与点修完成后的最终清晰度收口阶段：需要提亮眼睛、睫毛、唇缘、首饰与发丝明锐度，同时绝不放大脸颊毛孔、细纹与皮肤噪点，并防止人物轮廓与浅色背景交界出现硬白/硬黑“剪纸感”光晕。

### 禁用与豁免
- 已严重机内过锐的手机直出图或柔焦梦幻风格人像，禁止叠加锐化。
- 若用户明确要求高反差粗砺纪实男性肖像，可适当放宽面部皮肤区屏蔽。
- **近似偏差声明**：原书采用 `Luminosity` 模式下的双层 USM / Smart Sharpen 或 `Refine Edge` 收缩轮廓蒙版消除“剪纸感”；PhotoCraft 不支持 `Luminosity` 模式、原生 USM/Smart Sharpen 及 `Refine Edge`，本卡改以 Smart Object `filter.cameraRaw` 的高 `sharpenMasking` + 手绘局部蒙版（仅显露内部焦点特征、刻意避开皮肤大面与人物最外侧背景轮廓）近似实现，且须压低 `sharpenAmount` 以防 RGB 8-bit 彩色锐化边。

### 观察证据
- 必须在 `inspect_region` 1:1 原分辨率下同时抽检三处：① 眼睛虹膜与睫毛；② 脸颊与眼角皮肤毛孔/细纹；③ 人物肩部、发丝与浅色背景交界外缘（检出是否有亮白/黑硬光晕或贴图“剪纸感”）。

### 推荐工具
- `layer.duplicate` + `layer.smartObjects.convertToSmartObject` + `filter.cameraRaw`（`sharpenRadius`、`sharpenDetail`、`sharpenMasking`、`sharpenAmount`）+ `layer.layerMask.hideAll` + 软边白色 `paint.stroke` + `layer.layerMask.edit` + `layer.setProps`。

### 操作顺序
1. **始终末置执行**：确认影调、肤色与瑕疵修复全部定型后再做锐化。
2. **按低频人像边缘设定 Camera Raw 四参数**：
   - 先定较宽低频半径 `cameraRaw.sharpenRadius`（`1.2–1.8`，避开细密毛孔，聚焦眼睫主轮廓）；
   - 低 `cameraRaw.sharpenDetail`（`10–25`，强化光晕抑制、防毛孔与噪点反噬）；
   - 高 `cameraRaw.sharpenMasking`（`60–85`，将锐化严格收敛到真实高对比边缘，屏蔽平坦皮肤与背景；高噪图慎防推到极端引发“波纹感”）；
   - 最后以克制 `cameraRaw.sharpenAmount`（常规参考 25–45，按 1:1 实测微调）收口。
3. **局部蒙版精准显露焦点、彻底避开外轮廓**：在独立锐化 Smart Object 层上调用 `layer.layerMask.hideAll`，用软边白色 `paint.stroke` **仅刷出眼睛、睫毛、眉毛、唇线、首饰与人物内部发丝**，刻意绕开脸颊/额头大面积皮肤以及人物最外缘与浅色背景的交界线，从源头杜绝“剪纸感”白黑边。
4. 用 `inspect_effective_mask` 检查蒙版柔和度（必要时 `layer.layerMask.edit` 增 `feather`），并以 `layer.setProps` 回调 `opacity`。

### 风险与典型失败
- **低 `sharpenMasking` + 高 `sharpenDetail` 全图强锐化**：瞬间把脸颊毛孔、细绒毛、细纹与暗部噪点锐成粗糙砂纸。
- **锐化人物对浅背景外轮廓**：形成生硬白/黑贴边，画面呈廉价抠图粘贴感。
- **未切 `Luminosity` 对红唇/亮饰过锐**：产生刺眼彩色光晕边与白点噪斑。

### 验证与停止条件
- `inspect_document` 常规视距与 `inspect_region` 1:1 双重检验：双眸清澈有神、皮肤柔和自然无锐化颗粒、人物外轮廓与浅背景衔接干净无光晕即停止。

### 来源定位（书名 / 版本 / 章节）
- *Skin*（Lee Varis，第 2 版，©2010）：Chapter 5（L2348）、Chapter 7 *Sharpening* / *Masking Multiple Layers for Sharpening*（L3041–L3232）；
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 3 章 *Sharpen-Faces*（L1649–L1726）、第 4 章 *Low-Frequency Edge Sharpening*（L3620–L3776）。

---

## 卡片 6：人像高阶禁区清单（频率分离 / 液化 / High Pass）

---
id: subject.portrait.unsupported-high-end-boundaries.006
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
- 当用户明确提出或参考商业人像教程要求执行以下技法时，立即触发本边界护栏：
  1. **频率分离磨皮**（Frequency Separation：高低频拆分 + `Apply Image` + `Linear Light`）；
  2. **液化瘦脸 / 瘦身 / 五官变形**（`Liquify`）；
  3. **高反差保留塑形或纹理强化**（`High Pass` + `Overlay`）；
  4. **表面模糊磨皮与人造皮肤纹理重建**（`Surface Blur` + `Add Noise` + `Emboss`）；
  5. **通道混合器 / `Blend If` + `Luminosity` 肤色改造**。

### 禁用与豁免
- **硬禁令（无豁免）**：
  - 严禁调用 `edit.transform.warp` 或 `edit.transform` 非等比拉伸冒充 `Liquify` 瘦脸/修身材（会连带扭曲背景与头身比例）；
  - 严禁调用整层 `filter.blur.gaussianBlur` 冒充频率分离低频磨皮或 `Surface Blur`（高斯模糊无边缘保持阈值，必然糊化五官并产生严重光晕与蜡像感）；
  - 严禁编造 `Luminosity`、`SoftLight`、`LinearLight`、`High Pass`、`Apply Image`、`Blend If` 等未受控能力。

### 观察证据
- 核对 `generated/capability-index.json` 的 `pipeline_constraints.unsupported_notable`（或调用 `search_commands` / `describe_command` 实时核实），确认上述滤镜与混合模式均不在 PhotoCraft CLI `0.10.0` 受控能力内。

### 推荐工具
- `inspect_document` 核实当前需求后如实告知边界；若用户需要外部专业工具完成液化或频率分离，先在 PhotoCraft 完成影调、偏色与无损点修，再调用 `pause` + `handoff` 导出可编辑 `.pcraft` 移交人工处理，完成后用 `resume` 接回。

### 操作顺序
1. 识别需求是否触及频率分离、液化、High Pass、表面模糊或通道混合器。
2. 诚实透明地向用户说明 PhotoCraft 当前不支持该能力，绝不暗中降级为破坏性网格变形或整脸高斯模糊。
3. 给出清晰二选一路径：
   - **路线 A（PhotoCraft 原生/近似替代）**：若真实诉求是干净皮肤、去泛红与柔化眼袋，改用卡片 3（色相均匀 + 空白顶层点修）与卡片 4（暗沟蒙版柔化）；
   - **路线 B（外部接力）**：在 PhotoCraft 完成基础影调与去偏色后，通过 `pause` → `handoff` 交由外部软件执行液化/频率分离，完成后 `resume` 继续收口。

### 风险与典型失败
- 用 `edit.transform.warp` 硬推脸部/腰线，导致门框背景弯曲与人物比例怪异；
- 用整层 `gaussianBlur` 假磨皮导致五官发虚、发际线出现灰白光晕；
- 盲目发送引擎拒绝的非法混合模式或滤镜命令造成流程中断。

### 验证与停止条件
- 会话中零非法命令尝试、零伪液化/伪磨皮操作；用户已明确知晓引擎边界并选定替代路线或交接流程即停止。

### 来源定位（书名 / 版本 / 章节）
- *Skin*（Lee Varis，第 2 版，©2010）：Chapter 4（L1593–L1768）、Chapter 5 *Skin Smoothing* / *High Pass* / *Liquify*（L2069–L2439）、Chapter 7（L3233–L3293）；
- 仓库能力真值：`generated/capability-index.json`（`pipeline_constraints.unsupported_notable`）。
