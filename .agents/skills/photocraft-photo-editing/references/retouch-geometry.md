# 局部修复与几何校正参考（Retouch & Geometry）

> [!NOTE]
> **【Mode B 精确机械指令门禁与融合溯源】**
> 本参考整合 Evening（*Adobe Photoshop CS4 for Photographers*）、Varis（*Skin*, 2nd Ed.）、Eismann（*Addendum to Photoshop Restoration & Retouching*, 2nd Ed.）及仓库 `retouch.py`、`geometry_tools.py`、`masked_geometry.py`、`editor.py` 源码真值。
> - **Mode B 门禁**：当用户仅下达精确几何或指定局部修复指令（如“顺时针转 1.5°”“裁为 16:9”“缩放到 2048 宽”“去掉右上角灰尘”）时，**严禁擅自追加任何调色、锐化、去雾或构图延展**；
> - **混合请求拆分**：遇到“先拉直裁剪/清污，再做自然调色”请求，严格按 **先 Mode B 几何定型 → `create_checkpoint` → 再 Mode C 审美后期** 的顺序执行。

## 一、修复与几何命令前置条件速查表（源码真值对齐）

| 能力类别 | 命令 ID | 核心用途 | 源码硬前置条件与关键限制（`retouch.py` / `geometry_tools.py` / `masked_geometry.py`） |
|---|---|---|---|
| **污点/瑕疵修复** | `paint.spotHealing` / `paint.healingBrush` / `paint.cloneStamp` | 传感器灰尘、皮肤临时瑕疵、杂物移除、高反差边精准克隆 | 仅 RGB8 **非底层像素层**（不可直接修 Background、Smart Object 或 Adjustment）；`target: "pixels"`；`size` `1..256` px，`hardness` `0..100`%，`opacity`/`flow`/`spacing` `1..100`%；`points` `1..512` 组 `[x,y,pressure]` 且笔刷边缘留足 `ceil(size/2)+1` px 画布内边距，单笔长 `<= 4096` px；`healingBrush`/`cloneStamp` 的 `source` 须距起点 `>= 1` px 且平移后全轨迹留在画布内；**跨层取样**（`sampleAllLayers: true` 或 `sampleLayer: "currentAndBelow" \| "all"`）在扁平栈须为顶层无蒙版/无剪贴/`Normal`/满不透明度层且下方有可见内容，在嵌套组须位于未锁定无蒙版 `Pass Through` 组顶部空白像素层；**无 `Ignore Adjustment Layers`** |
| **固定转向与镜像** | `image.imageRotation.90cw` / `90ccw` / `180` / `flipCanvasHorizontal` / `flipCanvasVertical` | 整图无损 90°/180° 旋转或水平/垂直翻转 | 整图操作，**无参数**，零插值损耗 |
| **任意角旋转** | `image.rotation.arbitrary` | 倾斜地平线、海平面或建筑水平拉直 | `angle` `0.01..179.99`（**禁止传 `90`**，90° 须用固定转向），`direction: "cw" \| "ccw"`，`interpolation: "nearest" \| "bilinear" \| "bicubic"`；**严格要求扁平无蒙版像素栈**（无蒙版、无矢量蒙版、无选区、无 Quick Mask、无参考线 guides、无额外通道、无图层链接、无剪贴、无效果、无时间轴）；**会扩大画布并用背景色填充四角**，旋转后必须 `image.crop` 切净四角 |
| **画布裁剪** | `image.crop` | 切净旋转四角、重定构图或目标画幅比例 | 整图整数 `x,y,width,height` 须完全在当前画布内；**会清除当前选区**；底层固定 `deleteCroppedPixels: False`，**画布外被裁像素仍保留在 `.pcraft` 工程中**（工程文件不等于脱敏裁切） |
| **整图缩放** | `image.imageSize` | 输出放大或网络缩小重采样 | 整图整数 `width,height`（单边 `1..16384`，总像素 `<= 36MP`，单轴放大 `<= 8x`，且所有可见/隐藏图层表面均受 36MP 与边界预算约束）；`resample: "nearest" \| "bilinear" \| "bicubic" \| "lanczos"`；**蒙版与选区固定使用 `bilinear`** |
| **单层几何变换** | `edit.transform` | 单像素层平移/缩放/镜像/旋转，或温和凸四边形透视矫正，或受限带蒙版/选区移动 | ① **常规无蒙版顶层像素层**（无选区/效果/链接）：`matrix [a,b,c,d,e,f]`（奇异值缩放 `0.25..4`，`nearest\|bilinear\|bicubic`，中心留在画布内；Background 会转为普通层）或 `quad` 四角整数文档坐标 `[TL,TR,BR,BL]`（**仅 `nearest\|bilinear`**，温和严格凸透视，完整图层边界 `>= 4x4` 且源与四角均在画布内，画布固定）；② **`maskPolicy: "moveLinked"`**：仅 `nearest` + 整数正交轴矩阵（平移/镜像/90°转/`1..4x` 放大，无斜切/透视），所有蒙版须 `enabled` 且 `linked`，蒙版支持与矢量控制点及内容中心留在画布内，`feather` 保持原 px 值；③ **`maskPolicy: "resampleLinked"`**：仅 `bilinear` + `quad` 或平移/单轴微斜切（`<= 0.25`），仅限全画布像素层且**只有已链接像素蒙版（无矢量蒙版）**；④ **`selectionPolicy: "movePixels"`**：整数 `dx,dy` 在可见非底层全画布无蒙版副本（`<= 4096` 边、`<= 8MP`）上同步移动选区与像素 |
| **1×1 网格微变形** | `edit.transform.warp` | 极轻微边缘弯曲/局部几何微调 | 仅限可见、非底层、全画布、无蒙版、无链接像素副本（`<= 4096` 边、`<= 8MP`）；4 个内部三次控制点偏移 `[[dx,dy],...]`，最大偏移 `<= 短边/16`（至少一分量 `>= 2` px），仅 `nearest \| bilinear`；**严禁冒充液化（Liquify）瘦脸或改五官** |

