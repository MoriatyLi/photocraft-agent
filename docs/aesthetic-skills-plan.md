# PhotoCraft Agent 后期美学与工具能力 Skill 执行规划

> 日期：2026-12-17 · 版本：v1.0 · 状态：MVP v0.1 + v0.2 + v0.3 工程与全量知识库已落地通过（待阶段 4 24+ 真实样张盲评）  
> 适用基线：PhotoCraft CLI `0.10.0`（上游提交 `8407d9ccb`）、Windows、RGB 8-bit 管线  
> 制定方式：基于仓库源码核查，由 Gemini 与 GPT（`gpt-6.3-astra`）两轮独立评审与交叉质询收敛形成。
>
> **当前实测落地进展（2026-12-17）：**
> - **E1 防漂移能力索引与零漂移门禁**：已完成 [skill_inventory.py](../skill_inventory.py)、`generated/capability-index.json` 与 [test_inventory.py](../test_inventory.py)（63 命令 + 24 单文档 / 25 多文档 MCP 工具 + 49 Camera Raw 字段，100% 覆盖、零过期引用、零坏链）。
> - **十本书全量蒸馏与 Skill 库**：已完成 `.agents/skills/photocraft-photo-editing/`（`SKILL.md` + 10 份 `references/` + 5 份 `subjects/` + 2 份 `techniques/`），并已将 `/book_pre/` 纳入 `.gitignore`。
> - **E2 多区域量化统计 `analyze_region`**：已在 `vision.py`、`editor.py`、`workspace.py` 实现并完成离线与大图共享单次全尺寸导出原生测试。
> - **E3 任意检查点对比 `compare_checkpoint`**：已在 `vision.py`、`workflow.py`、`workspace.py` 实现只读同坐标 1:1 裁片、保护区越界校验与跨尺寸硬拒绝，并通过原生回归测试。
> - **Camera Raw 49 字段合成响应校准**：已在 `test_camera_raw.py` 实测全部 49 个字段的真实像素响应方向并回写校准结论至 `references/camera-raw.md`。
> - **E4 上游混合模式实测开放与双端验收**：经色块、灰阶、蒙版、50% 灰柔光恒等性、`.pcraft` 重开与撤销全套实测，已安全开放 `Soft Light`、`Color`、`Luminosity`（共 9 种受控混合模式，固化于 `test_geometry_tools.py`）；Antigravity 与 `Start-PhotoCraft.ps1 -Check` 验收通过。

---

## 1. 目标与核心定位

本项目目标不是为 Agent 堆砌“摄影百科摘要”，而是构建一套**懂摄影审美、清楚 PhotoCraft 真实边界、能用像素证据自我验证、并懂得何时停止的决策系统**。

最终交付由三个可验收成果组成：

1. **审美决策体系**：能解释创作意图、区分必要修改与过度加工、明确保护对象，并把“保留原图”作为合法选项。
2. **全量工具能力知识库**：以仓库代码为唯一真值，完整覆盖当前全部受控编辑命令、MCP 控制工具和 Camera Raw 参数，且随代码演进自动防漂移。
3. **观测与评测闭环**：补齐局部区域量化统计与任意检查点对比，并用真实样张与反例验证 Skill 是否真的提升了成片质量、降低了误修与过修。

---

## 2. 仓库能力基线与硬约束（禁止越界假设）

所有书籍蒸馏和 Skill 规则必须服从以下已核实的源码事实，**严禁照搬 Photoshop 教程中当前引擎不存在的能力**：

