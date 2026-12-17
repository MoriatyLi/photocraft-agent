# 高频失败模式检出、止损回退与 `Unsupported` 能力拦截总表（Failure Modes）

> 本文件跨 8 部摄影后期经典（Barnbaum、Margulis ×2、李涛、Varis、Fraser、Schewe ×2）去重整合全部高频修图失败模式，并汇总全库 7 份边界约束形成 **PhotoCraft `0.10.0` `Unsupported` 能力硬拦截总表**。

## 速查路由：症状 → 归因 → 止损

| 异常症状（1:1 或缩略可见） | 最可能根因 | 第一止损动作 | 对应卡 |
|---|---|---|---|
| 雾景/夜景发僵、轮廓脏黑、廉价 HDR 塑料感 | 强拉 0–255 端点、`contrast`/`curves`/`clarity`/`dehaze` 连叠、阴影全提亮 | 回退 `clarity`/`dehaze`，降不透明度或 `restore_checkpoint` | `failure.tonal-endpoints-and-hdr-overload.001` |
| 霓虹过饱和发焦、天发紫/脸发绿/草发荧光黄 | 全局 `saturation` 过猛、记忆色跨命名边界、灰点吸管误吸有色区 | 改 `vibrance`、回调源头色相/分级层或加保护蒙版 | `failure.oversaturation-and-memory-colors.002` |
| 天空/柔光面阶梯条纹、红花/高光糊成色块、暗黄变褐泥 | RGB 8-bit 多次陡曲线量化耗尽余量、单通道 0/255 剪切、色域-明度耦合超限 | `layer.setAdjustment` 放缓斜率、合层精简或 `restore_checkpoint` | `failure.rgb8-banding-and-channel-clipping.003` |
| 边缘内黑外白光晕、焦外起粗噪、强色差边冒青绿/白线 | 锐化半径/数量过大、双重锐化、忘拉 `sharpenMasking`、RGB 全通道锐化彩边 | 关滤镜归因、回调锐化四参、高反差用 `Darken`/`Lighten` 控晕（**严禁叠模糊盖过锐**） | `failure.sharpen-halo-double-sharpen-and-color-fringe.004` |
| 人像皮肤蜡像塑料感、眼袋抹成平板、克隆糊斑 | 过度磨皮、`noiseLuminance`/负 `texture`/`clarity` 过猛、低硬度反复克隆 | 降修复层 `opacity` 放回毛孔、回调降噪或 `restore_checkpoint` | `failure.skin-plastic-and-over-denoise.005` |
| 手臂/颈部暗部肤色发脏红断层、脸颊染绿/青 | 强反差/提饱和推爆阴影肤色、户外草地/风格调色未保护皮肤 | 从源头减弱反差，辅以 `shadows` 羽化选区温和降红饱和并保护肤色 | `failure.skin-shadow-cast-and-env-pollution.006` |
| 局部压天山脊现亮边/暗带、锐化或模糊交界硬切线 | 选区漏选、羽化不当、双层影调未对齐、误用忽略 `feather` 的智能滤镜蒙版 | 用 `inspect_effective_mask`/`inspect_effective_filter_mask` 定位并改图层像素蒙版羽化 | `failure.mask-leakage-and-edge-halo.007` |
| 大图斜线锯齿、放大糊块、角落残留黑点白边 | 误用 `nearest`/`bilinear`、超 200% 硬放大、仅凭 `proxy` 缩略图直接交付 | `restore_checkpoint` 回母版改 `bicubic`/`lanczos`，强制 1:1 巡检 | `failure.upscale-aliasing-and-proxy-blindness.008` |
| Camera Raw 效果与 Adobe 经验不符、越修越重手不如原图 | 同名参数算法漂移、视觉疲劳适应滑坡、沉没成本舍不得回退 | 以 `compare_last_edit` 与原图检查点盲比，果断减幅或留原图 | `failure.algorithm-drift-and-adaptation-stop.009` |

## PhotoCraft `0.10.0` `Unsupported` 能力硬拦截总表（严禁调用或伪造等价）

| 类别 | 明确不支持的能力 | 严禁的错误伪装 | 合规响应与可用路径 |
|---|---|---|---|
| **位深与动态范围** | 16-bit / 32-bit 编辑；多张包围曝光自动对齐与 32-bit HDR 合成；RAW 12/14-bit 传感器级线性高光无损找回；线性 Kelvin 白平衡重算 | 宣称拉低 `cameraRaw.highlights` 可复活已全通道 255 的死白细节；宣称 `temperature` 是无损原生色温重算 | 如实告知管线固定为 **sRGB 8-bit**（RAW 经 `rawpy` 解码即量化为 sRGB 8-bit PNG）；仅对尚存灰阶的区域做克制单图取舍，或 `pause`+`handoff` 交外部处理 |
| **色彩空间与管理** | LAB、CMYK、ProPhoto RGB、Adobe RGB 工作空间；ICC Assign/Convert Profile；印刷软打样（Soft Proofing）；WYSIWYG 跨设备色准承诺 | 拿普通调色假装色彩空间转换；强行对无配置文件“盲盒图”盲拉饱和冒充配置分配 | 如实披露 sRGB 8-bit 边界；需印刷 CMYK/ICC 流程时导出 `.pcraft`/PSD 交专业色彩管理软件完成 |
| **混合模式** | `Linear Light`、`Hard Light`、`Color Dodge/Burn` 等未放行模式（引擎已实测开放 `Normal`/`Multiply`/`Screen`/`Overlay`/`Soft Light`/`Darken`/`Lighten`/`Color`/`Luminosity` 9 种） | 拿未放行模式硬传导致拒绝，或拿 `Overlay` 冒充 `Soft Light`/`Linear Light` | 直接使用已原生放行的 `Soft Light`（50% 灰柔光塑光）、`Luminosity`（明度解耦）与 `Color`（色彩解耦）；缺 `Linear Light` 时不得强凑 |
| **人像与高端滤镜** | 频率分离（Frequency Separation）；液化（Liquify）；高反差保留（High Pass）；表面模糊（Surface Blur）；Add Noise / Emboss 人造毛孔重建 | 用 `edit.transform.warp` 冒充液化瘦脸；用整层 `filter.blur.gaussianBlur` 伪造频率分离或表面模糊 | 改用空白顶层 `paint.spotHealing`/`healingBrush`/`cloneStamp` + 低不透明度局部微调；确需液化/频率分离则 `pause`+`handoff` |
| **通道运算与高级混合** | `Apply Image`、`Calculations`、Channel Mixer、`Blend If`（混合颜色带）、单通道独立模糊/锐化（如 LAB L 通道锐化 / AB 模糊） | 拿整层高斯模糊冒充 AB 通道去色噪；拿未验证公式冒充单通道计算 | 用 `cameraRaw.noiseColor` 先降彩噪、`select.colorRange`+羽化蒙版近似 `Blend If`、并显式标注近似偏差 |

