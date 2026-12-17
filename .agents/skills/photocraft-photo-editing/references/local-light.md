# 局部光影塑造参考（Local Light & Contrast）

> [!IMPORTANT]
> **【引擎硬约束声明】**
> PhotoCraft `0.10.0`（RGB 8-bit）的 `layer.setProps` 与 `layer.new.layer` 放行 9 种已实测混合模式：`Normal` / `Multiply` / `Screen` / `Overlay` / `Soft Light` / `Darken` / `Lighten` / `Color` / `Luminosity`（实测 50% 灰 `#808080` 在 `Soft Light` 下严格恒等，支持原生柔光塑光与 `Luminosity` 明度解耦）。引擎仍**没有** `Linear Light`、原生 Dodge/Burn 减淡加深画笔、ACR 渐变/径向滤镜/调整画笔、Photoshop 原生 `Shadow/Highlight`（半径/色调宽度）与 `Blend If` 混合颜色带，以及外部光线笔刷和镜头光晕滤镜。
> 本参考融合 Barnbaum（《摄影的艺术》）、李涛（《数码摄影后期高手之路》）与 Margulis（《Photoshop 修色圣典（第 5 版）》）的局部塑光思想，将全部局部控光需求转译为 PhotoCraft 原生非破坏性工具链，并明确标出近似偏差与 RGB8 风控红线。

## 一、局部塑光需求 → PhotoCraft 非破坏性转译对照表

| 经典局部控光需求 | 原书传统做法（当前引擎不存在或受限） | PhotoCraft 推荐非破坏性实现 | 能力等级 | 关键偏差与风控提示 |
|---|---|---|---|---|
| **大光比分区控反差**（亮天空 + 暗地面） | 局部多次暗房曝光 / 多重影调蒙版 | 独立分区 `layer.newAdjustmentLayer.curves` + `select.sky` / `select.colorRange` + 大羽化像素蒙版 | `Native` | 每次 `select.colorRange` 前须 `select.deselect`；用 `inspect_effective_mask` 与 1:1 交界防光晕 |
| **ACR 渐变滤镜**（中灰渐变压天空/压前景） | Camera Raw Graduated Filter | 边缘 `select.rect` 或 `select.sky` + 大半径羽化（`select.modify.feather` 或 `layer.layerMask.edit`）→ `exposure` / `curves` / `photoFilter` | `Approximate` | 不可在 Smart Filter Mask 上依赖羽化（引擎忽略其 `feather` 标志）；统一挂在调整层蒙版上 |
| **ACR 径向滤镜**（局部椭圆聚光/压暗边角） | Camera Raw Radial Filter | `select.rect(ellipse: true)` 或 `layer.vectorMask.add` 椭圆/多边形 + `layer.vectorMask.edit` 高羽化（最高 1000 px）→ `curves` / `exposure` / `colorBalance` | `Approximate` | 矢量蒙版羽化实时可调且零画质损耗，但须确保锚点与手柄均为画布内整数 |
| **ACR 调整画笔 / 原生 Dodge & Burn** | 减淡/加深笔刷、50% 灰 `Soft Light` 层涂黑白 | 路径 A：独立“压暗层”与“提亮层”（`curves` 或 `exposure`，可切 `blend: "Luminosity"` 保护色彩）+ `layer.layerMask.hideAll` + 低流量柔边 `paint.stroke(target: "mask")` + `layer.layerMask.edit(feather)`；路径 B：`layer.new.layer(mode: "Soft Light")` 填 `#808080` 后以低流量柔边 `#ffffff`/`#000000` 涂抹 | `Native` / `Approximate` | 已原生支持 `Soft Light` 与 `Luminosity`；严禁在 `Normal` 模式下过度拉亮/压暗导致 RGB 彩度漂移 |
| **柔光微增反差塑形** | 50% 灰 `Soft Light` 叠光 | 直接使用 `layer.new.layer(mode: "Soft Light")` 或调整层 `layer.setProps(blend: "Soft Light")` + 低 `opacity` 控制柔光反差 | `Native` | 切忌滥用更陡峭的 `Overlay` 导致肤色发焦、饱和度暴冲与端点剪切 |
| **局部阴影/高光解绑** | Shadow/Highlight（可调半径与色调宽度）/ 反相单通道 `Overlay` | 小剂量 `filter.cameraRaw`（`highlights`/`shadows`）+ 局部 `select.colorRange` 大羽化蒙版 `curves` | `Approximate` | 严禁猛拉 `highlights`/`shadows` 制造伪 HDR 灰晕；压暗高光细纹必须配合大羽化防压闷 |
| **逆光漫射暖光晕** | 外部光束笔刷 / 镜头光晕滤镜 / 径向模糊 | 空白顶层 `layer.new.layer` + 柔边 `paint.stroke` 光核 → 智能对象 `filter.blur.gaussianBlur` 散射 → `blend: "Screen"` 低不透明度 + `layer.createClippingMask` 挂 `hueSaturation` 调光色 | `Approximate` | 仅适合营造空气漫射柔光晕，不可承诺生成物理多片镜头鬼影或锐利丁达尔射线束 |