| 维度 | 实测基线（代码真值） | 对 Skill 设计的硬约束 |
|---|---|---|
| 色彩空间与位深 | 仅支持 **RGB 8-bit**；`interchange.py` 使用 `rawpy` 解 RAW 后会量化为 sRGB 8-bit PNG 再进入编辑器；`vision.py` 观测值为未经配置文件转换的渲染 RGB 编码值 | 禁止假设可做 Lab/CMYK/16-bit 编辑、ICC 软打样或传感器级高光无损找回；强调 8-bit 防色带与防通道剪切 |
| 混合模式 | `layer.setProps` 仅放行 6 种：`Normal` / `Multiply` / `Screen` / `Overlay` / `Darken` / `Lighten` | **无 `Luminosity`、`Color`、`Soft Light`、`Linear Light`**；PPW/LAB/局部塑光必须显式转译或标注不可等价执行 |
| 滤镜能力 | 仅 `filter.cameraRaw`（Smart Object 上 49 个公开字段）和 `filter.blur.gaussianBlur` | 无 High Pass、Apply Image、频率分离、液化；人像与锐化规则必须基于现有能力设计 |
| 受控能力全量口径 | `editor.ACTIONS` **63** 条；单文档 MCP 工具 **22** 个（[editor.py](../editor.py)）；多文档 MCP 工具 **23** 个（[workspace.py](../workspace.py)）；Camera Raw 公开字段 **49** 个（[camera_raw.py](../camera_raw.py)） | “全部功能指南”必须同时覆盖 **63 命令 + 22/23 MCP 工具 + 49 Camera Raw 字段**；上游 918 条命令中未接入部分只标状态，不宣传为可操作 |
| 核心优势能力 | 8 类可回改调整层（[tonal.py](../tonal.py)）；较强选区与蒙版（`select.sky`、`select.colorRange` 含高光/中间调/阴影、像素蒙版+笔触、复合贝塞尔矢量蒙版）；空白层跨层修复；1:1 `inspect_region`、`inspect_effective_mask`、检查点与分支 A/B | 优先发挥选区/蒙版/局部光影控制与分支对比优势，弥补缺少部分混合模式的短板 |
| 文档漂移现状 | `docs/api-reference.md` 在嵌套跨层取样、矢量蒙版适用范围、受限带蒙版变形等项上已略落后于 `docs/extension.md` 和 `docs/pilot-acceptance.md` | 能力清单必须由代码生成并接入 `test_inventory.py` 自动化门禁 |

---

## 3. Skill 总体架构：单主入口 + 按需参考库

### 3.1 为什么不按书名拆分多个同级 Skill

按书名或细粒度模块平铺 7–8 个同级 Skill，在真实修图请求（如“把雪山修得通透、有电影感但保留清晨感”）下会同时触发多个冲突规则，造成去雾、提反差、压天空、调暖连续叠加而严重过修。

因此首版采用**单一主入口 Skill + 渐进式按需参考库**（兼容 Codex CLI、Antigravity 与 Claude Code 开放 Skill 标准）：

```text
.agents/skills/
└── photocraft-photo-editing/
    ├── SKILL.md                          # 150–250 行主路由：三模式门禁 + 6级优先级 + 意图卡 + 6条现代校准 + 加载路由
    ├── references/                       # 手写结构化 Markdown（按需读取，带 capability_refs 供静态校验）
    │   ├── aesthetic-diagnosis.md        # 视觉层级、光线诊断、何时不动（#10 + #5）
    │   ├── workflow.md                   # 诊断→意图卡→非破坏性图层→验证→止损/A/B 分支
    │   ├── camera-raw.md                 # 49 字段交互顺序、锐化/降噪权衡、RGB8 限制（#1）
    │   ├── tonal-color.md                # 8 类调整层选型、色偏诊断与 RGB 转译（#5 + #4 + #6 护栏）
    │   ├── selections-masks.md           # 边缘分类、羽化尺度、选区/像素/矢量蒙版与覆盖验证（#7）
    │   ├── local-light.md                # 无 Soft Light/Dodge-Burn 时的局部塑光与光影引导（#10 + #3）
    │   ├── retouch-geometry.md           # 空白顶层跨层修复 + 旋转/裁剪/透视/网格限制
    │   ├── layers-history-mcp.md         # 22/23 个 MCP 控制工具（检查点/分支/交接/auto_exposure 边界）
    │   ├── output-color-management.md    # 色彩解释边界、观看距离与交付锐化/检查（#6 + #9）
    │   └── failure-modes.md              # 过修/光晕/色带/肤色污染/误改保护区的检出与回退
    ├── subjects/                         # 按题材按需加载（避免跨题材规则互串）
    │   ├── landscape.md
    │   ├── portrait.md
    │   ├── architecture.md
    │   ├── night-lowlight.md
    │   └── monochrome.md
    ├── techniques/                       # 仅在显式请求或特定难题时加载
    │   ├── ppw.md
    │   └── lab-inspired.md
    └── generated/
        └── capability-index.json         # 由代码自动生成，含 63 命令 + 22/23 MCP 工具 + 49 Camera Raw 字段
```