## 标准化决策卡

---
id: failure.tonal-endpoints-and-hdr-overload.001
support: Native
capability_refs:
  - analyze_image
  - inspect_document
  - inspect_region
  - compare_last_edit
  - layer.newAdjustmentLayer.levels
  - layer.newAdjustmentLayer.curves
  - filter.cameraRaw
  - cameraRaw.whites
  - cameraRaw.blacks
  - cameraRaw.contrast
  - cameraRaw.clarity
  - cameraRaw.dehaze
  - layer.setProps
  - restore_checkpoint
---
### 适用条件
- 任何准备收紧黑白场端点、增加全局/局部反差或去雾的后期步骤之后；专门拦截“直方图必须铺满 0–255 强迫症”“`contrast`+曲线+`clarity`+`dehaze` 同类反差四连叠”以及“把阴影全提亮、舞台人人皆主角的假 HDR 脏边”。

### 禁用与豁免
- 标准日光全影调场景确因雾霾或前期灰闷需要适度收紧黑白场时允许温和调整。
- 用户明确指定重度 HDR 或硬朗版画风格时允许豁免克制基线，但仍须向用户披露色带、轮廓脏边与细节损毁代价。

### 观察证据
- `analyze_image`：核查是否把原本窄动态的晨雾/低调图暴力拉满 0–255，或导致曲线脱离有效直方图区引发大面积硬剪切。
- `inspect_document`：缩略与全图下观察是否出现暗部全亮失去立体感、次要背景云/前景比主体还亮、或整体呈现灰黑污浊的“伪 HDR 塑料感”。
- `inspect_region`：1:1 检查山脊、树冠、建筑轮廓周围是否出现发黑发脏的粗硬边。

### 推荐工具
- 检出：`analyze_image`、`inspect_document`、`inspect_region`、`compare_last_edit`。
- 止损：回调 `filter.cameraRaw`（优先削减 `cameraRaw.clarity`、`cameraRaw.dehaze` 与 `cameraRaw.contrast`，放松 `whites`/`blacks`）、降低调整层 `opacity`（`layer.setProps`），或直接 `restore_checkpoint` 回退。

### 操作顺序
1. **核验极端影调合法性**：确认雾景、雪地蒸汽、阴雨黄昏、夜景与金属镜面高光是否本就允许不含纯黑/纯白或允许极小面积 255 镜面点，切勿机械拉满直方图。
2. **拆解同类反差连叠**：清点当前图层栈与 Camera Raw 参数中同时开启的增反差项（`contrast`、S 形 `curves`、`clarity`、`dehaze`、`levels` 收缩）；若同时超过两项且边缘发焦发脏，立刻按减法原则优先回调 `clarity` 与 `dehaze`。
3. **重立主次落差**：若阴影被提得过亮或天空压暗过猛导致画面发平/失重，恢复合理的暗部支撑与亮度梯度，不让次要元素喧宾夺主。
4. **原图对照止损**：若收紧端点或增反差反而削弱静谧/轻盈氛围，立即 `restore_checkpoint` 回退。

### 风险与典型失败
- **直方图强迫症**：把晨雾或黄昏柔调强行拉出纯黑纯白，氛围瞬间荡然无存且诱发 8-bit 梳状断层。
- **把镜面高光误判为过曝故障**：为压掉太阳或金属极小高光点而把全图拉灰压暗。
- **假 HDR 扁平塑料化**：消灭一切真实光比落差，画面脏灰刺眼。

### 验证与停止条件
- `inspect_document` 确认视觉主次分明、氛围可信无伪 HDR 脏边，`inspect_region` 1:1 确认轮廓洁净无黑脏晕边，`analyze_image` 无非预期大规模端点剪切即过关。

### 来源定位（书名 / 版本 / 章节）
《摄影的艺术》（Barnbaum）第 3、11、13 章（神话 #4 & #7）；《数码摄影后期高手之路》（李涛）Ch 4.2.5、Ch 7.2、Ch 9.5.1、Ch 10.4 & 10.9；《RAW格式数码照片处理专业技法》（Schewe，第 2 版）第 3–4 章。

---
id: failure.oversaturation-and-memory-colors.002
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - compare_last_edit
  - layer.newAdjustmentLayer.vibrance
  - layer.newAdjustmentLayer.hueSaturation
  - layer.newAdjustmentLayer.colorBalance
  - filter.cameraRaw
  - cameraRaw.vibrance
  - cameraRaw.saturation
  - cameraRaw.hslHue
  - cameraRaw.hslSat
  - cameraRaw.gradeShadows
  - cameraRaw.gradeMidtones
  - cameraRaw.gradeHighlights
  - layer.setProps
  - restore_checkpoint
---
### 适用条件
- 彩色照片完成白平衡、饱和度、HSL 或色彩分级后；专门拦截“奇爱博士式”霓虹过饱和发焦、记忆色跨基本命名边界偏移（天发紫/脸发绿/草发荧光黄）、补色脏撞，以及白平衡吸管误吸有色点导致的猛烈反偏。

### 禁用与豁免
- 用户显式指定赛博朋克、波普撞色或重口味青橙复古风格时，可在非核心记忆色区放宽偏色限制，但除非用户明示整图覆盖肤色，仍须优先保护人像肤色不沦为病态灰绿/蜡黄。

