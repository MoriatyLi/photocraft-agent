# PPW 多阶段色彩与反差分离专题（RGB 8-bit 近似工作流）

> **诚实引擎边界声明**：本专题源自 Dan Margulis《Photoshop 修色圣典（第 5 版）》（PPW 思想体系），必须第一时间诚实声明 **PhotoCraft CLI `0.10.0` 当前仅支持 RGB 8-bit 管线**——**无** LAB、**无** CMYK、**无** `Linear Light` 混合模式、**无** `Apply Image` / `Calculations` / `Blend If` / `High Pass` / `Selective Color` / 大半径 USM（不过经实测已原生放行 **`Luminosity`**、**`Color`** 与 **`Soft Light`** 混合模式，可在 RGB 8-bit 内实现真正的明度层/色彩层分离）。本文件严禁照搬 Photoshop 独占动作流或 CMYK/LAB 配方，而是将 PPW 最核心的**阶段规划、明度与色彩职责分离、保守保底（WNTL）vs 进取分支竞评、以及末置 `Darken`/`Lighten` 独立控晕**思想，严谨转译为受控 RGB 8-bit 工作流。

## RGB 8-bit 近似 PPW 阶段与能力边界总览

| 阶段 | PPW 核心目标 | PhotoCraft 受控路径 | 能力等级 | 关键偏差与防线 |
|---|---|---|---|---|
| **Stage 0：动刀前 5 问** | 明确目标、硬伤、保护区、是否开局即需蒙版、边缘硬柔；`create_checkpoint` 锚定原图 | `inspect_document` + `analyze_image` + `create_checkpoint` | **`Native`** | 与原书思想完全一致，杜绝乱序与过早锐化 |
| **Stage 1：端点与偏色基线** | 先确立合法黑白参考端点、消除系统性色偏，产出无争议的“保底 WNTL 版” | `curves`（分通道）/ `levels` / `colorBalance(preserveLuminosity: true)` / `photoFilter` | **`Native`** | 无 CMYK 墨量读数与 LAB 中心轴，严守 8-bit 防单通道剪切 |
| **Stage 2：局部反差与色彩解耦** | 分别雕琢明暗立体感与色彩分离，避免互扰 | `curves`（切 `blend: "Luminosity"`）与独立校色层（切 `blend: "Color"`）或 `cameraRaw` 反差 + `vibrance` 回调 + 独立 `opacity` | **`Native` / `Approximate`** | 已原生开放 `Luminosity`/`Color` 解耦，但无 LAB 宽色域，极亮/极暗边界仍需防 8-bit 剪切 |
| **Stage 3：分支竞评与过冲回拉** | 对比“原图 vs 保底 WNTL 版 vs 进取版”；允许适度过冲再用 `opacity` 回调 | `create_branch` / `switch_branch` / `restore_checkpoint` + `layer.setProps(opacity)` | **`Native`** | 过冲阶段严禁切平 0/255，切忌看久过冲版产生视觉适应 |
| **Stage 4：末置锐化与双层控晕** | 最后统一锐化，分别控制刺眼亮晕带与暗晕带 | Smart Object `filter.cameraRaw` 锐化 + `Darken` / `Lighten` 双层独立调 `opacity` | **`Native`** | PhotoCraft 原生开放 `Darken` 与 `Lighten`，1:1 需核查极高饱和互补色交界 |
| **禁区项（严禁尝试）** | LAB A/B 劈色、CMYK K 通道锐化、`Apply Image` 混绿通道、`Blend If` 排天空、错误 ICC 提亮 | 拒绝伪造参数；透明告知边界或 `pause` + `handoff` 外部接力 | **`Unsupported`** | 绝不用 `Overlay` 冒充 `Luminosity`/`Color` |

---

## 卡片 1：动刀前 5 问与严格阶段次序锁

---
id: technique.ppw.pre-edit-five-questions.001
support: Native
capability_refs:
  - inspect_document
  - analyze_image
  - create_checkpoint
  - layer.newAdjustmentLayer.curves
  - filter.cameraRaw