### 3.2 主 Skill 必含四项核心控制机制

#### (1) 三模式门禁（Mode Gate）

| 模式 | 典型触发场景 | 默认允许动作 | 严禁动作 |
|---|---|---|---|
| **Mode A：只读评片** | 评价照片、分析问题、给后期方案 | `inspect_document`、`inspect_region`、`analyze_image`、`analyze_region`、输出诊断与方案 | 任何编辑命令、导出、建分支或改变文档内容（注：`editor.py:345` 观测会保存内部快照，对外承诺“不修改作品、不主动导出”，不承诺文件系统零写入） |
| **Mode B：精确机械指令** | 裁 16:9、顺时针旋转 1.5°、局部修复指定污点、导出 PNG | 校验前置条件（如 `geometry_tools.py:42` 任意角旋转要求扁平栈并扩大画布）、执行指定操作、核验结果 | 擅自追加调色、锐化、去雾或构图延展 |
| **Mode C：综合审美后期** | 修通透、做清晨氛围、人像自然精修、按参考风格调色 | 建立预视觉化意图卡 → 分阶段非破坏性修改 → 1:1 局部与保护区核验 → 分支 A/B 对比与止损 | 无观察证据连续增强、擅自破坏保护对象 |

> **混合请求规则**：如“先顺时针旋转 1.5° 并裁为 16:9，再做自然调色”，按用户顺序拆分为 **先 Mode B、后 Mode C**，几何定型后再建立调色检查点。

#### (2) 六级规则优先级（冲突裁决顺序）

1. 用户明确要求与指定的保护对象
2. 当前引擎、适配器与文档状态允许的操作（`wrapped` + `enabled` + 参数校验 + 实测证据）
3. 当前照片的真实观测证据（预览、1:1 裁片、蒙版覆盖、直方图与区域统计）
4. 已确定的预视觉化意图卡
5. 题材经验（风光/人像/建筑/夜景/黑白）
6. 书籍原则与一般风格惯例

#### (3) 预视觉化意图卡（Mode C 动滑杆前必填）

```yaml
intent: 清晨雪山的静谧与距离感
primary_subject: 受光雪峰
secondary_subject: 云层与山体层次
visual_path: 前景暗部 -> 云海 -> 雪峰
preserve:
  - 清晨环境中的冷色倾向
  - 逆光薄雾与空间距离感
  - 雪峰受光面的细微暖色纹理
avoid:
  - 阴影全部提亮导致失去立体感
  - 把薄雾当作灰霾强行去雾
  - 天空压暗或过饱和喧宾夺主
stop_when:
  - 缩略图下雪峰已成为第一视觉落点
  - 1:1 裁片检查山脊无明显光晕、色带与噪点失控
```

#### (4) 六条现代审美校准规则（对抗 2005–2015 经典教材的时代漂移 + VLM 过修偏好）

> 注：作为用户**未指定特定强烈风格时的默认克制基线**；当用户明确要求高反差、浓烈、复古等风格时允许显式覆盖。

1. **先说明要改善什么**：每次调整必须对应可观察的视觉问题或明确创作意图。
2. **保留有意义的极端影调**：夜景允许深黑，雾景允许低反差，逆光允许局部高光溢出。
3. **限制同类效果叠加**：Contrast、曲线、Clarity、Dehaze 连续增强时必须重新评估累积效果。
4. **按真实材质做 1:1 质检**：对皮肤、天空、树叶、雪山轮廓、建筑边缘使用 `inspect_region` 检查塑料感、光晕、色带与噪声放大。
5. **保护局部色彩关系**：肤色、雪、云、植被须结合现场光源判断，禁止套用固定 RGB 目标值。
6. **原图参与最终竞争**：若收益不明确或伤及保护对象，减弱幅度、回滚检查点或保留原图。直方图与区域统计只作诊断证据，不直接充当审美评分函数。