## 二、标准化决策卡（7 张）

---
id: local-light.local-vs-global-contrast.001
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - select.deselect
  - select.sky
  - select.colorRange
  - select.modify.feather
  - layer.newAdjustmentLayer.curves
  - layer.layerMask.revealSelection
  - layer.layerMask.edit
---
### 适用条件
画面呈现摄影后期最典型的大光比困局：**整体反差过大，但亮区内部与暗区内部各自却平淡发闷**（例如过亮但缺乏云层立体感的天空配阴暗扁平的地面，或明亮窗外景致配灰平昏暗的室内）。

### 禁用与豁免
- 若全图反差本来均衡、主体影调已清晰跳出，严禁无谓拆分多套局部曲线叠加，徒增接缝光晕与 8-bit 断层风险。
- 若亮暗交界呈极细碎棋盘状、难以避免边界溢出，禁止硬切选区强分两半，应改用柔和的亮度范围选区（`select.colorRange`）加大羽化并克制单步幅度。

### 观察证据
`inspect_document` 显示高光大区与阴影大区存在悬殊亮度落差，而分别审视亮区内部与暗区内部时，两者均呈现缺乏明暗起伏的平坦灰调；若直接降全局对比度或猛拉全局高光/阴影，虽拉近了天地距离，却会让地面发脏发泥泞、天空变灰失去通透感。

### 推荐工具
分区定位：`select.deselect`（每次 `select.colorRange` 前必用）、`select.sky`、`select.colorRange`（`highlights` / `midtones` / `shadows`）；边缘过渡：`select.modify.feather`、`layer.layerMask.revealSelection`、`layer.layerMask.edit`；独立塑调：分别为不同大区创建专属 `layer.newAdjustmentLayer.curves`；核验：`inspect_effective_mask`、`inspect_region`。

### 操作顺序
1. **确立铁律——局部反差优先于全局妥协**：放弃靠降低全局对比度把大光比硬塞进画面的做法，转为分别为每个主要分区建立鲜活的内部层次。
2. **先立主体分区的内部反差**：针对画面核心地面或室内主体建立选区与羽化像素蒙版，挂载第一层 `layer.newAdjustmentLayer.curves`，拉出干净、有生命力的局部明暗起伏。
3. **再立高光大区的独立层次**：使用 `select.sky`（或先 `select.deselect` 再 `select.colorRange` 取 `highlights`）隔离亮区，新建第二层 `layer.newAdjustmentLayer.curves` 并套羽化蒙版——在压低其整体亮度使天地光比协调的同时，保持甚至微增云层/亮部内部的曲线斜率，绝不把亮区压成死灰一块。
4. **验证过渡并微调融边**：用 `inspect_effective_mask` 校验两套蒙版边界过渡是否自然衔接，必要时通过 `layer.layerMask.edit` 调节 `feather`/`density`，再以 `inspect_region` 1:1 巡检天际线、山脊、树梢与窗框交界。

### 风险与典型失败
- **全局降反差导致全图变脏**：为了迁就亮部而牺牲全局对比，结果地面泥泞、天空死灰。
- **交界线出现黑晕或白边**：羽化半径与天际线/山脊锐度不匹配，压暗天空时把山顶连带压黑一圈。
- **忘记 `select.deselect`**：带着上一分区选区直接跑 `select.colorRange`，导致新选区被旧选区裁切错位。

### 验证与停止条件
`inspect_effective_mask` 确认各分区蒙版覆盖准确、过渡平滑；`inspect_region` 1:1 确认交界处无光晕无硬线；缩略图下亮区与暗区既各自保有鲜活内部反差、整体光比又自然可信时即停止。

### 来源定位（书名 / 版本 / 章节）
《摄影的艺术》（Bruce Barnbaum，人民邮电出版社 2012 年第 1 版 / Rocky Nook 2011 修订版），第 4 章《视觉化 · 第四步》L1180–L1183、第 10 章《扩印 · 局部反差和整体反差的选择》L2685–L2693、L3001–L3016、第 13 章 L4157。

---
id: local-light.negative-space-focus.002
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.exposure
  - layer.newAdjustmentLayer.brightnessContrast
  - layer.newAdjustmentLayer.colorBalance
  - layer.layerMask.revealAll
  - layer.layerMask.hideAll
  - layer.layerMask.edit
  - layer.vectorMask.add
  - layer.vectorMask.edit
  - paint.stroke
  - layer.setProps
  - compare_last_edit
