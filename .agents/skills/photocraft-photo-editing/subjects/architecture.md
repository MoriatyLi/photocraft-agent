# 建筑与几何摄影专库（Architecture）

> **题材隔离声明**：本文件仅适用于建筑立面、室内空间、桥梁、城市几何结构与硬边缘工业造型题材。本专库的水平线与垂直线强约束、矢量贝塞尔硬边缘蒙版与高频材质抗摩尔纹策略**仅适用于建筑与几何主体**——严禁把强制垂直拉直套用到自然风光山林，也严禁把锐利硬边缘矢量蒙版套用到人像发丝或蓬松树冠。

## 题材决策速览

- **专属视觉重心**：建立端正庄重的**几何秩序、垂直/水平基准线、建筑受光面与背光面的体量节奏**，以及清晰无伪影的窗格、石材、玻璃与金属材质肌理。
- **保护对象清单**：
  - 建筑主轮廓完整性（屋顶尖顶、檐口、台阶与对称轴不被透视裁切误截）；
  - 适度的自然人眼透视感（避免 100% 强制平行造成建筑显得上宽下窄或矮胖）；
  - 门窗框、幕墙与石材的锐利直边和真实中性灰基调；
  - 密集砖缝、百叶窗、格栅等周期高频结构（防伪色摩尔纹与锯齿闪烁）以及建筑对天空的洁净交界（防黑/白锐化光晕）。
- **禁忌清单**：
  - 严禁在建立调整层、蒙版或选区后再调用 `image.rotation.arbitrary`（引擎强制要求扁平无蒙版像素栈）；
  - 严禁向 `edit.transform` `quad` 传入超出画布边界的角点或非严格顺时针凸四边形，或连续多次变形造成 `bilinear` 插值模糊；
  - 严禁把广角仰拍建筑顶部无裁切余量的画面强行 100% 拉直，导致屋顶被切或出现倒梯形反冲；
  - 严禁对建筑硬边反复“矢量→像素→再转矢量”有损往返，或对密集格栅窗框盲拉高 `sharpenDetail` 诱发摩尔纹。

---

## 卡片 1：几何先行——扁平栈水平校正 → 温和凸四边形透视矫正与留白裁切

---
id: subject.architecture.leveling-then-quad-verticals.001
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - create_checkpoint
  - image.imageRotation.90cw
  - image.imageRotation.90ccw
  - image.imageRotation.180
  - image.rotation.arbitrary
  - edit.transform
  - edit.transform.warp
  - image.crop
  - layer.duplicate
---

### 适用条件
- 建筑外立面、室内走廊、对称大厅或广角仰拍画面存在地平线倾斜及明显“向上汇聚垂直线（梯形畸变 / Keystone 效应）”，需要在进入调色与蒙版阶段**之前**完成几何定型时。

### 禁用与豁免
- **严禁在已有蒙版、选区、调整层、参考线、额外通道或效果时调用 `image.rotation.arbitrary`**：依据仓库 `geometry_tools.py`，任意角旋转严格要求**扁平无蒙版无选区像素栈**（且旋转会扩大画布并以背景色填充四角，必须紧接 `image.crop` 切净）。
- **极端超广角仰拍且顶部/两侧无裁切余量时禁止强拉 100% 绝对平行**：强行拉直会令顶部严重横向拉伸、建筑显矮胖甚至被迫切掉尖顶，应保留 10%–20% 自然收敛。
- Mode B 仅要求水平/透视/裁切时，严禁追加调色或锐化。
- **近似偏差声明**：PhotoCraft 无 Photoshop 透视裁剪工具、自由网格实时预览及镜头畸变配置文件；`edit.transform` 的 `quad` 模式仅支持**画布内整数坐标、严格顺时针凸四边形的温和透视**（`nearest`/`bilinear` 插值，局部尺度受限于 `0.25..4`），不支持将顶角拉出画布外，须通过适度向内收敛底角再裁切来近似完成。

### 观察证据
- 通过 `inspect_document` 测量地面水平参照线与建筑左右外墙/核心立柱上下端点的水平像素坐标差，评估旋转角度、左右收敛幅度及四周可用裁切余量；
- 每次几何变化后必须重新 `inspect_document` 获取最新画布尺寸，并在定型后用 `inspect_region` 1:1 检验窗框、直线栏杆是否出现锯齿或明显软化。