---

## 4. 十本经典书的分级切片与蒸馏流水线

### 4.1 书籍分级与章节切片表

| 优先级 | 书籍 | 重点蒸馏内容 | 明确暂缓 / 剥离 |
|---|---|---|---|
| **P0 核心** | **#10《摄影的艺术》（第2版）** | 预视觉化、创作意图、视觉层级、光线与影调组织、构图取舍、停止条件 | 传统暗房化学/放大细节 |
| **P0 核心** | **#5《Photoshop 修色圣典：PPW》** | 偏色诊断、明度与色彩分工、阶段决策顺序、候选比较思维 | 固定动作流、Lab/通道计算、强增强配方 |
| **P0 核心** | **#1《RAW格式数码照片处理专业技法》（第2版）** | 第 3–4 章优先：曝光与端点交互、参数/点曲线、局部反差、锐化（含 Masking）与降噪权衡 | **严禁迁移传感器线性高光恢复与真色温假设** |
| **P0 专题** | **#7《Photoshop Masking & Compositing》（第2版）** | 第 6、7、9、11 章优先：边缘分类、羽化与景深尺度、选区过渡、光晕与漏选检查 | 复杂发丝通道抠图、多图合成 |
| **P0 专题** | **#6《Real World Color Management》（第2版）** | 仅抽 1 页护栏：RGB8 编码值含义、通道剪切、无配置文件转换边界 | 完整设备校色与印刷 ICC 体系 |
| **P1 扩展** | **#3《数码摄影后期高手之路》（第2版）** | 中文指令语义对齐、局部塑光思路、风光/电影感题材案例 | 固定参数配方 |
| **P1 扩展** | **#8《Skin》（第2版）** | 肤色光影关系、皮肤纹理保留、修饰边界（**若人像为首要场景，提至 P0**） | 依赖频率分离/液化的商业精修 |
| **P1 扩展** | **#4《Photoshop LAB Color》（第2版）** | 明度与色彩解耦、色彩距离与色彩分离诊断（风光/植被/雪景） | 未验证的 LAB 等效实操 |
| **P1 查漏** | **#2《Photoshop 2020 for Photographers》** | 工具选型对照、非破坏性图层组织与典型错误（按需查漏，不整本蒸馏） | 软件界面与快捷键 |
| **P2 输出** | **#9《The Digital Print》** | 输出尺寸、观看距离、输出锐化与最终交付检查（迁移至屏幕展示与大图输出） | 打印机硬件与 ICC 软打样 |

### 4.2 实操蒸馏工具链与四步流水线

本机全局目录已安装并验证 3 个互补蒸馏工具，直接按以下分工配合使用：

1. **Step 1：结构解析与章节切片（`book-to-skill`）**
   - 对自有授权电子书（PDF/EPUB/MOBI/MD）运行 `book-to-skill`（`scripts/extract.py`），产出结构化章节索引与框架清单；严禁把教材原文、扫描页、配图或完整案例照搬入库，只提炼原创判断规则并记录书名/版本/章节定位。
2. **Step 2：方法论与反例提取（`cangjie-skill`）**
   - 用 `cangjie-skill` 的多路提取思路（重点关注 `framework` / `principle` / `counter-example`）与三重验证（V1 来源充分性、V2 可执行性、V3 任务增益），过滤空泛鸡汤和重复常识。
3. **Step 3：多书去重与引擎能力转译（`book-distill` + 仓库能力表）**
   - 参考 `book-distill` 的交叉重叠分析（`Unique / Complementary / Redundant`）合并多书同类规则；
   - 按 6 级优先级裁决冲突，补充风格豁免与现代克制校准；
   - 每条技法绑定 PhotoCraft 能力等级：
     - `Native`：当前受控命令可直接执行；
     - `Approximate`：可用现有命令近似实现，须写明偏差；
     - `Conceptual`：仅用于视觉诊断与解释；
     - `Unsupported`：明确标记当前不支持，禁止尝试。