### 观察证据
- `inspect_document` + `inspect_region`：按敏感度优先级 **肤色 > 天空/云/雪 > 绿植 > 次要物体** 逐区用自然语言检视——凡能让观者脱口指出错误色名（如“天紫了”“脸发青绿”“草发荧光黄”或“红衣焦成荧光色块”）即属高危失败。
- `analyze_image`：核查高饱和区域是否触发单通道 255 溢出或 0 压死。
- 检查边角是否冒出面积虽小却靠强对比色吸走视线的孤立杂色块。

### 推荐工具
- 检出：`inspect_document`、`inspect_region`、`analyze_image`、`compare_last_edit`。
- 纠偏：优先改用 `layer.newAdjustmentLayer.vibrance` / `cameraRaw.vibrance` 替代暴力 `saturation`；用 `layer.newAdjustmentLayer.hueSaturation` 或 `cameraRaw.hslHue`/`hslSat` 定向拉回漂移色区；源头来自 `colorBalance` 或 `gradeShadows`/`Midtones`/`Highlights` 时先降源头幅度或用 `layer.setProps` 降不透明度/加保护蒙版，失控则 `restore_checkpoint`。

### 操作顺序
1. **排查白平衡误吸剧偏**：若画面突然整体发死蓝或死青，核查是否对偏黄云彩/暖色物体误用了中性灰吸管；若是，立即撤销并手动按现场光感温和定温。
2. **按记忆色优先级清查色相越界**：用 `inspect_region` 依次复核肤色、蓝天/白云/积雪、绿植；色相跨命名边界比明度或饱和度误差更刺眼，一经发现立刻回调造成偏移的源头层。
3. **压制霓虹过饱和与边角杂色**：避免对灰白无色天空硬拉蓝饱和（只会拉出脏青噪点）；轻微压低曝光往往比猛拉 `saturation` 更能厚实色彩；用局部降饱和压弱边角抢镜对比色杂物。
4. **对比复核**：调用 `compare_last_edit` 与 `analyze_image` 确认记忆色回归自然区间且无单通道溢色。

### 风险与典型失败
- **过饱和成瘾与视疲劳**：步步推高饱和把自然景物调成卡通塑料色块。
- **本末倒置忽略情感权重**：为迎合次要背景物体色准而牺牲人像肤色或天空自然度。

### 验证与停止条件
- 所有记忆色在全图与 1:1 裁片下符合现场光源逻辑、无跨色名漂移与单通道溢色，边角无杂色抢镜，即可停止调色。

### 来源定位（书名 / 版本 / 章节）
《摄影的艺术》（Barnbaum）第 6、14 章；*Real World Color Management*, 2nd Ed.（Fraser 等）Chapter 1（Memory Colors & Color Names）；《数码摄影后期高手之路》（李涛）Ch 4.2.3–4.2.4、Ch 6.2.2、Ch 9.4.2。

---
id: failure.rgb8-banding-and-channel-clipping.003
support: Native
capability_refs:
  - analyze_image
  - inspect_region
  - inspect_document
  - compare_last_edit
  - create_checkpoint
  - restore_checkpoint
  - layer.setProps
  - layer.setAdjustment
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.levels
  - filter.cameraRaw
  - cameraRaw.dehaze
  - cameraRaw.contrast
  - cameraRaw.grainAmount
---
### 适用条件
- 在 PhotoCraft 纯 RGB 8-bit 管线下，对平滑渐变区（晴空、薄雾、柔焦背景、人像皮肤、大羽化蒙版）或极端明度高饱和对象（红花、落日太阳、亮蓝天、深暗黄色物体）施加曲线拉伸、去雾、增艳或多轮调色时。

### 禁用与豁免
- 本卡为 RGB 8-bit 全局硬护栏，无题材豁免（除非用户明确要求版画/故障艺术风格的刻意色调分离）。
- 严禁混淆位深与动态范围，不可宣称能凭空恢复已归 0 或顶 255 的缺失细节。

### 观察证据
- `analyze_image`：观察直方图是否浮现密集**梳齿缺口（comb）**（8-bit 每通道仅 256 级，距人眼连续阶调下限约 200 级仅余约 56 级冗余），以及任一单通道是否在 0 或 255 处出现尖峰截断。
- `inspect_region`：1:1 检视天空渐变、大半径模糊过渡、红/蓝高饱和物体边缘与暗部阴影，识别阶梯条带（Banding / Posterization）、单通道剪切后的“塑料死块”、高光彩区洗白断层或暗黄变褐泥。

### 推荐工具
- 检出：`analyze_image`、`inspect_region`、`inspect_document`、`compare_last_edit`。
- 止损与修复：`layer.setAdjustment`（原地放缓曲线斜率或回调 `levels`/`dehaze`/`contrast`）、`layer.setProps`（降不透明度）、`create_checkpoint`/`restore_checkpoint`（合层重做，杜绝多层正反抵消）。仅在不可避免的极轻度平滑天空条带且用户接受胶片质感时，方可在 `filter.cameraRaw` 中极微弱添加 `cameraRaw.grainAmount` 视觉柔化，切忌滥用。

### 操作顺序
1. **单层整合，严禁反复拉扯**：拉伸前先 `create_checkpoint`；尽量在一个 `filter.cameraRaw` 或单个 `curves` 层内完成目标映射，避免 3–4 层陡曲线反复整数舍入耗尽 8-bit 余量；严禁在大半径模糊/大羽化抹平噪点的渐变上再叠极陡曲线。
2. **盯紧主导与弱通道防坍塌**：对鲜艳红花、亮黄、深蓝主体，立体纹理高度藏在较弱通道里——既防主导通道顶死 255，也防弱通道压死 0 导致花瓣糊成一团色块；对重度压缩 JPEG 尤其慎拉蓝通道陡曲线。
3. **服从 RGB 色域-明度耦合铁律**：RGB8 中不存在“既接近 255 最亮又极度高纯”的颜色（黄最亮、绿居中、品红次之、蓝最暗；暗黄必然变褐泥，纯红纯蓝提极亮必然洗白）。面对落日/霓虹高光洗白时，停止继续加饱和，改以适度压回外围过渡亮部并保留核心自然留白。
4. **见带即退**：一旦 1:1 检出阶梯色带或非预期单通道大面积剪切，立刻放缓参数或 `restore_checkpoint` 退回无色带状态。