### 推荐工具
- 整图定向：`image.imageRotation.90cw` / `90ccw` / `180`；
- 扁平栈水平拉直：`image.rotation.arbitrary`（`angle` 0.01..179.99 且 ≠90，`direction: "cw"|"ccw"`，`interpolation: "bicubic"`）；
- 垂直线透视矫正：`layer.duplicate`（可选对照）+ 无蒙版/无选区顶层像素层上的 `edit.transform`（`quad: [[x0,y0],[x1,y1],[x2,y2],[x3,y3]]` TL/TR/BR/BL 严格顺时针凸四边形，`interpolation: "bilinear"`）；
- 极轻微局部桶形/枕形边缘弯曲才慎评 `edit.transform.warp`（偏移上限为短边/16）；
- 切净楔形空边与落定构图：`image.crop`（整数像素坐标，且在项目内保留被裁像素）+ `create_checkpoint` 锚定几何基准。

### 操作顺序
1. **严格先几何、后一切调色与蒙版**：开局先 `create_checkpoint` 留底；若画幅横竖颠倒先执行无损 `image.imageRotation.*`。
2. **扁平栈小角度水平校正**：若地面或水平檐口倾斜，在尚未建任何调整层/蒙版前调用 `image.rotation.arbitrary`（必选 `bicubic`），随后 `inspect_document` 读取扩大后的新画布尺寸，用 `image.crop` 切净四角底色三角边（避免残角干扰后续 `quad` 边界判断）。
3. **一次到位执行 `edit.transform` `quad` 垂直线矫正**：
   - 计算左右主立柱的合理目标位置，**刻意保留 10%–20% 微妙自然透视收敛**（防止倒梯形反冲与视觉压扁感）；
   - 将源矩形全画幅映射至**完全落在当前画布内**的严格顺时针凸四边形（例：保持或微扩顶边贴近左右边界，适度向内对称收缩下底角 `BR`/`BL`），严格选用 `interpolation: "bilinear"`（`quad` 不支持 `bicubic`，切勿选 `nearest` 防直线锯齿）；
   - 严禁连续做多次 `quad` 叠加变形，否则 `bilinear` 重复重采样会明显糊化建筑细线。
4. **留白核查与裁切定型**：调用 `image.crop` 切去底侧/两侧露出的楔形空白边，核对屋顶、尖塔与关键底座未被误切，立即 `create_checkpoint` 固化几何基准后再进入 Mode C 光影调色。

### 风险与典型失败
- **次序颠倒被引擎拒单**：建完天空蒙版与曲线层才想调水平，触发 `image.rotation.arbitrary` 扁平栈校验拒绝。
- **角点越出画布或非凸排序报错**：照搬 Photoshop 把上顶角拉出画布外，触发 `geometry_tools.py` 画布内与严格顺时针凸四边形硬校验失败。
- **100% 过度拉直**：建筑反显“上宽下窄”倒梯形压迫感，或顶部主体被迫裁断。

### 验证与停止条件
- `inspect_document` 确认水平线端正、主垂直线挺拔自然、无倒梯形反冲、四边无背景色空边且建筑完整；
- `inspect_region` 1:1 确认窗格、栏杆等高频直线无锯齿与明显糊化，即停止几何变换。

### 来源定位（书名 / 版本 / 章节）
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009）：Chapter 5 *Cropping* / *Perspective cropping* / *Image rotation*（L5631–L5698）、Chapter 9 *Transform commands* / *Free Transform perspective*（L7607–L7685）；
- 仓库源码真值：`geometry_tools.py`（`_warp_targets`、`_quad_rect`、`_warp`、`image.rotation.arbitrary` 与 `edit.transform` `quad` 约束）。

---

## 卡片 2：硬边缘建筑优先复合贝塞尔矢量蒙版做局部光影与去杂色

---
id: subject.architecture.vector-mask-local-light.002
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - layer.vectorMask.add
  - layer.vectorMask.edit
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.hueSaturation
  - layer.setProps
---