---

### 适用条件
- 启动复杂 Mode C 综合审美后期（尤其是同时存在曝光跨度、偏色、局部反差不足与锐化需求的多缺陷照片），按 PPW 纪律先完成全局体检与阶段规划时。

### 禁用与豁免
- Mode A（只读评片）仅执行 5 问诊断并书面给出方案，严禁调用写入命令或建检查点；Mode B（精确机械指令）仅核查目标命令前置条件。

### 观察证据
- 通过 `inspect_document` 识别主视觉、保护区、复杂局部冲突（如双光源、天空与人物并存）及画面主要边缘形态（硬朗建筑/岩石 vs 柔和皮肤/雾气）；
- 通过 `analyze_image` 检查 R/G/B 三通道直方图跨度、端点空隙与单通道剪切比例。

### 推荐工具
- 体检与锚定：`inspect_document`、`analyze_image`、`create_checkpoint`；后续分阶段承载：`layer.newAdjustmentLayer.curves`、`filter.cameraRaw`。

### 操作顺序
1. **强制停顿完成“动刀前 5 问”**：
   - ① 首要修正目标是什么？哪些核心区域必须保护，哪些非核心区域可适度让步？
   - ② 是否存在必须最先清除的硬伤（严重色偏、大面积高光/暗部失衡）？
   - ③ 高光或 3/4 调阴影里是否存在绝不能糊掉的关键纹理细节？
   - ④ 是否从一开始就需要局部蒙版隔离（如天空/肤色/混合光源），避免修到一半才打补丁？
   - ⑤ 主体边缘是锐利硬边还是柔和渐变（提前决定末端锐化半径与是否需要双层控晕）？
2. 调用 `create_checkpoint` 固化原图基线，让原图始终保留在最终竞争席位。
3. **锁死三段顺序，严禁提前越界**：
   - 第一阶段：全局端点、基础影调与系统性偏色修正；
   - 第二阶段：局部反差、色彩分离与蒙版精调；
   - 第三阶段：末置降噪与锐化控晕（在此之前严禁提前拉锐化或过早猛推饱和度）。

### 风险与典型失败
- **过早锐化或过早强拉饱和**：后续大幅曲线会把锐化白黑晕带、噪点与未纠净的色偏成倍放大成刺眼人工痕迹。
- **中途仓促补蒙版**：未提前预判天空与肤色冲突，全局调坏后再层层叠补丁导致 8-bit 断层。

### 验证与停止条件
- 5 问结论已完整落入预视觉化意图卡且原图检查点已创建；每完成一个阶段即核对意图卡，已达标则直接止步，不机械硬跑完所有阶段。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 3 章 §3.2（L2148–L2151）、第 9 章 §9.4–9.5（L5235–L5272）、第 19 章 §19.2（L10620–L10629）、第 20 章“自测表”（L11288–L11329）。

---

## 卡片 2：端点与偏色基线 + 曲线反差与饱和度解耦回调（RGB8 近似）

---
id: technique.ppw.endpoint-cast-and-luma-color-decouple.002
support: Approximate
capability_refs:
  - inspect_document
  - inspect_region
  - analyze_image
  - layer.newAdjustmentLayer.levels
  - layer.newAdjustmentLayer.curves
  - layer.newAdjustmentLayer.colorBalance
  - layer.newAdjustmentLayer.photoFilter
  - layer.newAdjustmentLayer.vibrance
  - layer.newAdjustmentLayer.hueSaturation
  - layer.setProps
  - filter.cameraRaw
  - cameraRaw.contrast
  - cameraRaw.vibrance
  - cameraRaw.saturation
---

### 适用条件
- 画面同时存在“发灰平淡（明暗立体感弱）”与“偏色/饱和度失衡”，需要在 RGB 8-bit 下把“端点与偏色校准”“明暗反差塑造”与“色彩纯度控制”拆层解耦，防止一拉 S 曲线就把肤色推成橘红或把天空/花瓣推爆时。