### 风险与典型失败
- **只看综合亮度直方图漏检单通道剪切**：综合图看似健康，红花 R 通道已全顶死 255、G/B 全归 0 彻底糊平。
- **高调/窄直方图硬拉崩盘**：原本集中在 170–245 仅剩 75 级阶调的高调图被二次强拉，瞬间碎成阶梯斑块。

### 验证与停止条件
- `inspect_region` 1:1 裁片下天空、皮肤与彩色高光过渡连续顺滑无条带，`analyze_image` 无意外单通道大面积 0/255 截断与剧烈梳齿断层。

### 来源定位（书名 / 版本 / 章节）
《Photoshop 修色圣典（第5版）》（Margulis）第 2、4、14、18、19、20 章；*Real World Color Management*, 2nd Ed.（Fraser 等）Chapter 2、3、10、18；*Photoshop LAB Color*（Margulis，2006）Chapter 2 & 5；*The Digital Print*（Schewe）Chapitre 3。

---
id: failure.sharpen-halo-double-sharpen-and-color-fringe.004
support: Native
capability_refs:
  - inspect_region
  - compare_last_edit
  - layer.duplicate
  - layer.smartObjects.convertToSmartObject
  - filter.cameraRaw
  - layer.smartFilter.setParams
  - layer.smartFilter.setVisible
  - layer.setProps
  - paint.cloneStamp
  - edit.undo
  - restore_checkpoint
  - cameraRaw.sharpenAmount
  - cameraRaw.sharpenRadius
  - cameraRaw.sharpenDetail
  - cameraRaw.sharpenMasking
  - cameraRaw.noiseLuminance
  - cameraRaw.noiseLuminanceDetail
  - cameraRaw.noiseColor
  - cameraRaw.noiseColorDetail
---
### 适用条件
- 1:1 巡检发现高反差轮廓出现黑白双边光晕（Halo）、平坦天空/皮肤/焦外浮现粗糙颗粒、强色差边界（红衣对绿叶、蓝天对橙岩、颈部与衣领）冒出青绿或亮白假边，或怀疑发生了双重锐化时触发。

### 禁用与豁免
- **硬禁令**：严禁通过再叠加模糊滤镜去“盖住”已烤死的过度锐化——锐化是本质破坏性操作，必须通过回调参数、关滤镜槽位或检查点回滚从源头消除。
- 严禁试图用不存在的 LAB L 通道 USM 或 `Luminosity` 混合模式隔离彩边。

### 观察证据
- `inspect_region` 1:1 放大两类高危区：① 高反差交界（山脊/天际线、深色建筑配亮天、逆光发丝、强色差边界）查并行亮/暗晕线或青/绿/白异色边；② 均匀低频区（天空、皮肤、暗影、焦外）查虫蚀颗粒与彩噪反弹。
- `compare_last_edit` 确认伪影是否由最近一步引入。

### 推荐工具
- 归因与回调：`layer.smartFilter.setVisible`、`layer.smartFilter.setParams`（`sharpenAmount`/`sharpenRadius`/`sharpenDetail`/`sharpenMasking`、`noiseColor`/`noiseColorDetail`/`noiseLuminance`/`noiseLuminanceDetail`）、`edit.undo`、`restore_checkpoint`。
- **高反差亮/暗晕分离控晕（原生 Darken/Lighten 双层法）**：`layer.duplicate` + `layer.smartObjects.convertToSmartObject` + `filter.cameraRaw` + `layer.setProps`（`blend: "Darken"` 与 `blend: "Lighten"` 独立调 `opacity`）。
- 光学互补色白线精修：空白顶层 + 保护选区 + `paint.cloneStamp`。

### 操作顺序
1. **先归因、除双重锐化**：用 `layer.smartFilter.setVisible` 开关锐化槽位，排查是否对已机内强锐化的 JPEG 或缩图前后叠加了两轮锐化；只保留流程末端的单次受控锐化。
2. **先降彩噪再末置锐化（Blur Early, Sharpen Late）**：若暗部与色差边缘存在明显彩噪，先以温和 `cameraRaw.noiseColor`（配合 `noiseColorDetail`）清彩噪，避免提饱和与锐化把彩噪炸裂成彩斑。
3. **四参定向回调（`layer.smartFilter.setParams`）**：
   - 出现刺眼宽光晕或彩边 → 优先减小 `cameraRaw.sharpenRadius` 与 `sharpenAmount`，压低 `sharpenDetail` 增强光晕抑制；
   - 平坦天空/皮肤/焦外起噪 → 大幅拉高 `cameraRaw.sharpenMasking`（如 60–85）约束回真边缘，视情轻补 `cameraRaw.noiseLuminance`（同步调节 `noiseLuminanceDetail` 防糊）。
4. **强对比边缘专用 `Darken` / `Lighten` 双层控晕**：当雪山山脊、暗旗配亮天等轮廓的**亮白晕边**刺眼而暗边有效时，在修图最末端复制视觉层转 Smart Object 锐化并将混合模式设为 `Darken`（仅留暗晕），再复制一份叠于其上设为 `Lighten` 并将 `opacity` 压至 `0.20–0.50`（按需微调下层 `Darken` `opacity` 0.70–1.00），独立量化控制亮/暗晕；注意在强互补色交界处 1:1 复查逐通道 `Darken`/`Lighten` 无异常彩边。
5. **区分镜头光学互补色白边**：若关闭锐化后蓝天与橙红岩石交界仍留细白线，属光学混色而非单纯过锐，须减少该区锐化叠加，必要时在受控空白层配合保护选区用 `paint.cloneStamp` 沿边柔修。

### 风险与典型失败
- **带噪硬锐 + 强降噪硬盖**：越锐越脏、再猛拉 `noiseLuminance` 盖噪点，产生既生硬又蜡像的怪异伪影。
- **只留单层 `Darken` 忘补少量 `Lighten`**：亮部轮廓边缘显黑发闷。

### 验证与停止条件
- `inspect_region` 1:1 确认高反差边界无刺眼白/黑晕圈与青绿彩边、平坦区洁净无噪，且清晰度收益明确胜过基线即停止；无法挽救时果断 `restore_checkpoint`（允许零额外锐化胜出）。