---
### 适用条件
原片受光平淡、前景或边角杂物过于明亮抢夺视线，用户希望强化“主体聚焦”“空间立体感”“光线路径”或戏剧性视线引导时使用。

### 禁用与豁免
- **尊重平光与极简美学豁免**：纪实平光、高调极简静物或德系平光建筑明确要求均衡素净时，严禁强行压暗四周制造廉价聚光灯效果。
- **严禁违背原片物理阴影方向**：当原片已有明确右侧硬影时，禁止在左侧硬造高光光路导致光影逻辑穿帮。
- **引擎边界声明（`Approximate`）**：PhotoCraft 无外部光路笔刷，但已原生支持 `Soft Light`、`Luminosity` 与 `Color` 混合模式；本卡通过“压暗环境的调整层（按需切 `Luminosity` 控色）+ 大羽化矢量/像素蒙版留出主光路 + 独立冷暖体块塑造”实现可控非破坏性塑光。

### 观察证据
用 `inspect_document` 辨明原片真实光源方位（顺光/侧光/顶光/窗光）及干扰视线的次要亮区（亮前景、白角、抢戏亮背景），在意图卡中规划清晰的视觉推进路径（如“沉稳暗前景 → 受光亮主体 → 收束暗背景”）。

### 推荐工具
环境负空间压暗：`layer.newAdjustmentLayer.curves`（温和下凹）、`exposure`（负 EV）或 `brightnessContrast`；释放主光路：`layer.vectorMask.add` + `layer.vectorMask.edit`（大半径 `feather`）或 `layer.layerMask.revealAll` + 低流量柔边 `paint.stroke(target: "mask", color: "#000000")`；主体冷暖塑形：`layer.layerMask.hideAll` + `layer.newAdjustmentLayer.colorBalance`；整体收放：`layer.setProps(opacity)`。

### 操作顺序
1. **先压暗负空间，建立暗部舞台**：光感来自暗环境的衬托而非一味拉亮主体。先新建负向 `curves` 或 `exposure` 调整层，将周边无关前景、杂乱背景与明亮边角适度压沉。
2. **顺光源方向释放主光路**：在上述压暗层上添加大羽化反向矢量蒙版（`layer.vectorMask.add` 沿光线入射路径框定主体光区并设 `path.inverted: true` + `layer.vectorMask.edit` 高 `feather`），或挂载 `layer.layerMask.revealAll` 后用大尺寸柔边低流量 `paint.stroke`（`#000000`）柔和擦出主体受光通道。
3. **雕琢主体受光暖 / 背光冷的体积感**：针对核心主体（如雪峰受光面、建筑向阳立面、人像受光侧脸），新建独立轻提亮层配微暖 `colorBalance`；对背光面或远景层次建轻压暗层配微冷倾向，拉开立体厚度与空气纵深。
4. **缩略图检查视线落点**：回到全图预览确认干扰亮区已退居次席；若暗角或光束边界隐约可见，用 `layer.layerMask.edit` / `layer.vectorMask.edit` 进一步加大 `feather` 或用 `layer.setProps` 降低该层 `opacity`。

### 风险与典型失败
- **聚光灯贴片假感**：蒙版羽化半径太小或压暗幅度过重，主体四周出现一圈生硬的“探照灯边缘”。
- **环境压暗导致色彩变脏发闷**：RGB 模式下大幅拉低曲线会连带推高暗部彩度，需要严控幅度并配合检查色彩纯净度。
- **反物理造光**：与原图地面投影、物体高光方向矛盾，让观者一眼察觉虚假修饰。

### 验证与停止条件
`inspect_effective_mask` 确认光路衰减宽阔平缓，`compare_last_edit` 与 `inspect_document` 缩略图下主体自然成为第一视觉落点，`inspect_region` 1:1 确认受光高光未溢出、过渡无色带无晕边即停止。

### 来源定位（书名 / 版本 / 章节）
《数码摄影后期高手之路》（李涛），Ch 10.9（L5280–L5285、L5348–L5391）、Ch 16.1（L7157–L7161）、Ch 16.4（L7222–L7253，外部光线笔刷转译为羽化矢量/像素蒙版）；《摄影的艺术》（Bruce Barnbaum），第 10 章边角压暗与视线聚焦原则。

---
id: local-light.feathered-dodge-burn.003
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.exposure
  - layer.layerMask.hideAll
  - layer.layerMask.edit
  - paint.stroke
  - layer.setProps
  - layer.newAdjustmentLayer.vibrance
---
### 适用条件
相机单一曝光导致局部过亮干扰主体、暗部因距离光源衰减（平方反比律）丢失关键层次，或需要如传统暗房“遮挡与加光（Dodge & Burn）”般做精细局部明暗微调、重建自然人眼观感时使用。