## 二、标准化决策卡（7 张）

---
id: retouch.blank-top-layer-order.001
support: Native
capability_refs:
  - layer.new.layer
  - layer.renameLayer
  - layer.select
  - layer.setProps
  - paint.spotHealing
  - paint.healingBrush
  - paint.cloneStamp
  - create_checkpoint
  - inspect_document
  - inspect_region
  - compare_last_edit
---
### 适用条件
执行任何传感器灰尘清理、背景杂物消除、老照片划痕修补或人像临时瑕疵修饰时，一律按本非破坏性图层栈组织与时机顺序执行。

### 禁用与豁免
- **严禁直接在底层原图（Background / 栈底像素层）上涂抹修补**：`retouch.py` 在源码层面亦拒绝在单层或栈底基底层上执行 `paint.spotHealing` / `healingBrush` / `cloneStamp`。
- **严禁在 Smart Object 或 Adjustment 层上调用修复笔刷**：像素修复仅接受普通像素层。
- **严禁在已开启全局强调色层上方盲目跨层采样后回头改调色层**：PhotoCraft **无 Photoshop 的 `Ignore Adjustment Layers` 选项**！若在强偏色/高反差调整层上方用 `sampleAllLayers: true` 或 `sampleLayer: "all"` 修补，后续改动或关闭调色层时，修复层上烤死的旧调色像素会立刻浮现成突兀色斑。

### 观察证据
先用 `inspect_document` 检查图层栈中是否已存在可见调整层或嵌套组结构，确认跨层取样前提；再用 `inspect_region` 1:1 定位所有待修缺陷的精确文档像素坐标与尺寸（严禁使用缩略图坐标）。

### 推荐工具
`create_checkpoint`（修前存档）、`layer.new.layer`（传 `{}` 或 `{"name": "Retouch"}` 在顶层创建普通空白工作层）、`layer.renameLayer`、`layer.select`、`layer.setProps`（必要时临时隐藏上方调整层 `visible: false`，或后期微调修复层 `opacity`）、`paint.spotHealing`（`sampleAllLayers: true`）、`paint.healingBrush` 与 `paint.cloneStamp`（`sampleLayer: "currentAndBelow"` 或 `"all"`）。

### 操作顺序
1. **将修复排在几何定型之后、全局调色之前**：先完成旋转与裁剪定型并 `create_checkpoint`，在尚未堆叠重度调色调整层前，调用 `layer.new.layer` 创建顶层普通空白像素层并清晰命名（如 `Retouch_Dust` / `Retouch_Skin`），避免为点修复制整张高像素底图徒增体积。
2. **若后期补修时上方已有调色层**：先用 `layer.setProps` 临时关闭调色层 `visible: false`，在顶层空白层完成跨层取样修复后，再重新开启调色层（或将修复层置于无锁 `Pass Through` 组顶部并确保跨层采样前提满足）。
3. **分主题建独立空白层**：把“传感器灰尘/杂物清理”与“人像眼袋/皱纹淡化”分置不同空白修复层，以便后续针对眼袋层单独用 `layer.setProps` 下调 `opacity`（保留自然立体感）而不影响灰尘清理。
4. **验证底图零损**：修复完成后切换修复层 `visible` 并用 `compare_last_edit` / `inspect_region` 复核。

### 风险与典型失败
- **调整层烤死补丁（Double-Adjusted Patches）**：带着高对比或冷暖调色层做 `sampleAllLayers: true`，随后修改调色参数，修补点变成格格不入的色块。
- **跨层取样前提不满足被引擎拒绝**：在带蒙版、带剪贴、`opacity < 1`、非 `Normal` 或非顶层的工作层上尝试跨层取样，触发 `retouch.py` 校验失败。
- **坐标越界或单笔过密被拒**：点位太靠近画布边缘（小于 `ceil(size/2) + 1` px）或单条轨迹超过 4096 px 触发拒绝。