### 适用条件
- 建筑立面、几何幕墙、拱门、桥洞、玻璃窗或现代极简外墙具有明确硬边缘或规则圆弧曲线，需要精准隔离建筑本体与背景天空，或单独为某个受光立面/暗部阴影墙面调整反差与去除环境杂色反光时。

### 禁用与豁免
- 不适用于建筑周围蓬松树冠、喷泉水雾、旗帜毛边或大面积浅景深散景轮廓（此类柔和/碎杂边缘应改用羽化像素蒙版）。
- 严禁对硬边缘做“矢量路径 → 像素选区 → 再转矢量”有损往返，或把矢量蒙版羽化设成 0 px 后施加极强反差造成“数字刀切感”。

### 观察证据
- 通过 `inspect_document` 确定建筑边界直线转角与拱弧曲率极值点的精确整数像素坐标，并用 `inspect_region` 在关键屋檐角点、窗框交角处 1:1 核对，避免锚点偏移 2–5 px 导致调色双边线。

### 推荐工具
- `layer.vectorMask.add`（挂载于像素、组或调整层；依据 `vector_tools.py` 支持 1..16 条闭合子路径、首条默认 `combine`、后续显式指定 `combine`/`subtract`/`intersect`/`exclude` 布尔镂空、每条 3..128 锚点且总计 ≤256、直线 `[x,y]` 与绝对手柄贝塞尔 `{anchor, in?, out?, smooth?}`、整数画布坐标、简单多边形无共线折返与重复闭合点）；
- `layer.vectorMask.edit`（非破坏性微调 `feather` 0..1000 px、`density` 0..100%、`inverted`、`enabled`、`linked` 或替换路径）；
- 承载调整：`layer.newAdjustmentLayer.curves`、`colorBalance`（`preserveLuminosity: true`）、`hueSaturation` 及 `layer.setProps`；校验必用 `inspect_effective_mask`。

### 操作顺序
1. **规划极简精准锚点**：直线立面仅在转角放置整数坐标角点（勿沿直线密布冗余点）；圆拱或弧形幕墙仅在曲率极值放带绝对手柄的贝塞尔节点；确保锚点连线构成简单不自交多边形，无共线三点与首尾重复闭合点。
2. **用布尔子路径镂空窗洞与桥孔**：当建筑轮廓内嵌天空或镂空走廊（如桥洞、拱窗、钢架空隙）时，首条子路径圈出外轮廓，后续镂空子路径显式设置 `op: "subtract"`；若希望保护建筑本体而仅调背景天空，直接设 `path.inverted: true` 或用 `layer.vectorMask.edit` 设 `inverted: true`。
3. **施加匹配光学镜头的微羽化**：调用 `layer.vectorMask.edit` 赋予 `0.5–1.5 px` 极轻 `feather`，消除 1:1 下 0 px 矢量边与真实光学像素间的生硬“刀切感”。
4. **分立面独立光影与去杂色**：在矢量蒙版包裹的 `curves` 层微调受光面与背光面体量反差；在 `colorBalance` 或 `hueSaturation` 层温和清理玻璃幕墙或白墙上的偏绿/偏青杂色反光。
5. **双步校验**：用 `inspect_effective_mask` 核验外框与镂空布尔方向正确，再以 `inspect_region` 1:1 抽检至少 2–3 个建筑角点与拱弧切点无漏边双线。

### 风险与典型失败
- **路径几何非法被拒**：出现首尾重复点、三点共线、边自交、坐标越界或非首条子路径未声明 `op`，触发 `vector_tools.py` 严格拒绝。
- **锚点坐标偏差**：调暗天空或提亮墙面后，屋檐外侧出现 2–3 px 亮/暗假双边。
- **0 px 硬边叠加重调色**：1:1 观感像剪纸拼贴，与建筑真实镜头过渡脱节。

### 验证与停止条件
- `inspect_effective_mask` 确认遮罩覆盖与镂空完全准确；
- `inspect_region` 1:1 下建筑边线贴合无缝、过渡与光学清晰度一致、立面反差与纯净度达标即停止。