### 禁用与豁免
- **引擎偏差硬声明（`Approximate`）**：原书借助 LAB（L 与 A/B 物理正交）及图层 `Luminosity` / `Color` 混合模式实现零耦合；PhotoCraft **没有 LAB、也没有 `Luminosity` 和 `Color` 混合模式**。本卡用“单责分层 + RGB 曲线反差后配对反向饱和度回调 + 独立 `opacity` 平衡”做近似解耦，存在轻微色相-明度交叉残余，因此每层幅度必须克制，且严禁用 `Overlay` 冒充 `Luminosity`。
- 画面仅需极轻微单一微调、未引发色彩与反差互扰时，无需过度拆层。

### 观察证据
- 通过 `inspect_document` 与 `inspect_region` 分开审视两个维度：① “若忽略颜色只看明暗骨架，主体立体感够不够？”② “若忽略明暗，中性灰与记忆色有没有系统性色偏或过艳？”；
- 通过 `analyze_image` 核查施加对比度曲线后，R/G/B 三通道间距是否过度扩张、是否有单通道提前逼近 0 或 255。

### 推荐工具
- **端点与偏色层（尽量保明度）**：`layer.newAdjustmentLayer.levels`（或温和分通道 `curves`）、`layer.newAdjustmentLayer.colorBalance`（必开 `preserveLuminosity: true`）、`layer.newAdjustmentLayer.photoFilter`（必开 `preserveLuminosity: true`）；
- **明暗反差层**：独立复合 `layer.newAdjustmentLayer.curves` 或 Smart Object `filter.cameraRaw`（`contrast`/点曲线）；
- **RGB 耦合饱和度回调层**：紧随反差层之上的负向 `layer.newAdjustmentLayer.vibrance` 或分色 `layer.newAdjustmentLayer.hueSaturation`（微降过艳色段 `saturation`）；配合 `layer.setProps` 独立调各层 `opacity` 与 `visible`。

### 操作顺序
1. **单层单责立基线**：若严重偏色会干扰明暗判断，先用 `colorBalance(preserveLuminosity: true)`、中性参照 `levels` 或分通道 `curves` 消除系统性偏色并锚定合法端点（保留有意留黑/留白与镜面高光）；不在同一条曲线里既猛纠色偏又猛拉 S 型反差。
2. **独立叠建明暗反差层**：新建独立 `layer.newAdjustmentLayer.curves` 拉陡主体所在明度段，建立清晰三维立体感，此时专注明暗结构，暂时容忍 RGB 耦合带来的轻微增艳。
3. **关键补偿——显式回调耦合饱和度**：立即检查高饱和区域与人像肤色；一旦发现曲线拉陡导致面部变橘红或蓝天/晚霞过艳，马上在上方叠加轻微负向 `layer.newAdjustmentLayer.vibrance` 或针对过艳色域微降 `hueSaturation` 的 `saturation`（如 `-5` 到 `-15`），把纯度压回自然可信区间。
4. **双轴微调收敛**：通过 `layer.setProps` 交替切换明暗层与色彩层的 `visible` 核验各自净收益，再独立微调两层 `opacity`，近似达成 PPW 的“对比度 vs 色彩”平衡。

### 风险与典型失败
- **误以为 RGB 复合曲线只改明度**：拉完反差不做饱和度回调，直接造出廉价“假 HDR 糖水片”与橘红塑料脸。
- **错用 `Overlay` 充当 `Luminosity`**：同步剧烈引爆对比度与饱和度，撕裂 8-bit 阶调。
- **反复叠建过多调整层**：多次推拉累加造成 RGB 8-bit 阶调损耗与色带。