### 验证与停止条件
`inspect_region` 1:1 巡检全部修补点自然隐形，开关修复层确认原底图像素毫发无伤，重新打开上层调整层后修复区与周边影调色彩完全融合，即完成本步。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 8（All Layers option / Clone and healing sample options / Ignore adjustment layers，L6208–L6221、L6338–L6349）；*Addendum to Photoshop Restoration & Retouching*, 2nd Ed.（Katrin Eismann，2003），L602–L649；*Skin*, 2nd Ed.（Lee Varis，2010），Chapter 5（L1948–L1993）；对齐 `retouch.py`（L44–L173）。

---
id: retouch.tool-selection-and-edges.002
support: Native
capability_refs:
  - paint.spotHealing
  - paint.healingBrush
  - paint.cloneStamp
  - select.lasso
  - select.rect
  - select.modify.feather
  - select.deselect
  - layer.new.layer
  - layer.setProps
  - layer.layerMask.revealAll
  - paint.stroke
  - layer.newAdjustmentLayer.hueSaturation
  - inspect_region
  - compare_last_edit
  - edit.undo
---
### 适用条件
在空白顶层执行像素修复时，依据瑕疵尺寸、周边纹理梯度及是否紧邻高反差硬边缘，在 `paint.spotHealing`、`paint.healingBrush` 与 `paint.cloneStamp` 间精准选型、配置笔刷并守住人像自然肌理边界。

### 禁用与豁免
- **禁止在高反差硬边缘紧邻处无约束刷 `paint.healingBrush` / `paint.spotHealing`**：修复算法会读取外沿周边像素融合亮度与色彩，靠近深色屋檐、发际线、眉毛、唇缘或衣领时极易把深色拖渗进浅色皮肤或天空。
- **禁止用极软边缘 + 低不透明度 `paint.cloneStamp` 修补带清晰颗粒/毛孔的区域**：柔边低不透明度仿制会制造发糊双影与油泥斑块。
- **人像永久特征默认保留**：标志性美人痣、疤痕、民族纹饰与长者岁月皱纹，除非用户明确指令去除，否则默认保留；Mode B 仅修复用户指定的局部污点，不得擅自全脸精修。
- **替代不支持的局部工具**：PhotoCraft **不支持 Patch Tool 与 Color Replacement Brush（除红眼画笔）**；除红眼请改用 `select.lasso`（配小羽化）框定红眼瞳孔 + 带蒙版 `layer.newAdjustmentLayer.hueSaturation` 降低红色饱和度与明度。

### 观察证据
通过 `inspect_region` 1:1 放大缺陷及周边 3–5 倍半径，明确三要素：（1）周围是孤立小点、平滑渐变（天空/皮肤）还是直线重复结构（门框/砖缝）；（2）缺陷是否贴近明暗或色相突变硬边；（3）可复用干净纹理源 `[sx, sy]` 的精确坐标与肌理走向。

### 推荐工具
孤立小污点/灰尘：`paint.spotHealing`（`type: "proximityMatch" | "contentAware" | "createTexture"`，`sampleAllLayers: true`）；渐变背景与带纹理皮肤瑕疵：`paint.healingBrush`（偏硬笔刷 `hardness` 80–100%，指定 `source`）；贴近高反差硬边或需延续直线结构：`paint.cloneStamp`（中高硬度、`opacity: 100`，按需微降 `flow`，配合 `aligned: true`）或先以 `select.lasso`/`select.rect` + 1–2 px `select.modify.feather` 隔离硬边；局部回退用 `edit.undo` 或 `layer.layerMask.revealAll` + `paint.stroke(target: "mask")`。

### 操作顺序
1. **孤立小污点/痘印/灰尘 → `paint.spotHealing`**：笔刷 `size` 略大于瑕疵即可（过大易把旁边发丝/阴影扯入）；长条状或较大斑点可采用 `proximityMatch` 从干净纹理一侧向缺损轻拖，纯细密背景纹理可选 `contentAware` 或 `createTexture`。
2. **平滑明暗渐变区与眼袋/折痕 → `paint.healingBrush`**：
   - 使用偏硬笔刷（`hardness: 80–100`，因算法自身已执行边缘亮度融合），反复借用同一块干净皮肤时可设 `aligned: false`，沿大块区域平移延展纹理时用 `aligned: true` 并勤换 `source`；
   - **眼袋/深法令纹必须独立建层并回调不透明度**：100% 抹平眼袋会呈现诡异假人感，修完立即用 `layer.setProps` 将该层 `opacity` 下调至 `0.35–0.65`，放回自然生理微折痕。
3. **紧贴高反差硬边（屋檐、发际线、唇缘、眼线）→ 二选一防渗色**：
   - **隔离选区法**：先用 `select.lasso` / `select.rect` 仅框选待修一侧并加 `1–2` px `select.modify.feather` 隔断深色边像素参与计算，再执行 `paint.healingBrush`，修完立即 `select.deselect`；
   - **仿制图章法**：直接改用 `paint.cloneStamp`（`aligned: true`、中高硬度、`opacity: 100`），避免亮度外溢；需要渐进融和时降 `flow` 而非降 `opacity`。