### 来源定位（书名 / 版本 / 章节）
《摄影的艺术》（Barnbaum）第 11 章；《Photoshop 修色圣典（第5版）》（Margulis）第 6 章 §6.9–6.11（Darken/Lighten 控晕）；*Photoshop LAB Color*（Margulis）Chapter 5（Blur Early, Sharpen Late）；*The Digital Print*（Schewe）Chapitre 3 & 6；《数码摄影后期高手之路》（李涛）Ch 7.2 & 7.4；*The Digital Negative*（Schewe，第 2 版）第 5 章（Blue Edge Fix）。

---
id: failure.skin-plastic-and-over-denoise.005
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - compare_last_edit
  - restore_checkpoint
  - layer.setProps
  - layer.layerMask.edit
  - paint.stroke
  - layer.smartFilter.setParams
  - cameraRaw.texture
  - cameraRaw.clarity
  - cameraRaw.noiseLuminance
  - cameraRaw.noiseColor
---
### 适用条件
- 任何人像皮肤修饰、或风景/夜景/人像执行亮度与色彩降噪后的强制质检守门；专门拦截“蜡像/塑料假脸”“重复克隆模糊油斑”“眼袋卧蚕全抹平的恐怖谷假人”“高 `noiseLuminance` 蜡像水彩糊面”及“过强 `noiseColor` 导致细彩纹理褪色渗边”。

### 禁用与豁免
- 所有涉及皮肤与降噪的 Mode C 任务均无豁免（除非用户明确要求 CGI/二次元光滑塑料风格）。

### 观察证据
- 必须用 `inspect_region` 在 **1:1 原分辨率**下抽检脸颊、眼下、鼻翼、嘴角、颈部交界及高感细节纹理（花瓣/织物/远景灯点），配合 `compare_last_edit` 排查五类过修信号：
  1. **毛孔消失/塑料陶瓷面**：脸部平滑无颗粒，与颈部/手臂/发际线原生颗粒脱节；
  2. **克隆油斑与重复纹**：低硬度 `cloneStamp` 多次叠涂平均掉天然噪点，形成模糊斑块或周期纹理；
  3. **解剖结构抹平**：眼袋、卧蚕、法令纹被 100% 抹平失去立体支撑；
  4. **亮度降噪蜡像化**：`cameraRaw.noiseLuminance` 过高或负向 `texture`/`clarity` 过猛，连同发丝/岩理一起洗成水彩糊面；
  5. **色彩降噪渗边褪色**：`cameraRaw.noiseColor` 过猛导致细小彩色纹理色彩外溢或灰暗褪色。

### 推荐工具
- 检出：`inspect_region`、`compare_last_edit`、`inspect_document`。
- 回调挽救：`layer.setProps`（将修复/柔化层 `opacity` 大幅回调至 `0.30–0.60` 放回真实毛孔与折痕）、`layer.smartFilter.setParams`（回调 `noiseLuminance`/`noiseColor`/`texture`/`clarity`）、`paint.stroke`（在蒙版上涂黑擦回原细节）与 `layer.layerMask.edit`。
- 彻底止损：`restore_checkpoint`（警惕“过度精修虚荣病 / image vanity”）。

### 操作顺序
1. 全图看似“干净光滑”后切忌直接完结，立刻调用 `inspect_region` 对面部关键区与颈/手交界、以及细腻彩色纹理做 1:1 核查。
2. 一旦检出塑料感、水彩糊面或结构抹平：
   - 源自修复/柔化层 → 立即通过 `layer.setProps` 降 `opacity` 放回原生肌理，或用黑色柔笔 `paint.stroke` 在蒙版上擦回眼周折痕与毛孔；
   - 源自 Camera Raw 降噪或负向微反差 → 立刻调用 `layer.smartFilter.setParams` 下调 `noiseLuminance`/`noiseColor` 或回正 `texture`/`clarity`，**宁可保留轻微均匀自然底噪，绝不换取蜡像假面**；
   - 已因多层涂抹无法局部挽回 → 果断 `restore_checkpoint` 重做。

### 风险与典型失败
- **缩略图验收漏网**：只看 `inspect_document` 代理图就交付，1:1 下皮肤早已糊成油漆蜡像。
- **磨平后再强锐化/加假噪点救场**：制造更显眼的数字颗粒假面。

### 验证与停止条件
- `inspect_region` 1:1 证实皮肤毛孔与微纹理连续、脸颈颗粒自然衔接、眼周立体结构保留、细彩纹理无褪色渗边，且观感较原图更精神自然即过关。

### 来源定位（书名 / 版本 / 章节）
*Skin*, 2nd Ed.（Lee Varis，2010）Chapter 5（Retouching / Clone Stamp / Skin Smoothing / Beauty Retouching）、Chapter 8（image vanity）；*The Digital Negative*（Schewe，第 2 版）第 4 章（降噪蜡像与渗边风险）。

---
id: failure.skin-shadow-cast-and-env-pollution.006
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_effective_mask
  - analyze_image
  - select.colorRange
  - select.modify.feather
  - select.deselect
  - layer.newAdjustmentLayer.hueSaturation
  - layer.layerMask.revealSelection
  - layer.layerMask.edit
  - layer.setProps
  - paint.stroke
---
### 适用条件
- 人像在拉反差、提饱和、压暗背景或叠加风格化调色后，出现手臂/下颌/颈窝等皮肤暗部过饱和发脏红或 8-bit 阶梯色带，或户外草地/彩墙/青橙风格调色污染人物皮肤与发梢时。

### 禁用与豁免
- 用户明确要求保留双色舞台光/霓虹染色皮肤阴影的风格化人像，豁免暗部去饱和清理。

### 观察证据
- 物理与视觉规律：**皮肤进入阴影暗部本应趋于更低饱和的中性沉稳**，而非越暗越红橘发光。
- `inspect_region` 1:1 查手臂内侧阴影、下颌投影、颈窝与深肤色暗部，识别突兀浓红/深橘斑块、暗部色阶断层或草地/蓝天反光染上的黄绿/青灰杂色。
- `inspect_effective_mask` 核查保护蒙版与暗部降饱和蒙版的柔边过渡。