### 来源定位（书名 / 版本 / 章节）
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，Focal Press 2009）：Chapter 9 *Photoshop paths* / *Guidelines for drawing pen paths* / *Vector masks*（L6784–L6789、L7808–L7907）；
- 仓库源码真值：`vector_tools.py`（`_ring`、`_path`、`layer.vectorMask.add`、`layer.vectorMask.edit` 参数校验规则）。

---

## 卡片 3：建筑光影体量、受光 / 背光立面分离与洁净天空平衡

---
id: subject.architecture.structural-light-and-sky-balance.003
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - analyze_image
  - select.sky
  - select.modify.feather
  - layer.layerMask.revealSelection
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.colorBalance
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.highlights
  - cameraRaw.shadows
  - cameraRaw.contrast
---

### 适用条件
- 几何定型后的建筑作品显得平淡缺立体感（受光立面与背光立面明暗差不够明确）、白墙/石材受天空冷光或周边建筑暖反光干扰偏色，或亮天空与深建筑之间动态范围跨度较大时。

### 禁用与豁免
- 建筑本已具备强烈侧光几何明暗对比且中性材料干净时，避免画蛇添足继续拉反差造成高光石材过曝死白。
- 严禁把建筑阴影面拉亮到与受光面接近同亮度——建筑的雕塑体量感正来自明确的光面/暗面阶调差。

### 观察证据
- 通过 `inspect_document` 识别建筑主光线方向、主几何面（受光面、过渡面、背光面）与天空背景面积比；
- 通过 `analyze_image` 核查浅色混凝土、大理石或玻璃反光面的亮端是否留有纹理余量，以及阴影走廊是否死黑。

### 推荐工具
- 全局基线：`filter.cameraRaw`（温和 `highlights`、`shadows`、`contrast`）；
- 天空与立面隔离：`layer.vectorMask.add`（规则硬边优先）或 `select.sky` + `select.modify.feather` + `layer.layerMask.revealSelection`；
- 分面体量与中性校准：`layer.newAdjustmentLayer.curves`、`layer.newAdjustmentLayer.colorBalance`（`preserveLuminosity: true`）+ `layer.setProps`。

### 操作顺序
1. **保建筑中性材质基调、留冷暖光影差**：先校准明显系统性偏色，让受光白墙/石材保持可信中性或微暖阳光感，同时**允许背光阴影面保留适度天空冷蓝反射**（不要机械把所有阴影都洗成死灰）。
2. **强化主次几何立面对比**：在已隔离建筑主体的独立 `curves` 层上，温和拉开受光立面与背光立面的反差，让线条秩序与三维体量跃出画面；若阴影暗面细节过闷，仅克制提亮可读层次，不与受光面抢亮度。
3. **洁净天空独立控光**：用独立天空蒙版层温和压回过亮天空，突出建筑剪影与顶冠轮廓，避免压出 8-bit 渐变条纹或檐口晕边。
4. **整体均衡核查**：对照原图/几何基准检查点，确认视线集中在建筑结构节奏而非过度戏剧化的暗沉天空。

### 风险与典型失败
- **阴影提亮过头导致建筑扁平化**：失去立体雕塑感，呈现廉价 HDR 房产广告观感。
- **过度压暗晴空抢戏**：把极简现代建筑衬得阴郁压抑，且在楼顶轮廓露出难看灰白边。

### 验证与停止条件
- `inspect_document` 缩略图下建筑受光/背光立面体量分明、几何线条成为第一视觉中心；
- `inspect_region` 1:1 确认浅色石材/白墙高光有微纹理、天空干净无色带、檐口交界无光晕即停止。

### 来源定位（书名 / 版本 / 章节）
- 《摄影的艺术》（Bruce Barnbaum，2012 年第 1 版）：第 3 章《线条与形状》、第 5 章《光线》、第 10 章局部反差组织；
- *Adobe Photoshop CS4 for Photographers*（Martin Evening，2009）：Chapter 9 建筑与硬边缘主体隔离平衡思路。

---

## 卡片 4：建筑材质精细锐化——防砖缝摩尔纹与天空高反差黑边

---
id: subject.architecture.material-sharpen-anti-moire.004
support: Native
capability_refs:
  - inspect_region
  - compare_last_edit
  - layer.duplicate
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenRadius
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
  - cameraRaw.noiseColor
  - layer.setProps