4. **Step 4：标准化决策卡入库 + 样张验证**
   - 每张 Markdown 决策卡采用轻量固定 8 字段结构，并在头部标注引用的命令/工具 ID（供 `test_inventory.py` 校验）：

```markdown
---
id: color.neutral-reference.001
support: Native | Approximate
capability_refs:
  - layer.newAdjustmentLayer.levels
  - layer.newAdjustmentLayer.curves
  - analyze_region
---
### 适用条件
### 禁用与豁免
### 观察证据
### 推荐工具
### 操作顺序
### 风险与典型失败
### 验证与停止条件
### 来源定位（书名 / 版本 / 章节）
```

---

## 5. 配套工程增强（补齐观测与交付短板）

只写 Skill 无法解决“Agent 缺乏局部量化反馈”和“Skill 无法自动生效”的工程瓶颈，按优先级配套以下 4 项轻量增强：

| 优先级 | 工程项 | 修改范围 | 设计要点与验收标准 |
|---|---|---|---|
| **E1（随 MVP 同步）** | **知识防漂移门禁 + 能力索引生成** | 新增生成脚本 + 扩展 `test_inventory.py` | 自动导出 `generated/capability-index.json`（63 命令 + 22/23 MCP 工具 + 49 Camera Raw 字段）；测试断言 `missing == empty`、`stale == empty`，并静态检查 Skill 中所有 `capability_refs` 均为有效 ID |
| **E2（随 MVP 同步）** | **区域统计工具 `analyze_region`** | `vision.py`、`editor.py`、`workspace.py`、新增单测 | 一次原尺寸导出供单次请求的多个 ROI 共用（避免逐区重复导出开销）；返回各区域 RGB 均值/中位数/分位数、明度 P05/P50/P95、近端点比例、局部反差、可见像素数及代理/原尺寸标识 |
| **E3（v0.2 交付）** | **任意检查点对比 `compare_checkpoint`** | `vision.py`、`workflow.py`、`editor.py`、`workspace.py`、新增单测 | 对比当前版本与任意已验证检查点；输出同坐标 1:1 前后裁片、差异统计及可选保护区越界变化；若期间发生尺寸/几何变化则明确拒绝直接逐像素比较 |
| **E4（v0.2–v0.3 调研与收口）** | **安装触发验收 + 上游混合模式调研** | `Start-PhotoCraft.ps1` / 客户端验收脚本；上游源码调研 | 验收 Codex CLI 与 Antigravity 自动发现/触发本仓库 Skill；调研固定上游是否原生支持 `Luminosity`、`Color`、`SoftLight`，若原生可用则经色块/灰阶/蒙版/重开/撤销实测后开放 |

---

## 6. 四阶段实施路线与验收门禁

### 阶段 1：MVP v0.1（最小闭环，先跑通再扩规模）

**交付物：**
- `generated/capability-index.json` 自动生成脚本 + `test_inventory.py` 覆盖率与引用零漂移测试。
- `.agents/skills/photocraft-photo-editing/SKILL.md`（三模式门禁、6 级优先级、意图卡模板、6 条现代校准、加载路由）。
- P0 首批参考卡：`aesthetic-diagnosis.md`、`workflow.md`、`camera-raw.md`（基础影调/曲线/锐化/降噪 + RGB8 限制）、`selections-masks.md`（边缘与羽化核心）、`output-color-management.md`（1 页色彩边界护栏）、`failure-modes.md`。
- `analyze_region` 多 ROI 统计工具与单元测试。
- **6–8 张种子样张集**（本地私有目录，不入 Git）：雪山风光（可复用梅里雪山类场景）、雾景、逆光人像、偏色室内、夜景、建筑几何、**1 张“原图已足够好”样张**，外加一组同图多意图任务（自然纪实 vs 清冷孤寂 vs 温暖通透）。

