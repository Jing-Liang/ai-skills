# AI Quota 额度重置日历看板 + `ai-route` 跨 AI 动态路由（完整架构提示词）

> 💡 **用法说明**：本提示词完整拆解了开源项目 `ai-quota-router`（`tools/ai-quota-router/`）的原生 macOS SwiftUI 日历看板、零密钥官方 CLI 探测脚本与跨 AI 额度路由 CLI。粘贴给 Coding Agent 即可按你的 AI 订阅组合复刻定制；也可直接点左侧前往 GitHub 拉取完整开源代码编译运行。

请作为 macOS SwiftUI 与 Python CLI 全栈工程搭档，帮我构建一套**本地优先、零硬编码密钥**的「多 AI 订阅额度监控日历 + 跨 Agent 动态路由」工具，用来统一管理我订阅的多个 AI 编程/对话工具（如 **Codex / Antigravity / Claude Code / Grok** 等）。

## 一、核心设计原则
1. **零私钥/零抓包风险**：绝不硬编码 API Key 或窃取浏览器 Cookie；通过本地已登录的官方 CLI 原生接口（如 `codex app-server` JSON-RPC `account/rateLimits/read`、`agy usage --json`、`grok usage --json`）并发探测实时剩余额度与重置时间戳。
2. **可视化 + 机器可读双输出**：探测结果统一写入本机标准 JSON 快照（如 `~/Library/Caches/com.user.aiquota-full.json`），同时喂给桌面日历 App 与路由 CLI，避免重复查询拖慢响应。
3. **动态路由与透明铁律**：不写死“某类任务永远交给某个 AI”，而是按实时剩余周额度、5 小时短期窗口、即将重置/官方加量活动动态推荐；跨 Agent 派活前必须输出清晰的人机确认卡，启用单跳防套娃环境变量（`AI_ROUTED=1`），并将每次派活写入可审计的运行账本（`ai-runs.json`）。

## 二、三大核心模块
1. **并发探测与公告采集（`read.py` + `notices.py`）**：
   - 使用 `ThreadPoolExecutor` 并发查询各平台 CLI，解析 `5 小时滚动窗口` 与 `每周总额度` 的剩余百分比与精确重置时间戳（支持按北京时间 `Asia/Shanghai` 格式化倒计时）；
   - `notices.py` 可选拉取各平台官方限时加量/促销公告，供日历和路由器优先把即将过期的加量额度用完；
   - 任一平台未登录或网络异常时优雅降级提示，不阻塞其他平台。
2. **原生 macOS SwiftUI 悬浮额度日历（`Quota.swift` + `build.sh`）**：
   - 展示各平台实时进度条、精确重置倒计时（如 `2天6时` / `45分钟`）与月度/周度重置日历视图（区分本周已确认重置、推算下次重置、临时加量活动）；
   - 内置 **macOS Vision OCR 截图粘贴兜底**：当某平台暂无 CLI 查询接口时，直接 `⌘V` 粘贴网页额度截图即可本地离线识别百分比与重置时间并更新日历。
3. **跨 AI 动态路由 CLI（`ai-route`）**：
   - `ai-route status`：一屏打印所有平台健康状态、5h/周余量、距重置时间与缓存新鲜度（超 30 分钟自动刷新）；
   - `ai-route suggest "<任务描述>" --current <当前AI> [--large]`：综合当前平台健康度、大任务周额度阈值、即将重置/限时加量信号给出最优推荐与理由；
   - `ai-route dispatch --to <目标AI> --caller <调用方> --summary "<任务范围>"`：检测 `AI_ROUTED=1` 禁止套娃递归，以非交互子进程派活并记录起止时间、退出码与耗时到 `ai-runs.json`；
   - `ai-route runs`：随时查最近跨 AI 协作透明账本。

---
**请按我当前的订阅和系统环境开始构建：**
- 我的操作系统：`[macOS（原生 SwiftUI + CLI）/ Windows 或 Linux（Web 看板 + CLI）]`
- 我需要纳入监控与路由的 AI 列表：`[例如：Codex、Antigravity、Claude Code、Grok]`
