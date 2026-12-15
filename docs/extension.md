# 2026-12-15 扩展验收

在 Windows 上使用 PhotoCraft CLI 0.10.0（8407d9ccb）。本次开发前的 113 项回归全部通过。完成改动后单独运行 test_extension.py，5 项通过，耗时 16.578 秒。后续回归见[续验记录](pilot-acceptance.md)。

| 项目 | 受控操作与边界 | 固定引擎证据 |
|---|---|---|
| MASK-04 | layer.vectorMask.add/edit 扩至分组、调整层和嵌套像素。子层可创建普通像素蒙版。父层锁定时拒绝子层写入 | test_masks_and_lock 对照四个象限，检查两级蒙版、调整层保护区和重开 |
| LAYER-02 | layer.moveTo 新增 layers 数组，2–16 个同级像素 ID 含当前层，跨层级移动后用 layer.select 重新单选。layer.lockLayers 显式传 all 或 pixels/position/transparency 布尔值。layer.createClippingMask、layer.releaseClippingMask 接受空对象。layer.layerStyle.colorOverlay 首次设置 color、opacity，layer.setEffectsVisible 传 visible | test_set_move_clip_effect 验证位置锁拒绝、目标组顺序、剪贴边界、颜色与工程重开 |
| FIX-04 | 先建空白层，移入可见的满不透明度、无蒙版穿透组顶端，再用 paint.cloneStamp 的 sampleLayer=all。mode 支持 normal、multiply、screen，aligned 为布尔值。落笔后已有像素，后续跨层笔触请另建空白层 | test_nested_clone 验证来源、选区保护、拒绝已加蒙版的父组、撤销及重开。未验证复杂组或全部画笔的合成语义 |
| GEO-04 | edit.transform 使用 maskPolicy=resampleLinked、bilinear 和 quad 或含位移的单轴剪切 matrix，仅全画布像素和联动像素蒙版。未加蒙版的工作副本可用 selectionPolicy=movePixels、整数 dx/dy。edit.transform.warp 的 offsets 为按行排列的四个内部控制点偏移，interpolation 可取 nearest 或 bilinear | test_resample 比对原始蒙版与渲染 alpha、颜色、边缘过渡和撤销。test_mesh_and_selection 检查控制点带来的颜色位移、选区位置、工作副本、重开和撤销。两种工作副本变换限制在 8 MP 内 |

## 首轮记录（后续结果见续验记录）

- RAW-01 · 固定版打开一张 Canon CR3，警告 CRX 未解码，仅载入 6000 × 4000 内嵌 JPEG。不要把此结果写入 RAW 支持矩阵。
- IO-01 · 合成样本保存 PSD 后，PhotoCraft 在同一进程重新打开，报告 4 层，曲线参数、像素蒙版、嵌入智能对象、高斯半径可查。仍需重开后实际修改并保存。
- PERF-01 · bench.py 每种尺寸 8 轮。512 × 384 的渲染调用中位数 6.55 ms、峰值工作集 26.6 MiB。6000 × 4000 以 1536 长边预览，中位数 376.2 ms、峰值工作集 294.5 MiB、整图 PNG 保存 292.4 ms。仅度量引擎进程和合成色块，不含完整编辑链。未测 GPU。
- REL-01 · 本机新建 Python 3.12 虚拟环境，离线安装 Pillow 12.3.0 成功。尚未完成独立干净机验收。