4. **局部微修失手处理**：立即 `edit.undo`，或为修复层挂 `layer.layerMask.revealAll` 用黑色柔边 `paint.stroke(target: "mask")` 擦回过度修饰的局部。

### 风险与典型失败
- **修复边缘渗色灰晕（Edge Bleed）**：修掉屋檐旁或发际线旁瑕疵时，把暗瓦或黑发拖进亮区形成脏灰团。
- **周期性复制图章穿帮（Repeating Pattern）**：未勤换 `source` 采样点，在皮肤或天空留下肉眼一眼可见的重复贴图节奏。
- **塑料磨皮感**：低不透明度柔边反复涂抹，摧毁原生毛孔与照片自然胶片/传感器颗粒。

### 验证与停止条件
`inspect_region` 1:1 结合 `compare_last_edit` 确认：目标瑕疵消失、周边颗粒与肌理走向自然延续、无周期性复制印痕、高反差边缘零渗色，且眼袋/皮肤经不透明度回调后保留真实立体质感即停止。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 8（Clone stamp / Healing brush / Better healing edges / Spot healing，L6200–L6258、L6301–L6337）；*Skin*, 2nd Ed.（Lee Varis，2010），Chapter 5（Basic Image Repair / Clone Stamp，L1948–L1993、L2021–L2029）；*Addendum to Photoshop Restoration & Retouching*, 2nd Ed.（Katrin Eismann，2003），L602–L649。

---
id: geometry.rotation-and-crop-order.003
support: Native
capability_refs:
  - image.imageRotation.90cw
  - image.imageRotation.90ccw
  - image.imageRotation.180
  - image.imageRotation.flipCanvasHorizontal
  - image.imageRotation.flipCanvasVertical
  - image.rotation.arbitrary
  - image.crop
  - create_checkpoint
  - inspect_document
  - inspect_region
---
### 适用条件
处理画面横竖颠倒、镜像翻转、地平线/海平面/垂直参照倾斜拉直，以及按构图或目标画幅比例（如 16:9、3:2、4:5）裁去边缘干扰与旋转留白时使用；同时完整覆盖 Mode B 精确几何指令与混合请求的几何前置阶段。

### 禁用与豁免
- **严禁在建立蒙版、选区、调整层或图层效果后调用 `image.rotation.arbitrary`**：源码 `geometry_tools.py`（L99–L141）强制要求**扁平无蒙版像素栈**（无蒙版、无矢量蒙版、无选区、无参考线、无额外通道、无图层链接、无效果、无时间轴），否则直接被引擎拒绝。
- **90° 整转向禁用 `image.rotation.arbitrary`**：`angle` 参数禁止填 `90`（`deg != 90`），整 90°/180° 与镜像一律使用零插值损耗的 `image.imageRotation.*`。
- **隐私与脱敏红线**：`image.crop` 底层强制传入 `deleteCroppedPixels: False`，被裁掉的画布外像素仍保留在 `.pcraft` 原生工程内；若用户出于隐私脱敏意图要求“彻底删除画面边角人物/信息”，切勿将 `.pcraft` 误当脱敏文件交付（需另行覆盖抹除或导出扁平 PNG）。
- **Mode B 严格止步**：用户仅要求旋转、翻转或裁剪时，严禁顺手调色、加对比或锐化。

### 观察证据
用 `inspect_document` 识别海平线、水面反光轴或画面中应绝对水平的参照物，测算倾斜角度（`0.01..179.99`）与方向（`cw` / `ccw`）；执行 `image.rotation.arbitrary` 后**必须再次 `inspect_document`** 读取扩大后的新画布精确宽高，精准计算不含四角背景填充的最大内切裁切矩形 `[x, y, width, height]`。

### 推荐工具
无损整转与镜像：`image.imageRotation.90cw`、`image.imageRotation.90ccw`、`image.imageRotation.180`、`image.imageRotation.flipCanvasHorizontal`、`image.imageRotation.flipCanvasVertical`；小角度水平拉直：`image.rotation.arbitrary`（首选 `interpolation: "bicubic"`）；一次切净四角与定构图：`image.crop`（整数画布内坐标，执行后自动清除选区）；几何基准存档：`create_checkpoint`。

### 操作顺序
1. **先判整 90°/180° 或镜像定向**：若方向颠倒或需左右/上下镜像，优先执行无损 `image.imageRotation.*`。
2. **趁扁平栈完成小角度拉直**：在尚未新建任何调整层、蒙版或选区之前，调用 `image.rotation.arbitrary`（`interpolation: "bicubic"`）校正水平倾斜角。
3. **重读画布尺寸并一次裁净四角**：`image.rotation.arbitrary` 会自动扩大画布并用背景色填满四角空白三角；通过 `inspect_document` 读取新宽高，结合目标画幅比例计算最大无空边内切整数矩形，调用 `image.crop` 一次性切净四角并定型构图（避免反复多次微裁）。
4. **建立几何检查点**：核实边界无误后立即 `create_checkpoint`；若为 Mode B 指令到此即止，若为“先几何后调色”混合请求则自此切入 Mode C。