---

### 适用条件
- 建筑几何、局部光影与调色全部结束后的最终锐化收口阶段：需要呈现砖石、混凝土、金属幕墙与窗格的紧实锐度，同时防范密集重复周期结构出现摩尔纹（Moiré）与屋檐对亮天空交界产生刺眼晕边时。

### 禁用与豁免
- 画面若已完成缩图交付前的最终尺寸调整（`image.imageSize`），锐化须在最终交付尺寸上一次完成，切忌多轮叠加锐化。
- 若原图在密集窗格/百叶窗处已存在肉眼可见的红绿/紫黄周期伪色摩尔纹，严禁继续推高 `sharpenAmount` 或 `sharpenDetail`（会成倍放大伪色条纹）。

### 观察证据
- **强制 1:1 分区抽检**：调用 `inspect_region` 分别检查三类高危区域：① 密集砖缝、格栅、百叶窗或玻璃幕墙网格（排查摩尔纹与锯齿闪烁）；② 深色屋檐/避雷针/轮廓与亮白或浅蓝天空交界（排查刺眼白边与黑边）；③ 大面积平滑晴空与光滑墙面（排查锐化起噪）。

### 推荐工具
- Smart Object 上 `filter.cameraRaw` 锐化组（小半径 `cameraRaw.sharpenRadius`、`sharpenAmount`、`sharpenDetail`、`sharpenMasking`，遇轻度周期伪色可评估克制 `cameraRaw.noiseColor`）；
- 当屋檐/钢架对天空高反差轮廓出现刺眼亮晕或黑边时，使用 `layer.duplicate` + `layer.setProps`（`blend: "Darken"` 与 `blend: "Lighten"` 独立调 `opacity`）分控晕带。

### 操作顺序
1. **先按高频建筑边缘设小半径**：将 `cameraRaw.sharpenRadius` 设在精细高频区间（`0.6–1.0`），紧贴砖缝与窗框边缘收窄晕带宽度（切忌用人像级大半径产生粗笨黑框）。
2. **克制 `sharpenDetail` 防摩尔纹与噪点**：常规建筑取中等偏低 `sharpenDetail`（`20–40`）；一旦 1:1 发现密集百叶窗、瓦片或砖墙出现斜纹闪烁或伪色摩尔纹，立刻下调 `sharpenDetail` 与 `sharpenAmount`（并视伪色情况温和配合 `cameraRaw.noiseColor`）。
3. **用中度 `sharpenMasking` 护平滑天空**：建筑往往伴随大面积洁净天空，适当提高 `cameraRaw.sharpenMasking`（如 `30–60`），让锐化聚焦在实体结构边线而非平滑天空渐变。
4. **高反差檐口双层控晕（按需）**：若 1:1 检查深色建筑轮廓对亮天仍见刺眼白晕，将锐化 Smart Object 设 `blend: "Darken"` 隐藏白晕，再复制一层设 `blend: "Lighten"` 并降 `opacity` 至 `0.20–0.45` 按需补回极少量亮晕；若反而是暗边过重，则反向下调 `Darken` 层不透明度。

### 风险与典型失败
- **高频网格盲推高 `sharpenDetail`/`sharpenAmount`**：在现代幕墙、百叶窗与远景砖墙上引爆强烈伪色摩尔纹与“发脆电子感”。
- **忽略檐口对天空的亮/暗晕边**：缩略图看似锋利，1:1 下楼顶边缘包着一圈廉价白色或深黑色发光描边。

### 验证与停止条件
- `inspect_region` 1:1 核查窗格/砖缝紧实清晰、零伪色摩尔纹与锯齿闪烁，檐口对天空边界干净利落无刺眼白/黑光晕，平滑晴空零噪点回升，`compare_last_edit` 确认净增益明确即停止。

### 来源定位（书名 / 版本 / 章节）
- 《RAW格式数码照片处理专业技法》（Jeff Schewe，第 2 版，2016）：第 3 章 *Sharpen-Scenics*（L1649–L1726）、第 4 章 *High-Frequency Edge Sharpening*（L3620–L3776）；
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 6 章 §6.9 锐化亮/暗晕带分离控制（L3972–L4039）。