### 推荐工具
- `select.deselect` + `select.colorRange`（`shadows` 或采样过艳暗肤）+ `select.modify.feather` + `layer.newAdjustmentLayer.hueSaturation` + `layer.layerMask.revealSelection` + `layer.layerMask.edit` + `paint.stroke` + `layer.setProps`。
- **近似偏差声明**：原书采用全去饱和 `Hue/Saturation` 配合图层样式 `Blend If`（蓝通道拆分滑块）平滑限定于皮肤暗部；PhotoCraft 不支持 `Blend If`，本卡以 `select.colorRange(shadows)` + 充分羽化蒙版 + 适度不透明度的负饱和 `hueSaturation` 近似实现，须严格用 `inspect_effective_mask` 核验过渡以防产生灰泥交界带。

### 操作顺序
1. **先治上游源头**：检查是否因叠加过多 `contrast`、陡曲线、`clarity` 或全局 `saturation` 推爆暗部肤色；优先减弱源头过推幅度。
2. **暗部定向温和退红**：若降源头后皮肤阴影仍过艳发红，先 `select.deselect` 清选区，调用 `select.colorRange` 选 `shadows`（适中 `fuzziness`），经 `select.modify.feather` 充分羽化。
3. **蒙版限定与避让**：建 `layer.newAdjustmentLayer.hueSaturation` 并挂 `layer.layerMask.revealSelection`，针对 `reds`（或全局）温和降饱和（严禁一步拉到 -100 发灰泥），用黑色 `paint.stroke` 在蒙版中擦除深色衣物与背景。
4. **隔离风格调色与环境反光**：若青橙调色或背景压蓝污染了人物皮肤，立刻为该风格层建蒙版擦出皮肤保护区，或针对皮肤局部去黄绿杂色。
5. **复验柔边**：用 `inspect_effective_mask` 与 `layer.setProps(opacity)` 收口过渡。

### 风险与典型失败
- **羽化不足或去饱和过猛**：亮肤与暗肤之间出现死灰发脏的“泥巴分界带”。
- **风格调色忘保肤色**：背景氛围好看了，人物脸色却沦为病态青绿或蜡灰。

### 验证与停止条件
- `inspect_region` 1:1 确认手臂、下颌与颈窝暗部过渡柔顺，脏红过饱和与色带消失、肤色阴影自然沉稳且无灰泥感即停止。

### 来源定位（书名 / 版本 / 章节）
*Skin*, 2nd Ed.（Lee Varis，2010）Chapter 3（The Color of Skin）、Chapter 7（Last Minute Fixes）；按 PhotoCraft 无 `Blend If` 约束转译。

---
id: failure.mask-leakage-and-edge-halo.007
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - inspect_mask
  - inspect_effective_mask
  - inspect_effective_filter_mask
  - layer.layerMask.edit
  - paint.stroke
  - layer.setProps
  - restore_checkpoint
---
### 适用条件
- 任何使用局部选区、图层像素蒙版、矢量蒙版或智能滤镜蒙版进行压暗天空、提亮主体、局部调色、背景虚化或分频锐化之后；专门检出蒙版漏选、亮暗光晕接缝、硬切锯齿与智能滤镜蒙版羽化失效。

### 禁用与豁免
- 仅纯全局调整且未挂载任何蒙版时可跳过本卡。
- 严禁仅凭 `inspect_mask`（原始 U8 通道）或 `inspect_document` 的红色低覆盖叠加判定“蒙版过渡已柔滑无漏边”。

### 观察证据
- **四步蒙版排错证据链**：
  1. `inspect_mask`（仅核查原始绘制是否有漏涂空洞）；
  2. `inspect_effective_mask`（核查图层像素/矢量蒙版经 `density`/`feather` 计算后的真实有效覆盖）；
  3. `inspect_effective_filter_mask`（核查智能滤镜蒙版真实覆盖——牢记引擎**忽略其 `feather` 标志**）；
  4. `inspect_region`（1:1 最终合成画面直查交界线是否现白边、暗边、色相渗漏或锐度断崖）。

### 推荐工具
- 观测检出：`inspect_effective_mask`、`inspect_effective_filter_mask`、`inspect_mask`、`inspect_region`、`inspect_document`。
- 修复止损：`layer.layerMask.edit`（精调 `feather` 与 `density`）、`paint.stroke`（`target: "mask"` 柔边细补漏选/溢出区）、`layer.setProps`（降调色层幅度或 `opacity` 减轻跨边界落差）、`restore_checkpoint`。

### 操作顺序
1. 在 `inspect_document` 全图下初查压暗天空后的山脊/树梢/建筑边是否冒出一圈不自然的亮光晕或死灰断层。
2. 对问题图层调用 `inspect_effective_mask`（若为智能滤镜蒙版则调 `inspect_effective_filter_mask`）并结合 1:1 `inspect_region` 定位根因：
   - **选区漏选/硬切**：用 `layer.layerMask.edit` 调整与景深边缘尺度匹配的 `feather`，并用低流量 `paint.stroke(target="mask")` 修齐边缘；
   - **智能滤镜蒙版硬边**：切勿反复调大滤镜蒙版 feather，改把局部滤镜迁至独立复制的 Smart Object 层并挂接支持完整羽化的**图层像素蒙版**；
   - **跨蒙版影调落差过猛（如单降蓝明度压死天空或双层参数未对齐）**：先减弱调整幅度或改用温和渐变曝光过渡，双层分频时确保两层基础影调/色彩完全一致。
3. 复调 `inspect_effective_mask` 与 1:1 `inspect_region` 确认接缝彻底隐形。

### 风险与典型失败
- **错把羽化半径设太大导致“大白光晕”**：对硬建筑/山脊边缘套用过宽羽化再猛压天空，在山脊外圈拉出一道宽亮光环。
- **迷信 `inspect_mask` 漏检智能滤镜硬边**：原始蒙版看着平滑，实际渲染忽略 feather 导致 1:1 切出刀割线。

### 验证与停止条件
- `inspect_effective_mask` 覆盖准确贴合目标边界，`inspect_region` 1:1 最终合成画面交界处自然无亮/暗晕边、无漏色渗边与锐度断崖。