### 风险与典型失败
- **先后颠倒导致旋转被拒**：先做了带蒙版的局部调色层才发现海平线歪了，`image.rotation.arbitrary` 因非扁平栈无法执行。
- **漏切旋转四角楔形边**：旋转扩布后忘记紧跟 `image.crop`，成片四边留下刺眼的白/黑背景色三角。
- **拉直选错 `nearest` 插值**：对斜线和建筑边缘产生明显阶梯锯齿。

### 验证与停止条件
`inspect_document` 确认水平/垂直参照端正、四边无任何背景色残角与碎片杂物，`inspect_region` 1:1 确认斜边平滑无锯齿，即完成几何定型。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 5（Cropping / Fixed aspect ratio crops / Image rotation，L5631–L5698）、Chapter 9（Image Rotation，L7607–L7616）；对齐 `geometry_tools.py`（L18–L57、L99–L141、L243–L257、L298–L316）。

---
id: geometry.resampling-interpolation.004
support: Approximate
capability_refs:
  - image.imageSize
  - edit.transform
  - inspect_document
  - inspect_region
  - compare_last_edit
---
### 适用条件
需要改变整张文档的像素分辨率（如放大打印、缩小至指定网络展示尺寸）执行 Mode B 尺寸指令，或在最终交付阶段做尺寸定型时使用。

### 禁用与豁免
- **废弃老旧“每次放大 10% 分步重采样（Step Up）”做法**：现代高质量重采样算法一次到位画质更优，分步反复缩放只会持续累积模糊与 8-bit 舍入误差。
- **未获用户尺寸要求时，Mode C 审美后期严禁擅自改动文档像素尺寸**。
- **引擎近似声明（`Approximate`）**：Eismann 原文引述 Photoshop 的 `Bicubic Smoother`（放大）与 `Bicubic Sharper`（缩小）；PhotoCraft 的 `image.imageSize` 提供 `nearest` / `bilinear` / `bicubic` / `lanczos`（无 Smoother/Sharper 细分），故在 PhotoCraft 中近似映射为：**放大优先 `bicubic`（抑制锯齿与过冲振铃），缩小优先 `lanczos`（保持边缘微锐度，若高频细密纹理出现白/黑边振铃则退回 `bicubic`）**。
- **注意蒙版与单层变换插值差异**：`image.imageSize` 对蒙版与选区固定使用 `bilinear`；而单层 `edit.transform` 最高支持 `bicubic`（且透视 `quad` 仅支持 `nearest` / `bilinear`），不可假设单层变换具备 `lanczos`。

### 观察证据
先通过 `inspect_document` 核实原文档宽高与图层结构，确认缩放方向（放大 vs 缩小）与目标整数宽高不超过硬约束（单边 `1..16384`，总像素 `<= 36MP`，单轴放大 `<= 8x`，且含先前被 `image.crop` 隐藏在画布外的图层表面经缩放后亦不得超过 36MP 与坐标预算）；缩放后必须用 `inspect_region` 1:1 检视高反差斜线、文字、建筑窗格或发丝边缘。

### 推荐工具
整图缩放唯一首选：`image.imageSize`（显式指定 `width`、`height` 与 `resample`）；单层尺寸微调：`edit.transform`；质量抽检：`inspect_region`、`compare_last_edit`。

### 操作顺序
1. **校预算与定方向**：核对目标整数宽高是否满足单边 `<= 16384`、总像素 `<= 36MP`、单轴倍率 `<= 8x`（且尺寸与当前不同，同尺寸调用会被拒）。
2. **放大（Upsampling）一次到位**：直接调用 `image.imageSize` 并选 `resample: "bicubic"` 一步缩放到目标像素尺寸，抑制斜线锯齿与振铃过冲。
3. **缩小（Downsampling）兼顾清晰与防振铃**：直接调用 `image.imageSize` 并选 `resample: "lanczos"` 保持缩图轮廓明晰；若画面含高频细密建筑百叶、织物或小字，缩后立即抽查 1:1 裁片。
4. **1:1 质检与必要回退**：用 `inspect_region` 检查高反差交界处——若 `lanczos` 产生可见黑白振铃白边，撤销后改用 `resample: "bicubic"` 重做一次即可。

### 风险与典型失败
- **多次连续重采样糊化画质**：反复缩放或把小幅构图调整拆成多次缩放，导致全图边缘发虚。
- **隐藏裁剪表面爆预算**：先前做过大幅裁剪导致某些图层仍携带超大画布外像素，放大整图时触发 `geometry_tools.py` `_check_surface_budget` 拒绝。
- **高频纹理缩图振铃**：细密网格用 `lanczos` 缩图未做 1:1 检查，留下硬白镶边与摩尔纹。

### 验证与停止条件
`inspect_document` 确认文档精准命中目标整数宽高，`inspect_region` 1:1 确认斜边平滑无锯齿、高反差交界无明显振铃白边，一次达标即停止，严禁二次重采样。