### 禁用与豁免
- **引擎能力说明（`Approximate`）**：PhotoCraft 无原生 Dodge/Burn 笔刷，但已实测原生开放 `Soft Light`（`#808080` 严格恒等）与 `Luminosity` 混合模式；本卡首选“全黑蒙版 `curves`/`exposure` 调整层（按需切 `blend: "Luminosity"` 保护原色）+ 低流量柔边 `paint.stroke` 绘制蒙版 + `layer.layerMask.edit` 羽化”，亦可使用 `mode: "Soft Light"` 的 50% 灰层柔光微调。若保持 `Normal` 模式，压暗会增饱和、提亮会降饱和，幅度稍大时须切 `Luminosity` 或配轻度 `vibrance` 修正。
- **严禁消除自然光比**：即使过渡完全无痕，也禁止把背光面提亮到超过受光面，或把室内暗区拉亮到与窗外直射阳光同亮。
- 主体与背景明暗层次本来清晰自洽时，禁止画蛇添足做无意义减淡加深。

### 观察证据
`inspect_document` 检出抢戏的次要浅色物体（亮度高于或等同主体）或因光源平方反比衰减而过沉的细节区域；减淡/加深的唯一动因是**重建视线秩序与自然光感**，绝非把画面拉平。

### 推荐工具
减淡层（Dodge）与加深层（Burn）**分建两层**：首选 `layer.newAdjustmentLayer.curves`（可兼顾局部反差斜率）或微幅 `layer.newAdjustmentLayer.exposure`；蒙版起手用 `layer.layerMask.hideAll`，绘形用 `paint.stroke`（`target: "mask"`, `hardness: 0`, `flow: 0.10–0.25`, `#ffffff` 显露 / `#000000` 擦回）；柔边用 `layer.layerMask.edit(feather)`；微调总强度用 `layer.setProps(opacity)`；RGB 彩度补偿按需挂 `layer.newAdjustmentLayer.vibrance`。

### 操作顺序
1. **明确标注减淡区与加深区**：对照意图卡确定需要轻提以吸引视线的局部，以及需要轻压退后的干扰物。
2. **分建独立双层并全黑隐藏**：分别新建 `Dodge`（轻抬中段曲线或微正 EV）与 `Burn`（轻压中段曲线或微负 EV）两层调整层，并对两层分别执行 `layer.layerMask.hideAll`。
3. **模拟暗房“移动卡纸”分层轻涂**：使用大尺寸、`hardness: 0`、低 `flow`（`0.1–0.25`）的 `paint.stroke`（`target: "mask"`, `#ffffff`）在目标区多次轻刷叠出柔和渐变；若某处涂过头，切换 `#000000` 轻擦退回。
4. **追加羽化并核查有效覆盖**：通过 `layer.layerMask.edit` 施加适量 `feather` 彻底消弭笔触痕迹，调用 `inspect_effective_mask` 确认无生硬块斑。
5. **总控不透明度与彩度补偿**：回到全图检查，只要一眼能看出“这里刷亮/刷暗过”，立即通过 `layer.setProps` 下调该层 `opacity`；若压暗处色彩发浓发闷或提亮处发白发淡，挂轻度 `vibrance` 微调恢复自然材质。

### 风险与典型失败
- **涂抹斑块与轮廓镶边**：画笔过硬、流量过大或沿物体边缘草率扫过，留下脏黑晕团或白边。
- **假 HDR 扁平感**：无节制提亮背光暗部，抹除物体体积与光影纵深。
- **RGB8 彩度漂移**：在 `Normal` 模式下强行大幅压暗或提亮而未切换 `Luminosity` 模式，导致肤色灰白或暗部偏浓发焦。

### 验证与停止条件
经 `inspect_effective_mask`（覆盖柔和连续）→ `inspect_region`（1:1 无笔触斑块、无轮廓渗色）→ `inspect_document`（视线自然锁定主体、光向完全自洽）核验，满足“足以引导视线，但无人察觉修改动作本身”即停止。

### 来源定位（书名 / 版本 / 章节）
《摄影的艺术》（Bruce Barnbaum），第 5 章《光线 · 平方反比律》L1377–L1396、第 10 章《扩印 · 遮挡和加光》L2634–L2738、第 11 章《图层蒙版与实践注意事项》L3732–L3768、第 13 章 L3902–L3929、第 14 章 L4300–L4311。

---
id: local-light.acr-local-tools-translation.004
support: Approximate
capability_refs:
  - inspect_document
  - inspect_effective_mask
  - inspect_region
  - select.sky
  - select.rect
  - select.lasso
  - select.colorRange
  - select.modify.feather
  - select.deselect
  - layer.newAdjustmentLayer.exposure
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.photoFilter
  - layer.layerMask.revealSelection
  - layer.layerMask.hideAll
  - layer.layerMask.edit
  - layer.vectorMask.add
  - layer.vectorMask.edit
  - paint.stroke