### 来源定位（书名 / 版本 / 章节）
《数码摄影后期高手之路》（李涛）Ch 10.9；*Adobe Photoshop CS4 for Photographers*（Evening）Chapter 10；*The Digital Negative*（Schewe，第 2 版）第 4 章；结合 PhotoCraft `effective_masks` 与 `editor.py` 实测约束。

---
id: failure.upscale-aliasing-and-proxy-blindness.008
support: Native
capability_refs:
  - inspect_region
  - inspect_document
  - analyze_image
  - compare_last_edit
  - image.imageSize
  - restore_checkpoint
  - edit.undo
  - layer.setAdjustment
  - layer.smartFilter.setParams
---
### 适用条件
- 执行尺寸重采样（`image.imageSize`）后或交付终检前，检出 1:1 斜线阶梯锯齿、超限插值模糊崩坏、端点细节压死，或因仅凭缩略代理预览（proxy）盲检导致漏缺陷。

### 禁用与豁免
- **硬禁令**：严禁仅凭非 100% 缩放预览（`proxy: true`）宣告锐度、锯齿或色带合格——低倍率视图会完全掩盖低分辨率瓦解与斜线锯齿。
- 对本意营造剪影或灯点镜面反光的合理 0/255 像素，勿误判为裁切故障。

### 观察证据
- `inspect_document` 核对真实文档像素宽高与原图缩放倍率，并检查 `proxy` 标识。
- `inspect_region` 1:1 检查斜线建筑/栏杆锯齿、细节糊块与边角残边。
- `analyze_image` 与 `compare_last_edit` 排查意外大规模 0/255 端点裁切。

### 推荐工具
- 检出：`inspect_region`、`inspect_document`、`analyze_image`、`compare_last_edit`。
- 修复：`restore_checkpoint` / `edit.undo` 退回缩放前母版，改用 `image.imageSize`（`resample: "bicubic" | "lanczos"`）并在合理倍率内重采；端点压死则用 `layer.setAdjustment` / `layer.smartFilter.setParams` 回调黑白场与反差。

### 操作顺序
1. **排查重采样与超限放大**：若 `inspect_region` 1:1 暴露斜线锯齿（误用 `nearest`/`bilinear`）或将小图强行放大远超 200% 造成画质瓦解，立即 `restore_checkpoint`（或 `edit.undo`）退回母版。
2. **正确插值或诚实告知分辨率上限**：改用 `bicubic` 或 `lanczos` 在合理倍率内重采；若源图物理像素先天不足，明确告知用户分辨率上限，不靠硬拉放大再猛锐化掩耳盗铃。
3. **补救端点压死**：若关键暗部压成 0 值死块或重要浅色纹理顶死 255，回调过激的黑白场与反差参数，为精细纹理留出必要阶调余量。
4. 重新完成 1:1 多区与直方图核验后方可放行。

### 风险与典型失败
- **放大糊掉后猛拉锐化补救**：把插值马赛克与噪点锐化成难看粗麻点。
- **代理图盲检带病交付**：导出大图后暴露明显阶梯锯齿、边角白条或大块死黑。

### 验证与停止条件
- `inspect_region` 1:1 斜线顺滑、纹理干净无马赛克与色带，`analyze_image` 无非预期端点裁切即排除故障。

### 来源定位（书名 / 版本 / 章节）
*Imprimer ses photographies / The Digital Print*（Jeff Schewe，2014）Chapitre 3（L1588–1593、L2087–2166 插值与放大上限）、Chapitre 5（低倍率掩盖锯齿实证）、Chapitre 6（交付排错）。

---
id: failure.algorithm-drift-and-adaptation-stop.009
support: Conceptual
capability_refs:
  - filter.cameraRaw
  - inspect_document
  - inspect_region
  - compare_last_edit
  - list_checkpoints
  - restore_checkpoint
  - layer.setProps
  - layer.smartFilter.setVisible
  - edit.undo
---
### 适用条件
- 任何连续执行 3 步以上审美调整后的中段复盘、使用 `filter.cameraRaw` 后怀疑参数响应偏离预期、以及交付前最终决定“收手 / 回退 / 保留原图”的关键关口。

### 禁用与豁免
- Mode A 仅用于诊断风险提示，严禁调用 `restore_checkpoint`/`edit.undo` 等写工具。
- Mode B 机械指令完成核验即结束，不走本审美止损复评。
- 若用户显式要求夸张特效，放宽“后期痕迹隐身”标准，但仍须排查无意算法漂移与画质崩坏。

### 观察证据
- **算法漂移核查**：将 `filter.cameraRaw` 的 `compare_last_edit` 与 `inspect_region` 实际像素响应对照预期——PhotoCraft 与 Adobe PV2012/ACR 虽参数同名，但底层实现并不保证数学等价，严禁盲套教材数值。
- **外部观者抽离复审**：通过 `inspect_document`、`list_checkpoints` 与初始原图检查点并列对照，检验三问：
  1. 技巧痕迹是否盖过画面情绪本身？
  2. 是否陷入“视觉适应滑坡（Adaptation Drift）”——步步微加后麻木习惯了过饱和/过反差？
  3. 抛开已投入的复杂步骤（对抗沉没成本偏误），当前成片是否真的比原图更打动人且未伤保护区？

### 推荐工具
- 对照取证：`inspect_document`、`inspect_region`、`compare_last_edit`、`list_checkpoints`。
- 止损回退：`layer.setProps`（降不透明度/关层）、`layer.smartFilter.setVisible`、`edit.undo`、`restore_checkpoint`。

### 操作顺序
1. **打破“参数同名 = 效果等价”假设**：所有 `filter.cameraRaw` 滑杆一律按小步实测反馈闭环微调，绝不照抄书上固定数字。
2. **强制阶段拉远对照原图**：每完成一阶段就与原点检查点或 `layer.smartFilter.setVisible(false)` 切比，重置眼睛适应基准。
3. **执行原图竞争与果断减法**：凡无法说清净视觉增益的图层直接关闭或降 `opacity`；若多步编辑后画面发焦、人工或伤及保护区，立刻 `restore_checkpoint` 回退——**把“保留原图或极微调”视作高水准的专业裁决而非失败**。