### 来源定位（书名 / 版本 / 章节）
*Addendum to Photoshop Restoration & Retouching*, 2nd Ed.（Katrin Eismann，2003；引述 *Real World Digital Photography*, 2nd Ed. & Bruce Fraser），"General Preferences Settings: Image Interpolation" (L31–L42)、"Output Settings: Size" (L405)；对齐 `geometry_tools.py`（L34–L38、L69–L97、L301–L314）。

---
id: geometry.transform-matrix-quad.005
support: Approximate
capability_refs:
  - edit.transform
  - edit.transform.warp
  - image.crop
  - layer.duplicate
  - create_checkpoint
  - inspect_document
  - inspect_region
---
### 适用条件
需要对单个未蒙版顶层像素层做仿射几何调整（平移、缩放、旋转、镜像、斜切），或对广角/仰拍建筑立面、室内空间、平面艺术品翻拍的“向上汇聚垂直线（梯形畸变 / keystone）”进行温和透视矫正时使用。

### 禁用与豁免
- **引擎近似声明（`Approximate`）**：PhotoCraft 无 Photoshop 的透视裁剪工具与镜头配置文件自动矫正；`edit.transform` 的 `quad` 模式仅支持**温和严格凸四边形透视（mild convex perspective）**，画布尺寸保持固定，且**仅支持 `nearest` / `bilinear` 插值**（不支持 `bicubic`），源图层边界（`>= 4x4`）与四个目标整数角点均必须完全落在当前画布内。
- **禁止一次性做极端超广角 100% 垂直拉直**：当仰拍极陡且顶部无裁切余量时，强行把汇聚线拉至绝对平行会触发投影奇异/局部缩放越界（`0.25..4`）拒绝，或导致建筑显矮胖、顶部尖塔被切掉；通常校正 70%–85%、保留 10%–20% 自然收敛更符合视觉真实。
- **禁止反复多次叠加 `edit.transform`**：`bilinear` 多次连续重采样会迅速糊化建筑窗框与锐利线条，必须测准坐标一次到位。

### 观察证据
用 `inspect_document` 读取建筑左右垂直外墙/立柱上下端点的水平像素坐标差，评估倾斜汇聚量与画幅四周可用裁切余量；校正后用 `inspect_region` 1:1 抽检窗格、砖缝与斜边清晰度。

### 推荐工具
安全底稿：`create_checkpoint` + `layer.duplicate`（保留原底对照；注意直接对 Background 执行 `edit.transform` 会将其转为普通层）；仿射变换：`edit.transform(matrix: [a,b,c,d,e,f], interpolation: "bicubic")`（每方向缩放 `0.25..4`，变换后中心须在画布内）；温和透视拉直：`edit.transform(quad: [[x0,y0],[x1,y1],[x2,y2],[x3,y3]], interpolation: "bilinear")`（严格按顺时针 TL、TR、BR、BL 排序）；切净空边：`image.crop`；仅极轻微局部边缘弧变才谨慎评估 `edit.transform.warp`。

### 操作顺序
1. **先平后直**：若水平线本身倾斜，先在扁平栈阶段用 `image.rotation.arbitrary` 校正水平，再进入透视矫正。
2. **准备无蒙版顶层工作层并规划画布内四角**：先 `create_checkpoint`（必要时 `layer.duplicate` 留原底），确保无选区、无蒙版、无图层效果；由于 `quad` 四角不得越出画布边界，针对仰拍梯形汇聚可采用**上边贴近画布顶角、下底两角适度向内对称收缩**的策略来拉直垂直线，避免因上角外扩出画布而被拒绝。
3. **单次执行并留出自然收敛余量**：调用 `edit.transform`（`quad` 模式一律选 `interpolation: "bilinear"`，严禁 `nearest`），保持约 10%–20% 轻微自然向上收敛，防止高楼显得头重脚轻或像倒梯形向外张开。
4. **一次裁净空白三角边**：调用 `image.crop` 切净两侧露出的空白楔形边，确保屋檐、尖顶等核心构图完整未被切损。

### 风险与典型失败
- **照搬 Photoshop 把顶角拖出画布报错**：`geometry_tools.py` 明确校验全部 4 个 `quad` 目标角点须满足 `0 <= x <= cw` 且 `0 <= y <= ch`，越界或顺序非顺时针凸四边形均直接拒绝。
- **倒梯形反冲（顶部显宽大）**：过度拉直使建筑违背透视直觉，显得上宽下窄、压迫变形。
- **高频直线发糊**：多次叠加 `bilinear` 变形导致窗框、栏杆严重软糊。

### 验证与停止条件
`inspect_document` 确认主垂直线端正自然、无倒梯形压迫、四周无空边且建筑主体完整，`inspect_region` 1:1 确认窗格与立面线条无锯齿和明显糊化即停止。

### 来源定位（书名 / 版本 / 章节）
*Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 9（Transform commands / Perspective correction，L7607–L7655）；对齐 `geometry_tools.py`（L45–L50、L144–L285）。

---
id: geometry.masked-transform-and-warp.006
support: Native
capability_refs:
  - edit.transform
  - edit.transform.warp
  - layer.duplicate
  - inspect_document
  - inspect_effective_mask
  - inspect_region
