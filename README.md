# PhotoCraft Agent

让多模态 Agent 在后台直接编辑 PhotoCraft 文档，并在每一步看到实际渲染结果。

**当前阶段 · 执行规划**　尚未发布可运行的 MCP 服务。独立项目，基于 [PhotoCraft](https://github.com/storytold/photocraft) 的自动化接口设计。

## 开发入口

- [执行规划](EXECUTION_PLAN.md) 说明架构、开发顺序、验收门槛和故障处置。
- [功能覆盖表](docs/coverage.csv) 记录编辑能力、参数、调用路径和证据，初始条目均待验证。
- [验收用例](docs/acceptance.md) 包含首次图像回传实验、蒙版保护、版本回退和人工接管。

先做 **P0**。用同一个常驻会话打开合成测试图，执行一次可逆编辑，把真实 PNG 交给模型判断，再恢复并核对像素。分别记录 Codex 与 Antigravity 的实际结果。

原片、工程、截图、日志、密钥和本机配置留在本地。只提交脱敏后的测试摘要。