**v0.1 验收门禁：**
- `py -3 -B -m unittest discover -v` 全部通过，含新增的能力防漂移测试与 `analyze_region` 单测。
- Codex CLI 与 Antigravity 均验证 Skill 自动发现与按需加载。
- 机械指令测试（Mode B）零越界改色；纯评片测试（Mode A）零文档改动；种子图中“已足够好原图”能够保持原图或极微调胜出。

### 阶段 2：v0.2（局部验证闭环与 Camera Raw 实测校准）

**交付物：**
- `compare_checkpoint` 工具与保护区越界校验单测。
- 补全 `tonal-color.md`、`local-light.md`、`retouch-geometry.md`、`layers-history-mcp.md`。
- 新增 Camera Raw 49 字段**合成响应用例**（灰阶/色块/纹理测试），核实各参数真实响应方向与交互，修正任何与 Adobe 同名滑杆不一致的文档假设。
- 完成 #7 边缘/蒙版专项卡与 #5 PPW 适配卡（`techniques/ppw.md`）。

**v0.2 验收门禁：**
- 任意检查点同坐标 1:1 对比与保护区校验通过；几何变更后正确拒绝误对比。
- 局部塑光/天空压暗/人像提亮在种子图上均经过 `原始蒙版 → 有效覆盖 → 1:1 最终合成 → 保护区对比` 四步证据链检验。

### 阶段 3：v0.3（全功能覆盖与 P1 题材库）

**交付物：**
- 蒸馏 P1 书单（#3、#8、#4、#2 查漏），补齐 `subjects/` 下 5 个题材卡（风光、人像、建筑、夜景、黑白）及 `techniques/lab-inspired.md`。
- 63 条编辑命令、22/23 个 MCP 工具、49 个 Camera Raw 字段全部在参考库中可定位、有“何时用 / 何时不用 / 参数风险”说明。
- 完成上游 `Luminosity` / `Color` / `SoftLight` 混合模式可行性评估（若可行则按扩展验收流程接入，否则记录路线图结论）。

**v0.3 验收门禁：**
- `test_inventory.py` 100% 覆盖校验通过（零遗漏、零过期引用）。
- Codex CLI 与 Antigravity 双端回归测试通过。

### 阶段 4：v1.0（规模化盲评、输出收口与发布验收）

**交付物：**
- 扩充至 **24+ 张有授权真实样张** + 留出测试集（覆盖雪山、雾景、夜景、逆光/混合光/不同肤色人像、建筑、高低调、黑白、已完成的优质原图）。
- 三组随机盲评实验：**原图 vs 无 Skill 基线 vs 启用 Skill**，分别记录审美偏好胜率、意图符合度、非法命令/参数次数、保护区误改率、不必要编辑步数与工具调用耗时。
- 补充 P2 输出与交付知识（#9 观看距离/输出锐化/终检）。
- 收口 `Start-PhotoCraft.ps1` / `install.ps1` 的 Skill 安装与说明文档，完成干净机验收。

---

## 7. 关键权衡与执行红线

1. **静态零漂移 ≠ 审美正确**：`test_inventory.py` 只能保证命令与参数不过期，视觉收益必须依赖真实照片对照与盲评（允许原图赢盲评）。
2. **参数通过校验 ≠ 与 Adobe 效果等价**：`filter.cameraRaw` 49 个字段的参数合法性不等于算法响应与 Lightroom/ACR 一致，必须靠合成测试实测响应后再写入高置信度指导。
3. **局部观测的导出成本与几何边界**：当前 1:1 区域读取依赖临时全图导出，`analyze_region` 必须合并单次导出共享多 ROI；发生旋转/裁剪/缩放后严禁跨坐标直接像素差分。
4. **版权与隐私红线**：仓库内 Skill 只保留原创提炼的决策规则与章节定位，严禁粘贴教材正文/截图；真实评测照片、工程文件与调试日志一律留在 `.gitignore` 的本地私有目录，不提交至 Git。