---
### 适用条件
需要对**已携带像素/矢量蒙版的像素层**执行精确同步移动/缩放/斜切/透视、需要同步移动活动选区内的像素块，或需要对全画布像素副本施加极轻微的 1×1 内部三次网格微弯曲时，按本卡严格匹配 `masked_geometry.py` 的四条受限路径。

### 禁用与豁免
- **严禁把 `edit.transform.warp` 当作自由液化工具使用**：`edit.transform.warp` 仅有 4 个内部控制点偏移且上限仅为**短边 / 16**，属于全局 1×1 软网格微弯，绝无局部推拉五官、瘦脸或保背景直线能力！
- **严禁在 `moveLinked` 中传浮点矩阵、斜切或 `bilinear`/`bicubic`**：`maskPolicy: "moveLinked"` 仅允许 `interpolation: "nearest"` 与整数正交轴矩阵（每行每列仅一个非零整数、倍率 `1..4x`），以确保像素与矢量锚点/手柄共格对齐。
- **严禁在 `resampleLinked` 中带矢量蒙版或非全画布图层**：`maskPolicy: "resampleLinked"` 仅允许全画布像素层且**只含已链接像素蒙版**（禁止有矢量蒙版），插值固定 `bilinear`，且斜切上限为单轴 `<= 0.25`。
- **严禁在底图层、超 8MP/4096 边文档或带蒙版层上调用 `edit.transform.warp` / `selectionPolicy: "movePixels"`**：两者均强制要求可见的**非底层全画布无蒙版像素副本**，且画幅 `max(w,h) <= 4096`、`w*h <= 8MP`。

### 观察证据
先用 `inspect_document` 核实图层是否带像素/矢量蒙版、蒙版是否全部 `enabled` 且 `linked`、图层 `bounds` 是否满画布以及文档是否超过 8MP / 4096 边限制；变换完成后同时检查 `inspect_effective_mask`（如涉蒙版）与 `inspect_region` 1:1 边缘对齐度。

### 推荐工具
四条受限路径精准对号入座：
1. **带像素/矢量蒙版精确整数移位/镜像/90°转/整数倍放大**：`edit.transform` 配 `maskPolicy: "moveLinked"`, `interpolation: "nearest"`, 整数正交矩阵；
2. **仅带已链接像素蒙版的全画布温和透视或单轴微斜切**：`edit.transform` 配 `maskPolicy: "resampleLinked"`, `interpolation: "bilinear"`, `quad` 或单轴斜切（`<= 0.25`）矩阵；
3. **同步平移选区与选区内像素**：先 `layer.duplicate` 建非底层全画布无蒙版副本，再用 `edit.transform` 配 `selectionPolicy: "movePixels"`, 整数 `dx, dy`（选区移动后须留在画布内）；
4. **全画布极轻微局部弧度微调**：在非底层全画布无蒙版副本上使用 `edit.transform.warp`（`offsets`: 4 组 `[dx,dy]`，`abs <= min(w,h)/16` 且至少一分量 `>= 2` px，`interpolation: "bilinear"`）。

### 操作顺序
1. **按图层状态匹配策略**：先查 `hasMask`、`hasVectorMask`、`hasSelection` 与文档总像素，切忌混用参数字段（每条路径的合法键集在 `masked_geometry.py` 中严格精确匹配）。
2. **校验蒙版与控制点不越界**：
   - 使用 `moveLinked` 前确认所有蒙版均 `enabled: true`、`linked: true`，且像素蒙版非空内容边界、全部矢量锚点与手柄、以及内容中心变换后均落在画布内（注意 `feather` 保持原 px 值不随放大倍增）；
   - 使用 `selectionPolicy: "movePixels"` 前确认 `x + dx`、`y + dy` 使整个选区边界框仍落在画布内。
3. **谨慎使用 `edit.transform.warp`**：仅在需要极柔和整体微弯校正（如轻微枕形/桶形边缘补偿）且文档 `<= 8MP` 时，在 `layer.duplicate` 副本上给 4 个内部点施加小幅对称偏移，插值选 `bilinear`。
4. **双维度验收**：带蒙版变换必查 `inspect_effective_mask` 确认遮罩与像素零错位，再以 `inspect_region` 1:1 复核边缘锐度。

### 风险与典型失败
- **参数字段不匹配直接被拒**：例如 `moveLinked` 传了 `bilinear` 或小数缩放，或 `resampleLinked` 用在带矢量蒙版的图层上，或 `warp` 偏移超 `短边/16` / 全小于 2 px。
- **错用 `warp` 导致背景线条整体弯折**：试图用 4 点全局网格局部推改画面物体，把原本笔直的门框、地平线连带拉弯。
- **忽略 8MP / 4096 边上限**：在高像素原图上直接尝试 `warp` 或 `movePixels` 触发预算拒绝。

### 验证与停止条件
`inspect_effective_mask` 确认已链接蒙版与图层像素同步无错位，`inspect_document` 与 `inspect_region` 1:1 确认目标几何达成且背景直线未被连带扭曲即停止。