---
### 适用条件
大光比风光、建筑或混合光场景中，需要完成传统 Camera Raw 工作流里由**渐变滤镜、径向滤镜、调整画笔**承担的分区曝光与局部冷暖平衡任务。

### 禁用与豁免
- **引擎近似声明（`Approximate`）**：PhotoCraft 的 `filter.cameraRaw` 仅提供 49 个全局公开字段，**不支持** ACR 渐变滤镜、径向滤镜与调整画笔；本卡将其严格转译为“带羽化像素/矢量蒙版的调整层”。
- **严禁在 Smart Filter Mask 上依赖羽化模拟渐变或径向滤镜**：`effective_masks.py` 实测引擎会忽略智能滤镜蒙版的 `feather` 标志，大羽化局部渐变必须落在调整层的像素蒙版或矢量蒙版上。
- 一次全局调整即可达成平衡的照片，禁止机械堆砌多层局部模拟滤镜。

### 观察证据
用 `inspect_document` 划分需要独立干预的大区（过亮天空、欠曝前景、暖色受光主体、冷色远山/阴影），区分边界是规则地平线、椭圆光斑还是不规则轮廓；每建一层蒙版均须用 `inspect_effective_mask` 核验过渡带宽。

### 推荐工具
三类 ACR 局部工具的一一转译方案：
1. **替代渐变滤镜**：`select.sky` 或覆盖画幅边缘的 `select.rect` + 大半径 `select.modify.feather` / `layer.layerMask.edit(feather)` → 挂 `exposure` / `curves` / `photoFilter`；
2. **替代径向滤镜**：`select.rect(ellipse: true)` 或 `layer.vectorMask.add` 闭合多边形/曲线 + `layer.vectorMask.edit(feather)` → 挂 `curves` / `exposure` / `colorBalance`；
3. **替代调整画笔**：`layer.layerMask.hideAll` + `paint.stroke(target: "mask", hardness: 0, flow: 0.1–0.2)` 分多层渐进淡涂。

### 操作顺序
1. **全局定基后再局部**：先在全局层建立基本白平衡与基础影调，仅把全局无法兼顾的区域交由局部蒙版层处理。
2. **天空压暗遵循“先平滑减曝、再微调冷暖”**：用大羽化天空蒙版配合 `exposure` / `curves` 均匀拉出云层层次，再辅以轻度 `photoFilter`（如 `cooling80`/`coolingLBB`）或 `colorBalance`；切忌只靠全局猛降蓝色明度把天空压成死灰块。
3. **塑造受光暖与背光冷的空气透视**：对受光主体区域以径向/大羽化蒙版微提曝光并加微量暖调；对远山或背阴区以柔边低流量蒙版微降曝光并带轻微冷蓝，拉出景深空间感。
4. **保持渐变滤镜的“顺边延伸”意识**：压暗天空或前景的羽化过渡应从画幅边缘平滑过渡至主体外沿，避免一条直线生硬横斩过山峰尖顶或高层建筑。

### 风险与典型失败
- **直线硬切主体**：用矩形模拟渐变滤镜时羽化过小或压太低，把伸入天空的塔尖、树冠上半截齐刷刷压黑。
- **单笔满流量死刷**：模拟调整画笔时 `flow` 设 1.0 或硬度过高，留下生硬笔触边界。
- **分区跨度违背自然渐变**：亮部压得比暗部更暗，造成“倒置光比”假感。

### 验证与停止条件
`inspect_effective_mask` 确认各局部蒙版过渡平滑无硬切线、未误覆保护对象，`inspect_region` 1:1 检查天际线与受光/背光交界无光晕且暗部噪点可控即停止。

### 来源定位（书名 / 版本 / 章节）
《数码摄影后期高手之路》（李涛），Ch 6.2.2（L3545–L3695，渐变滤镜边缘边界意识与低流量分层刷法）、Ch 10.9（L5311–L5368）；对齐本仓库 `effective_masks.py`（L127–L148）与 `generated/capability-index.json`。

---
id: local-light.mask-justification-anti-flattening.005
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - select.deselect
  - select.sky
  - select.colorRange
  - select.modify.feather
  - layer.newAdjustmentLayer.curves
  - layer.layerMask.revealSelection
  - layer.layerMask.hideSelection
  - layer.layerMask.edit
  - filter.cameraRaw
  - cameraRaw.highlights
  - cameraRaw.shadows
  - layer.setProps
---
### 适用条件
判断何时才真正值得启用局部蒙版（避免“为了用蒙版而用蒙版”的剪贴画灾难），以及在局部压暗高光纹理、松绑明暗极端反差时，如何通过**小剂量 `highlights`/`shadows` + 大羽化蒙版**防止把细节反向压平发闷。