### 验证与停止条件
- 交替隐藏/显示色彩层与反差层，确认每层职责纯净无明显副反应；
- `analyze_image` 无意外单通道截断、`inspect_region` 1:1 确认主体立体感增强且肤色/高饱和区自然克制即停止。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 4 章 §4.1–4.5（L2550–L2798）、第 8 章 §8.1–8.2（L4667–L4734）、第 9 章 §9.5（L5285–L5288）、第 20 章（L11450–L11454）。

---

## 卡片 3：`create_branch` 对比“原图 vs 保底 WNTL 版 vs 进取版”与过冲回拉

---
id: technique.ppw.branch-wntl-vs-aggressive.003
support: Native
capability_refs:
  - inspect_document
  - inspect_region
  - compare_last_edit
  - create_checkpoint
  - restore_checkpoint
  - list_checkpoints
  - create_branch
  - switch_branch
  - layer.newAdjustmentLayer.curves
  - layer.duplicate
  - layer.setProps
---

### 适用条件
- 面对存在显著审美取舍（“保守稳妥 vs 进取立体”、“局部压高光幅度”、“强烈氛围 vs 自然纪实”）或缺乏唯一数值标准的主观增强阶段，需要用多候选版本客观竞评并严防过修沉没成本时。

### 禁用与豁免
- Mode B 简单确定性指令或极轻微单步微调无需建分支徒增开销；Mode A 严禁建分支或修改文档。
- **RGB 8-bit 过冲红线**：在进取分支上使用“适度过冲再降 `opacity` 回拉”时，**严禁在过冲阶段把重要高光或阴影硬切平到 255 / 0 平台**——已被切死的细节绝不会因为降不透明度而复生，只会叠加出惨白/死黑半透明叠影。

### 观察证据
- 通过 `inspect_document` 全图缩略图与 `inspect_region` 1:1 裁片，三方同台对照：**原图基线 vs 保底 WNTL 检查点 vs 进取分支**；
- 通过 `compare_last_edit` 量化最近一步激进操作的真实像素变动，防止“主观觉得更猛实则伤及保护区”。

### 推荐工具
- 版本安全网与并行分叉：`create_checkpoint`、`list_checkpoints`、`restore_checkpoint`、`create_branch`、`switch_branch`；
- 非破坏性过冲回调：独立 `layer.newAdjustmentLayer.curves`（或其他调整层）/ `layer.duplicate` + `layer.setProps`（平滑下调 `opacity` 至 `0.40–0.75`）。

### 操作顺序
1. **先建原图基线，再出“保底 WNTL 版”**：开局已有原图检查点；第一轮先完成无争议的稳健改善（去硬伤、立自然端点与温和层次），形成几乎所有观者都会认可“确实比原图更好且无瑕疵”的 **WNTL（What's Not to Like）版本**，立即 `create_checkpoint` 固化。
2. **用 `create_branch` 探索进取版**：想尝试更大胆的局部立体感、近似色分离或戏剧化氛围时，调用 `create_branch` 分叉，绝不在唯一主线上直接赌博叠高风险操作。
3. **在进取分支施展“适度过冲再回拉”**：于独立非破坏性调整层上将单次增强略推过预期约 20%–35%（严守防 0/255 切平底线），借此看清效果上限与最早出瑕疵的脆弱区，随后用 `layer.setProps` 将该层 `opacity` 下拉至 `0.40–0.75` 甜点区。
4. **重置视觉适应并三方终审止损**：利用 `switch_branch` 与 `inspect_document` / `inspect_region` 在**原图、保底 WNTL、进取版**间切换重置眼睛适应：
   - 进取版净收益清晰且零保护区损伤 → 采纳或折中微降不透明度；
   - 收益模糊或出现光晕/色带/肤色污染 → 果断 `switch_branch` 回保底 WNTL 版止损；
   - 若连保底版对比原图都无明确胜算 → `restore_checkpoint` **直接保留原图**。

### 风险与典型失败
- **沉没成本舍不得回退**：花了很多步修图却不愿承认不如保底版或原图，把过修版硬交出去。
- **视觉适应锚定偏差**：长时间盯着过冲浓艳版再调低一点，实际仍远超自然上限——必须切回原图基准校准眼睛。