### 风险与典型失败
- **温水煮青蛙式过修**：单步看似“清晰了一点”，十步叠加彻底失真。
- **沉没成本自辩**：舍不得放弃辛苦画的复杂蒙版和多层曲线，硬把不如原图的版本交付出去。

### 验证与停止条件
- 同时满足：① 意图卡 `stop_when` 达成；② 1:1 保护区完好无人工伪影；③ 技术隐身于情绪之后；④ 相对原图及前序检查点具有明确净优势（或明确选择原图胜出）——即刻停手交付。

### 来源定位（书名 / 版本 / 章节）
《摄影的艺术》（Barnbaum）第 7、10、11、14、18 章；《RAW格式数码照片处理专业技法》（Schewe，第 2 版）第 3–4 章；《数码摄影后期高手之路》（李涛）Ch 1.3；并对齐 `docs/aesthetic-skills-plan.md` §7 执行红线。

---
id: failure.unsupported-capabilities-gate.010
support: Unsupported
capability_refs:
  - inspect_document
  - analyze_image
  - search_commands
  - describe_command
  - pause
  - handoff
  - export_document
---
### 适用条件
- 当用户请求或参考书籍/教程技法涉及以下任一 PhotoCraft `0.10.0` **明确不支持**的能力时，必须第一时间触发本硬拦截门禁：
  1. **16-bit / 32-bit 通道编辑与多曝光 HDR 合成**（多张包围曝光自动对齐 Merge to HDR、32-bit 色调映射、传感器级 12/14-bit 线性高光无损找回、真 Kelvin 线性白平衡重算）；
  2. **非 RGB 色彩空间与 ICC 管理**（LAB、CMYK、ProPhoto/Adobe RGB 编辑、Assign/Convert Profile、印刷软打样、跨未校准设备 WYSIWYG 保证）；
  3. **未放行混合模式**（`Linear Light`、`Hard Light`、`Color Dodge/Burn` 等；`Soft Light`/`Color`/`Luminosity` 经色块/灰阶/蒙版/重开/撤销实测后已原生放行）；
  4. **高端人像与通道运算滤镜**（频率分离 Frequency Separation、液化 Liquify、高反差保留 High Pass、表面模糊 Surface Blur、`Apply Image`、`Calculations`、Channel Mixer、`Blend If` 混合颜色带、单通道独立模糊/锐化）。

### 禁用与豁免
- **零豁免硬禁令**：严禁编造未注册命令、严禁静默用不成立的替代工具冒充原技法（包括但不限于：用 `edit.transform.warp` 冒充液化瘦脸、用整层 `filter.blur.gaussianBlur` 冒充频率分离或 AB 通道模糊、用 `Overlay` 冒充 `Luminosity`/`Color`、对全通道 255 死白宣称已做传感器高光找回、或对无配置文件宽色域图谎称已完成 ICC 转换）。

### 观察证据
- 对照 `generated/capability-index.json` 的 `pipeline_constraints`（`color_space: RGB`, `bit_depth: 8`, `blend_modes` 共 9 种、`filters` 仅 2 种、`unsupported_notable` 8 项），并可调用 `search_commands` / `describe_command` 核实目标命令 `wrapped: false`。
- 若涉及疑似已截断高光、局部区域失控或无配置文件灰淡图，辅以 `inspect_document`、`analyze_image`、`analyze_region` 与 `compare_checkpoint`（核查保护区越界变化）出具实测证据。

### 推荐工具
- 边界核查：`inspect_document`、`analyze_image`、`search_commands`、`describe_command`。
- 外部协作出口：用户坚持需要原版 `Unsupported` 能力时，提供两条合法路径——① `pause` + `handoff` 导出独占 `.pcraft` 副本供人类外部处理后再 `resume`；② `export_document` 写出 `.pcraft` / pilot `.psd` / `.png` 移交专业软件（如 Lightroom/Photoshop 16-bit/CMYK/Liquify 流程）。

### 操作顺序
1. **即时透明披露**：识别出请求或书籍步骤命中 `Unsupported` 清单后，第一时间清晰告知 PhotoCraft 当前的 RGB 8-bit 与受控工具边界，绝不糊弄或硬试报错。
2. **拆解真实视觉目标**：追问或提炼用户背后真正想达到的观感（例如“想拉开相近色差”“想自然减轻眼袋”“想控高光不死白”）。
3. **提供诚实二选一路径**：
   - **路径 A（受控近似替代）**：说明具体偏差后，转用本 Skill 库内已验证的 `Native`/`Approximate` 方案（如单图尚存灰阶分区平衡、空白顶层点修、双层 `Darken`/`Lighten` 控晕、`select.colorRange`+羽化蒙版）；
   - **路径 B（外部交接/导出）**：若必须严格执行 16-bit/LAB/CMYK/液化/频率分离/多图 HDR，调用 `pause` + `handoff` 或 `export_document` 交由外部软件完成，停止越界操作。

### 风险与典型失败
- **幻觉能力与强行伪装**：拿错误工具硬凑“平替”（如用网格变形扯歪背景冒充液化、拉 `-100` 高光把死白压成脏灰块），不仅达不到目标，反而彻底毁坏原片。
- **静默破坏色彩管理预期**：对需要 CMYK 印刷或广色域 ICC 交付的商业稿件未提前披露 sRGB 8-bit 限制，造成交付事故。

### 验证与停止条件
- 已向用户诚实、准确说明引擎边界与不支持项，未发送任何越界/伪装命令；待用户确认采用路径 A 或路径 B 后再继续，否则立即停止。

### 来源定位（书名 / 版本 / 章节）
综合全部 7 份 Wave-1 边界卡：《摄影的艺术》（Barnbaum）第 8、11 章；《Photoshop 修色圣典（第5版）》（Margulis）第 4、5、8、13、16、18 章；*Addendum to Photoshop Restoration & Retouching*（Eismann）16-bit 章节；*Photoshop LAB Color*（Margulis）Chapter 1–10；*Skin*, 2nd Ed.（Varis）Chapter 5–7；*Real World Color Management*, 2nd Ed.（Fraser 等）Chapter 1–18；*The Digital Negative*（Schewe，第 2 版）第 1–3 章；并严格对齐 `generated/capability-index.json` 与 `docs/aesthetic-skills-plan.md` §2。