### 禁用与豁免
- **严禁为全局色偏单抠主体调色**：若整张照片普遍偏绿或偏红，单把人物或动物抠出来校正颜色，会让主体像剪贴画一样突兀悬浮在偏色背景中；全局色偏必须全局先正。
- **严禁用 `shadows` 硬救严重整体欠曝**：白场远未到位的整体欠曝图应先修正全局曝光与白场，否则强拉 `shadows` 只会在 8-bit 暗部炸出大片脏灰噪点。
- **引擎近似声明（`Approximate`）**：Margulis 原书使用的 Photoshop `Shadow/Highlight`（可独立控“色调宽度”与“模糊半径”）和反相模糊单通道 `Overlay` 在 PhotoCraft 中均不支持；本卡以小剂量 `filter.cameraRaw`（`highlights`/`shadows`）+ 大羽化 `select.colorRange` 蒙版 `curves` 近似，必须严格盯紧边缘晕带与细节立体感。

### 观察证据
开局用 `inspect_document` 检查是否存在无法由单一全局曲线解决的局部冲突；启用压暗高光蒙版后，必须用 `inspect_region` 1:1 对比高光材质（石雕纹路、反光木纹、云层暗面）是否变得平灰发闷，而非只看整体亮度变暗。

### 推荐工具
小剂量端点松绑：`filter.cameraRaw`（`cameraRaw.highlights`、`cameraRaw.shadows`）；分区大羽化调整：`select.deselect` + `select.sky` / `select.colorRange` + `select.modify.feather` + `layer.layerMask.revealSelection` / `hideSelection` + `layer.layerMask.edit(feather, density)` + `layer.newAdjustmentLayer.curves`；强度收放：`layer.setProps`。

### 操作顺序
1. **先过“蒙版合理性四问”**：仅当满足四类正当理由之一时才开局规划蒙版——（1）双光源色偏冲突（如室内钨丝灯 + 窗外冷天光）；（2）局部刺眼反光需单独抑制；（3）明确局部改色需求；（4）天空、自然植被、人像肤色三类记忆色需与其余画面差异处理。
2. **优先小剂量 `cameraRaw.highlights` / `shadows` 松绑**：若机内高反差把高光或暗部挤压过紧，在 Smart Object 上以克制幅度（通常 `±15` 至 `±35`）轻度释放层次，绝不企图一步拉满救死图。
3. **压暗高光纹理遵循“大羽化防压闷”铁律**：
   - 当用 `select.colorRange(highlights)` 选出高光区并压暗 `curves` 时，若蒙版死贴像素、羽化过窄，调整层只会把亮峰压暗而不碰紧邻暗纹，反而把石雕/木纹/雪面细节**彻底压平发闷**！
   - 必须通过 `layer.layerMask.edit(feather)` 或 `select.modify.feather` 赋予足够大的羽化半径，使整片反光结构作为一个宏观块面被共同压下，从而同时保住高光区内部的微反差立体感。
4. 用 `inspect_effective_mask` 校验蒙版柔和度，再以 `inspect_region` 1:1 复核材质微反差与交界处无粗晕带。

### 风险与典型失败
- **高光蒙版贴边过锐导致细节发灰发闷**：压完高光后高光区看似不爆了，但纹理立体感彻底消失，像蒙了一层脏灰膜。
- **剪贴画脱节**：为全局偏色或轻度曝光问题强行抠主体单调，导致主体与背景色彩气氛割裂。
- **猛拉 `highlights`/`shadows` 产生廉价 HDR 脏晕**：明暗大交界出现宽黑/白光晕，暗部 8-bit 噪点成片恶化。

### 验证与停止条件
`inspect_effective_mask` 显示大羽化覆盖包裹整个反光/高光块面而非碎片化贴像素；`inspect_region` 1:1 确认高光细部纹理立体干净、无灰闷感且边界无粗光晕即停止。

### 来源定位（书名 / 版本 / 章节）
《Photoshop 修色圣典（第 5 版）》（Dan Margulis），第 1 章 §1.4（L1040–L1050，为使用蒙版找理由）、第 18 章 §18.1–18.5、§18.10–18.11（L10152–L10310、L10505–L10535，小剂量阴影/高光与大模糊防压闷原理）、第 19 章 §19.1–19.2、§19.7（L10568–L10641、L10802–L10826）。

---
id: local-light.ambient-glow-screen-clip.006
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - compare_last_edit
  - layer.new.layer
  - paint.stroke
  - layer.smartObjects.convertToSmartObject
  - filter.blur.gaussianBlur
  - layer.smartFilter.setParams
  - layer.setProps
  - layer.newAdjustmentLayer.hueSaturation
  - layer.createClippingMask
  - layer.releaseClippingMask
  - layer.layerMask.revealAll
  - layer.layerMask.edit
