# P1 · 能力发现与静态反查

范围：PhotoCraft CLI 0.10.0（构建自报 `8407d9ccb`），对照上游 `8407d9ccb125af52944fca9d228383459f94aaef`。2026-12-14 在 Windows 上用随机合成色块、独立临时读写根和常驻 serve 复核。此页不声明 C01 通过，也不公布功能或参数覆盖率。

## 复现

在项目根目录执行，先配置绝对路径环境变量 `PHOTOCRAFT_CLI` 与 `PHOTOCRAFT_UPSTREAM`（干净的对应 Rust 提交，含 engine 和 ui-egui 源码）。

```powershell
py -3 audit.py "$env:PHOTOCRAFT_CLI"
py -3 capability_registry.py --upstream "$env:PHOTOCRAFT_UPSTREAM"
$env:PHOTOCRAFT_AUDIT = (Resolve-Path local/catalog.json).Path
py -3 -m unittest -v test_discovery test_capability_registry
```

`local/catalog.json` 和 `local/capabilities.json` 不入 Git。生成器只读现有审计数据，不执行编辑。缺少 Rust 源码时可省略 --upstream，仅产出引擎索引，ui_catalog 为 null。审计必须使用合成样本，不要混入真实文档的状态与日志。

## 结果与证据

- **C01-REG-01**：7 个状态各 918 个唯一命令 ID。空会话 162 个启用、像素层 700、活动选区 730、带蒙版调整层 548、带蒙版像素层 714、智能对象 681、带智能滤镜智能对象 690。146 个在这七种状态中均未启用，不等于没有接口。图层、选区与智能滤镜数量由 doc.inspect 复核。
- **C01-REG-02**：918 条 params 全为人读字符串，共 641 种。索引提取第一层对象的 2,795 个字段提示，其中 1,671 有可判别类型；381 条命令有对象后补充文字，28 条有未识别片段。保留原文、未解析片段与后文，不能将提示用作执行校验或完整参数分母。每条 execution 初始为 unverified。
- **C01-REG-03**：静态菜单排除分隔符后 632 行、631 个唯一 ID（edit.keyboardShortcuts 重复）。按行精确匹配引擎 488、外壳 25，需复核 119 行（Window 61、View 44、Type 14）；后者可包含别名、工作区、视图和面板分派。另收录 79 条外壳命令、67 个工具栏 ID 与默认键。引擎侧 834 个 ID 有字符串引用，84 个用生成器位置回查；736 个 ID 在 UI 源码有字符串引用。引用不保证参数生效，生成器位置不是完整的调用链。
- **C01-REG-04**：search_commands 和 describe_command 仅查询当前 engine.commands；分别返回默认上下文的 enabled、disabled_reason、适配器白名单 wrapped。过滤和分页不改变会话。实测空会话命令数、Camera Raw 参数说明、前后 session.list；模拟测试覆盖错参、未知/重复 ID、动态状态及分页。注册表及发现工具共九项测试，其中依赖外部程序或工件的两项需显式启用环境变量。

## 优先域与缺口

| 功能域 | 已有证据 | 待验证 |
|---|---|---|
| 滤镜与智能滤镜 | 124 个 filter.* ID；filters/validation.rs:41 限定高斯半径 0.1..1000；smart_cmds.rs:1022 对参数对象做顶层合并 | 正常、边界、错误目标和重开效果分别验证；不能假设嵌套对象就地深合并 |
| Camera Raw | lens_cmds.rs:466 声明 49 个顶层提示，37 个可识别类型。algo/src/camera_raw.rs:111–174 还有 pixel_scale 和 encoding_gamma；lens_cmds.rs:384 起按文档曲线注入后者 | 区别预览/色彩上下文与用户滑杆，逐项比对分层保存、曲线、HSL、色轮和组合效果；不能将 RAW 导入重显影等同于图层滤镜 |
| 蒙版 | layer_mask_props_cmds.rs:25–56 校验图层、文档、密度 0..100 与羽化 0..1000 px；原始像素不变。矢量和智能滤镜蒙版另有命令 | 区分原始平面、有效蒙版和合成图；相同参数可能没有版本变化 |
| 笔触 | brush_cmds.rs:58–89 支持数组或对象，缺省压力为 1，部分非法点可能被 filter_map 忽略 | 逐点校验压力、坐标、长度、笔刷、target 和保护区，禁止将部分落笔算作完整成功 |
| 原尺寸局部渲染 | automation/src/rpc.rs:141–158 的 doc.render 读取 index/maxSide/path，未见区域参数。budgets.rs:15–19 限制边长 2048、源像素 67,108,864 和 PNG 5 MiB | 先验证同后端无损原尺寸导出再裁切，不能放大代理图；超限分支单测 |
| 工程交接 | 文件打开/保存可通过 doc.open、doc.save，不应仅凭菜单 ID 未匹配判缺失 | 暂停、排空、另存、桌面人工修改、重载、旧版本拒绝需独立验证 |

上述 Rust 位置默认为上游 crates/engine/src/，algo 和 automation 指 crates 下对应目录。引擎状态字段定义见 commands.rs:139–150；lib.rs:728–748 说明带 target 参数的实际启用条件可与默认上下文不同。UI 反查入口为 crates/ui-egui/src/menus.rs:887–902、menu_catalog.rs、filter_dialog.rs:51 和 camera_raw_ui.rs:127。当前索引不等同于完整对话框、面板和插件验证；状态未覆盖文字、视频、多图层、多文档、32 位和特殊颜色模式等条件。

## 2026-12-15 菜单路由复核

[逐项表](menu-routes.csv) 以固定提交的 menu_catalog.rs 行号保留重复项。632 行中，488 行按引擎 ID、25 行按 shell_commands.rs 对应。其余 119 行按 menus.rs 的 is_live、别名、工作区、校样预设及各面板的 handles 分派核对。14 行 Type、44 行 View、61 行 Window 均有界面路由。仅 GUI 表示当前适配器没有直接接受这个菜单 ID，部分菜单可在上游间接调用其他命令。例如 view.proofSetup.monitorRgb 走 view.proofSetup 的 srgb 参数。

“受限”表示 ACTIONS 有入口但带参数和目标限制。“未支持”仅指当前编辑适配器没有放行。另见 [按用例验证的子集](extension.md)。运行 python test_inventory.py 对照固定引擎，生成 local/command-status.json，检查 918 个唯一 ID 与菜单是否漂移。2026-12-15 在固定版上运行一致性检查通过，63 个入口受限，855 个未支持。