### 来源定位（书名 / 版本 / 章节）
本仓库源码实测真值 `masked_geometry.py`（L1–L233）与 `editor.py`（L58–L59、L133–L136）；结合 *Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009），Chapter 9 蒙版联动变换与几何边界原则。

---
id: retouch.unsupported-liquify-freqsep.007
support: Unsupported
capability_refs:
  - inspect_document
  - edit.transform.warp
  - filter.blur.gaussianBlur
  - pause
  - handoff
---
### 适用条件
当用户或参考精修教程明确要求执行以下任一 PhotoCraft 当前未支持的高阶修复/塑形技法时，立即触发本硬边界拦截卡：
1. **液化瘦脸 / 瘦身 / 五官推改**（`Filter > Liquify`）；
2. **频率分离磨皮**（Frequency Separation，高低频图层拆解 + `Apply Image` + `Linear Light`）；
3. **高反差保留塑形或锐化**（`High Pass` + `Overlay`/`Linear Light`）；
4. **表面模糊磨皮与人造皮肤颗粒重建**（`Surface Blur` + `Add Noise` + `Emboss`）；
5. **修补工具（Patch Tool）整块拖放替换与颜色替换画笔（Color Replacement Brush）**。

### 禁用与豁免
- **严禁假装实现或偷偷降级毁图**：
  - **绝对禁止调用 `edit.transform.warp` 或 `edit.transform` 非等比拉伸冒充液化瘦脸/修身材**——不仅无法做局部五官塑形，且必然把人物比例与背景直线一起拉畸变；
  - **绝对禁止调用整层 `filter.blur.gaussianBlur` 伪造“频率分离”或“表面模糊磨皮”**——高斯模糊毫无边缘保护阈值，只会在五官轮廓制造严重光晕与蜡像塑料感；
  - **严禁捏造或试探不存在的 `Liquify`、`High Pass`、`Apply Image`、`Linear Light`、`Patch Tool` 等命令**。

### 观察证据
对照 `generated/capability-index.json` 的 `pipeline_constraints.unsupported_notable`：`filter:liquify`、`filter:frequencySeparation`、`filter:highPass`、`filter:applyImage`、`blend:LinearLight`、`blend:SoftLight`、`blend:Luminosity` 均明确标为未支持；先用 `inspect_document` 确认照片哪些需求可由原生能力满足、哪些必须诚实婉拒或交接外部工具。

### 推荐工具
诚实沟通引擎边界；对于必须使用液化或频率分离的商业精修工作流，先在 PhotoCraft 完成原生可控的基础曝光、色彩平衡与空白层局部点修，再调用 `pause` 与 `handoff` 导出可编辑 `.pcraft` 文件交由人类在外部专业软件中接力处理。

### 操作顺序
1. **第一时间精准识别越界需求**：对照上述 5 类不支持清单，立即向用户透明说明 PhotoCraft 当前引擎能力边界，不虚构步骤、不尝试伪替代。
2. **拆分可做与不可做部分，提供清晰二选一路径**：
   - **路径 A（原生自然精修替代）**：若用户真实诉求是“去除痘印/杂毛、淡化眼袋与局部泛红、同时保留真实毛孔质感”，引导改用 PhotoCraft 原生组合（空白顶层 `paint.spotHealing`/`paint.healingBrush`/`paint.cloneStamp` + 眼袋独立层降不透明度 + 羽化蒙版微调色偏与明暗）；
   - **路径 B（专业工具接力交接）**：若用户硬性要求液化推形或商业频率分离，先在 PhotoCraft 完成几何定型、基础调色与污点清理，随后调用 `pause` + `handoff` 移交外部软件完成塑形。
3. 严守零越界原则，未经用户确认替代方案前不擅自调用变形或模糊命令。

### 风险与典型失败
- **伪液化毁片**：用 `edit.transform.warp` 硬拉人像导致脸部歪斜、头身失调、门框背景弯曲。
- **伪磨皮毁质感**：用 `filter.blur.gaussianBlur` 叠层糊脸，把眼睛睫毛与皮肤纹理抹成塑料蜡像。
- **盲发非法命令**：浪费编辑轮次并破坏用户信任。

### 验证与停止条件
零非法命令尝试、零伪液化/伪频率分离行为；用户已清楚知晓引擎边界，并明确选择了原生自然替代方案或 `pause`/`handoff` 外部交接路径，即完成边界拦截。

### 来源定位（书名 / 版本 / 章节）
*Skin: The Complete Guide to Digitally Lighting, Photographing, and Retouching Faces and Bodies*（Lee Varis，第 2 版，2010），Chapter 5（Skin Smoothing / High Pass / Figure Thinning Liquify，L2069–L2439）、Chapter 7（L3233–L3293）；*Addendum to Photoshop Restoration & Retouching*, 2nd Ed.（Katrin Eismann，2003），L602–L649（Patch Tool / Color Replacement Brush）；对齐本仓库 `generated/capability-index.json` `pipeline_constraints`。