---
### 适用条件
逆光人像、日出日落风光或窗光场景中，原片已有明确光源入口，用户希望适度增强柔和的“暖色光晕 / 空气漫射光感”以烘托氛围时使用。

### 禁用与豁免
- **引擎近似声明（`Approximate`）**：PhotoCraft 不支持外部 `.abr` 光束笔刷、外部素材合成、镜头光晕渲染滤镜与径向/动感模糊；本卡仅能以高斯散射 + `Screen` 近似营造柔和漫射空气光晕，**严禁向用户承诺生成锐利丁达尔光束或多片物理镜头鬼影**。
- 阴天均匀漫射光或完全缺乏光源入口的封闭室内场景，禁止凭空硬叠加刺眼暖光斑。

### 观察证据
通过 `inspect_document` 确定原片光源入口坐标（太阳边沿、窗口、树梢透光隙）及现场光线色温（日出日落偏金橙暖黄，高角度日光偏淡暖白），并确认光晕落点周围暗部反差充足，不会被加色提亮直接冲成死白一片。

### 推荐工具
独立承载层：`layer.new.layer`；柔边光核：`paint.stroke(target: "pixels", hardness: 0)`；可控散射：`layer.smartObjects.convertToSmartObject` + `filter.blur.gaussianBlur` + `layer.smartFilter.setParams`；加色叠加：`layer.setProps(blend: "Screen", opacity: 0.15..0.40)`；独立光色校准：`layer.newAdjustmentLayer.hueSaturation` + `layer.createClippingMask`（如需解除则 `layer.releaseClippingMask`）；避让主体：`layer.layerMask.revealAll` + `paint.stroke(target: "mask")` + `layer.layerMask.edit`。

### 操作顺序
1. **顶层新建独立光晕层**：调用 `layer.new.layer` 创建空白像素层（如命名为 `AmbientGlow`），确保底层像素零污染。
2. **在光源入口绘制低硬度光核**：调用 `paint.stroke`（`target: "pixels"`, `hardness: 0`, 低 `flow` 如 `0.25–0.45`, 大 `size`），选用与现场色温相近的淡暖白/浅金色（如 `#ffe6b8`）顺着光源入口轻画柔和光核。
3. **转智能对象并施加大半径高斯模糊散射**：确认无活动选区后执行 `layer.smartObjects.convertToSmartObject`，挂载较大半径的 `filter.blur.gaussianBlur`（让笔触轮廓彻底消融进空气漫射），按视觉衰减用 `layer.smartFilter.setParams` 微调半径。
4. **切换 `Screen` 并克制不透明度**：利用滤色模式屏蔽黑色、仅线性柔和加亮非黑像素的特性，调用 `layer.setProps` 设为 `blend: "Screen"`，将 `opacity` 压低至温和区间（通常 `0.15–0.40`）。
5. **剪贴蒙版精准对齐现场光色 + 局部避让**：在光晕层正上方新建 `layer.newAdjustmentLayer.hueSaturation` 并立即执行 `layer.createClippingMask`（使其仅作用于紧邻下方的光晕层，绝不污染整图），微调色相与饱和度令光晕色温与现场光线浑然一体；若光晕冲淡了主体面部或关键暗部反差，为光晕层添加 `layer.layerMask.revealAll` 并用低流量黑色笔触加 `layer.layerMask.edit(feather)` 轻擦收边。

### 风险与典型失败
- **色温脱节产生贴图违和**：冷调清晨或阴凉树林叠了浓重橘红光团，或暖夕阳叠了死白冷光。
- **模糊半径不足露笔刷边界**：光核边缘可见，像在画面上糊了半透明圆贴片。
- **8-bit 环状色带与冲灰主体**：大面积低饱和渐变叠加过高不透明度时，在 8-bit RGB 暗部易出现一圈圈色彩断层，并冲掉主体核心清晰度。

### 验证与停止条件
`compare_last_edit` 确认光晕仅强化了光源入口的空气感、未冲毁主体暗部反差；`inspect_region` 1:1 检视光晕衰减边缘彻底隐形、无明显 8-bit 环状色带且色温与现场无缝融合即停止。

### 来源定位（书名 / 版本 / 章节）
《数码摄影后期高手之路》（李涛），Ch 9.4.2 技巧提示（L4649–L4658，滤色加色屏蔽黑底原理）、Ch 16.3（L7192–L7198，光线色温与环境协调）、Ch 16.5（L7325–L7334）、Ch 16.6 步骤 4 & 6（L7470–L7508，滤色叠加与剪贴蒙版单独调光色）。