### 验证与停止条件
- 最终胜出分支同时通过两关：① 全图与缩略图下明确优于被淘汰候选（或坦诚由原图胜出）；② 1:1 `inspect_region` 确认所有保护区零人工伪影，即锁定交付版本。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 1 章 §1.1（L931–L960）、第 2 章 §2.12（L1876–L1889）、第 9 章 §9.1（L5105–L5110）、第 17 章 §17.1–17.4（L9621–L9739）、第 20 章 §20.6（L11470–L11471）。

---

## 卡片 4：末置锐化与 `Darken` / `Lighten` 双层独立控晕

---
id: technique.ppw.final-sharpen-darken-lighten-halo.004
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
  - layer.setProps
---

### 适用条件
- PPW 流程最末端的锐化收口阶段，尤其适用于高反差边界（雪山山脊对晴空、深色建筑檐口对亮天、逆光发丝、植物尖刺或金属高光轮廓），常规单层锐化后**亮晕带（白边）刺眼发假**，而暗晕带却能显著提升清晰度时。

### 禁用与豁免
- 轻度单层锐化在 1:1 下已无任何可见白边或黑边时，无需额外搭建双层。
- 必须在影调、色彩与几何全部最终定型后置于栈顶执行——若中途再改底层内容会导致锐化副本错位。

### 观察证据
- 必须在 `inspect_region` 1:1 裁片下审视高反差交界两侧：分别辨识亮侧泛白的**亮晕带**与暗侧加深的**暗晕带**，判断究竟是白边产生廉价数码感，还是暗边过黑显闷。

### 推荐工具
- `layer.duplicate` + `layer.smartObjects.convertToSmartObject` + `filter.cameraRaw`（`sharpenAmount`、`sharpenRadius`、`sharpenDetail`、`sharpenMasking`）；
- PhotoCraft 原生支持的双晕分离模式：`layer.setProps`（`blend: "Darken"` 与 `blend: "Lighten"` 各自独立调节 `opacity`）。

### 操作顺序
1. **复制最终画面层转 Smart Object 并施加清晰锐化**：确认全图调色定型后，复制视觉主体层转为智能对象，在 `filter.cameraRaw` 中施加足以立住轮廓但不炸噪点的锐化参数（按题材配好 `sharpenRadius` 与 `sharpenMasking`）。
2. **中层设 `Darken` 仅留暗晕、彻底灭白边**：调用 `layer.setProps` 将该锐化层设为 `blend: "Darken"`（“只许变暗、不许变亮”），刺眼亮晕带瞬间归零，同时保留紧实暗勾边。
3. **顶层复制设 `Lighten` 低不透明度按需回补亮晕**：仅留 `Darken` 有时会令高光物体轮廓略显发黑沉闷；再 `layer.duplicate` 一份相同锐化层置于其上，调用 `layer.setProps` 设为 `blend: "Lighten"` 并将 **`opacity` 压低至 `0.20–0.50`**，按需微调中层 `Darken` 的 `opacity`（常规 `0.70–1.00`；若是极端暗调夜景反觉暗边过黑，则反过来调低 `Darken` 层）。
4. **1:1 极高饱和边界复查**：用 `inspect_region` 与 `compare_last_edit` 确认轮廓利落、刺眼白边消失，且极高饱和互补色交界未因 RGB 逐通道 `Darken`/`Lighten` 出现异常彩边。

### 风险与典型失败
- **只留单层 `Darken` 忘补少量亮晕**：高光云边或浅色主体边缘显得发暗发脏。
- **互补色交界彩边漏检**：PhotoCraft 的 `Darken`/`Lighten` 逐 RGB 通道取极值，若在极鲜艳红绿/蓝黄交界 1:1 发现轻微彩边，应降低两层 `opacity` 或收小 `sharpenRadius`。

