---
name: 3gpp-cr-review
description: Review 3GPP RAN2 Change Requests (CRs) against the applicable R2 Handbook, official CR form, and exact declared specification baseline. Produces a v2 executive HTML report with submission readiness banner, interactive fix checklist, color-coded severity cards, and one-click copyable diffs.
---

# 3GPP RAN2 CR 审查 (v2)

保留原稿，绝不覆盖源文件。默认交付 **v2 交互式大白话中文 HTML 报告**：顶部 3 秒看清“能不能交”与 4 项计数，紧接默认展开的可打勾修稿清单，每条问题按 `shall`（红）/ `recommended`（琥珀）/ 技术疑点（紫）配色，并提供逐字 diff 与「一键复制改法」按钮。其他 WG 只沿用通用检查，RAN2 条款需确认适用后再引用。

## 审查流程

1. 清点输入，解包到独立输出目录。分开登记 CR、非 CR、无法识别的稿件。旧 `.doc` 先转副本，转换无法保留的修订和版面状态记为「待确认」。
2. 从封面提取 TS 编号、Current version 与目标会议。核验适用的 R2 Handbook 和模板（见 [references/handbook-update.md](references/handbook-update.md)），记录版本、SHA-256 哈希与核验时间。联网或本地渲染不可用时继续可核验项，缺证据项标「待确认」。
3. 运行 `prepare`（见 [references/operations.md](references/operations.md)），查阅 digest 与各检查组。结合 [references/front-matter.md](references/front-matter.md) 与 [references/review-method.md](references/review-method.md) 完成技术复核；机械检查只提供证据，技术判断与例外由审查者把关。
4. 填写 `review.json`：一个问题一个 `finding_id`，允许多组关联同一记录；说明问题、依据、位置和可执行改法，并用 `summary` 写出一句话提交判定结论。
5. 运行 `render_plain draft` 生成 `content.json` 骨架，按 [references/style.md](references/style.md) 补充白话解释与逐字 diff，再用 `render_plain render` 输出 v2 HTML 报告。
6. 交付前核对引文、实际修订、原件哈希和移动端/桌面端页面显示。

## 环境与依赖

- Python 3.9+；仅在解析 `.docx` 原件（`prepare`）时需要 `lxml`（`pip install -r requirements.txt`），纯报告渲染（`render_plain`）零外部依赖。
- 首次使用与跨环境命令见 [PORTABLE.md](PORTABLE.md)。