---
id: local-light.overlay-substitute-guardrail.007
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - compare_last_edit
  - layer.new.layer
  - layer.duplicate
  - layer.setProps
  - layer.layerMask.hideAll
  - layer.layerMask.edit
  - paint.stroke
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.vibrance
---
### 适用条件
因 PhotoCraft 当前**缺失 `Soft Light`（柔光）与 `Luminosity`（明度）混合模式**，在考虑用 `Overlay`（叠加）或 `Multiply`/`Screen` 替代经典教程中的“柔光增反差 / 50% 灰柔光塑光”步骤时，必须先过本风控护栏。

### 禁用与豁免
- **优先路线原则**：90% 的局部减淡/加深与光影引导需求，**首选 `Normal` 模式下的羽化蒙版 `curves`/`exposure` 调整层**（可控斜率、低色偏风险），不要把 `Overlay` 当成默认替代品。
- **严禁高不透明度 `Overlay` 叠图或全脸叠肤色**：`Overlay` 是 `Multiply` 与 `Screen` 的强硬组合，对比度斜率远陡于 `Soft Light`；在人像皮肤、高饱和晚霞或已接近端点的雪景上施加高不透明度 `Overlay`，会立刻导致高光/暗部双端硬剪切和严重橘红偏色发焦。
- **严禁直接套用 `Overlay` 50% 中性灰层做人像强力修容**：在缺乏 `Soft Light` 的 RGB8 管线下，50% 灰层切 `Overlay` 哪怕轻涂黑白也会剧烈推高肤色饱和度与局部色斑，非必须勿用。

### 观察证据
施加 `Overlay` 前后必须同时调用 `analyze_image`（核查 R/G/B 单通道两端剪切比例是否突增）与 `inspect_region`（1:1 检视肤色、高光云缘、树叶暗部是否发焦、偏红或溢出）；配合 `compare_last_edit` 评估净审美收益。

### 推荐工具
优先替代方案：`layer.newAdjustmentLayer.curves` + `layer.layerMask.hideAll` + `paint.stroke` + `layer.layerMask.edit`；若经评估确需少量借用混合模式微增通透反差：仅允许对副本（`layer.duplicate`）或独立柔和像素层（`layer.new.layer`）通过 `layer.setProps` 施加**极低不透明度 `Overlay`（`0.08–0.20`）**或低不透明度 `Multiply`（`0.10–0.30` 局部压暗），并在必要时紧跟局部 `layer.newAdjustmentLayer.vibrance`（微负值）压回被 `Overlay` 过度推高的饱和度。

### 操作顺序
1. **先问是否真的需要 `Overlay`**：若目标只是提亮/压暗或拉局部中调反差，直接改用 `Normal` 模式的羽化蒙版 `curves` 层，绕开混合模式色偏。
2. **仅在低反差雾闷或需要极轻通透增益时谨慎启用**：将目标层通过 `layer.setProps` 设为 `blend: "Overlay"` 后，**立刻将 `opacity` 降至 `0.08–0.20`**，严禁在 `opacity: 1.0` 下保留观察或继续叠加后续调整。
3. **强制配蒙版屏蔽脆弱区**：挂载 `layer.layerMask.hideAll`（仅涂出真正需要局部增反差的区域）或反相屏蔽肤色、雪峰高光与深黑阴影，并用 `layer.layerMask.edit(feather)` 大幅柔化边缘。
4. **量化剪切与色彩回调**：运行 `analyze_image` 对比单通道剪切变化，再用 `inspect_region` 1:1 核验色彩是否过饱和发焦；若彩度溢冲，立刻降 `opacity`、在上方轻挂负向 `vibrance` 或果断回退至纯 `curves` 方案。

### 风险与典型失败
- **通道单端/双端快速剪切**：`Overlay` 把原图亮部急剧推向 255、暗部推向 0，导致云层高光死白与暗部死黑成片丧失细节。
- **肤色发红发橘发脏**：缺乏 `Luminosity` 解耦时，`Overlay` 在 RGB 空间同步倍增红/黄通道彩度，令原本自然的人像肤色瞬间“晒伤发焦”。
- **8-bit 色阶撕裂**：在已有较强全局曲线的画面上叠加 `Overlay`，迅速在天空与暗影渐变区引发可见阶梯色带。

### 验证与停止条件
`analyze_image` 确认无新增非预期通道剪切，`inspect_region` 1:1 确认肤色与关键材质色彩纯净无发焦、无 8-bit 断层，且 `compare_last_edit` 证实对比度增益明显优于纯 `curves` 方案时方保留；否则立即下调不透明度或改回 `Normal` 调整层方案。

### 来源定位（书名 / 版本 / 章节）
《数码摄影后期高手之路》（李涛），Ch 16.4 塑光混合模式约束转译；《摄影的艺术》（Bruce Barnbaum），第 10 章局部控光防过修原则；《Photoshop 修色圣典（第 5 版）》（Dan Margulis），RGB 模式明度-饱和度联动警示；对齐本仓库 `generated/capability-index.json` `pipeline_constraints.blend_modes`。