### 验证与停止条件
- `inspect_region` 1:1 抽检山脊、建筑檐口、发丝与高光物体：边缘清晰挺拔、刺眼白晕消失或不可察觉、无发黑死边与异常彩边即完成终检收口。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 6 章 §6.9–6.11（L3972–L4152）、第 17 章 §17.6（L9843–L9847）。

---

## 卡片 5：PPW 不可执行原生配方禁区与安全转译路由

---
id: technique.ppw.unsupported-native-recipes.005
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
- 当用户直接口述或参考传统 PPW / Dan Margulis 经典动作配方（如“切到 CMYK 只锐化 K 通道”“转 LAB 拉 AB 曲线”“用 `Apply Image` 把绿通道以 `Luminosity` 叠到 RGB 上”“用 `Blend If` 排除蓝天”“指定错误 RGB 配置文件提亮”）时，立即触发本护栏。

### 禁用与豁免
- **硬禁令（无豁免）**：在 PhotoCraft CLI `0.10.0` 当前受控基线下，**严禁调用、猜造或假定存在**以下能力：
  - 色彩空间与配置：`CMYK`、`LAB`、16-bit 编辑、ICC 配置文件指定/转换（含错误配置文件法）；
  - 混合模式：`Luminosity`、`Color`、`Soft Light`、`Linear Light`；
  - 通道与滤镜：`Apply Image`、`Calculations`、`Channel Mixer`、`Blend If`、`Selective Color`、`Surface Blur`、`High Pass`、原生 `Shadow/Highlight`、半径超 `3.0 px` 的大半径 USM（HiRaLoAm 局部反差）。

### 观察证据
- 对照 `generated/capability-index.json` 的 `pipeline_constraints.unsupported_notable`，或在不确定时主动调用 `search_commands` / `describe_command` 实时核实 live 受控边界。

### 推荐工具
- 边界核查：`search_commands`、`describe_command`；
- 合法转译路由：
  - 明度/色彩分工 → 卡片 2（`technique.ppw.endpoint-cast-and-luma-color-decouple.002`，`Approximate`）；
  - 低饱和相近色分离 → [lab-inspired.md](lab-inspired.md) 卡片 2（`Approximate`）；
  - 黑白单通道特征模拟 → [monochrome.md](../subjects/monochrome.md) 卡片 2（`Approximate`）；
  - 亮/暗晕带分离锐化 → 卡片 4（`technique.ppw.final-sharpen-darken-lighten-halo.004`，`Native`）；
- 若用户坚持必须执行原版 CMYK/LAB/`Apply Image` 流程 → `pause` + `handoff` 导出 `.pcraft` 移交外部工具，完成后 `resume`。

### 操作顺序
1. 识别需求中命中的 Photoshop 独占能力。
2. 第一时间向用户诚实说明 PhotoCraft 当前为 RGB 8-bit 管线、无该原生命令或混合模式，不隐瞒、不硬凑。
3. 征询用户二选一：改用上述已验证的 `Native`/`Approximate` 转译路径（显式说明偏差），或通过 `pause` → `handoff` 交由外部软件接力。

### 风险与典型失败
- **虚构参数触发引擎拒单**：例如向 `layer.setProps` 传 `blend: "Luminosity"` 或向 `filter.cameraRaw` 传 `sharpenRadius: 25`（超限 `0.5..3`）。
- **静默用错误模式冒充**：拿 `Overlay` 冒充 `Luminosity` 导致严重过饱和与偏色崩坏。

### 验证与停止条件
- 会话全程零非法命令/模式尝试；用户已明确知晓边界并选定近似转译或人工交接路径即停止。

### 来源定位（书名 / 版本 / 章节）
- 《Photoshop 修色圣典（第 5 版）》（Dan Margulis）：第 4–5 章（L2550–L3596）、第 7–8 章（L4284–L5032）、第 10–15 章（L5560–L9144）、第 17–20 章通道/CMYK/Blend If 章节；
- 仓库能力真值：`generated/capability-index.json`（`pipeline_constraints`）。
