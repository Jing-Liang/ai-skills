# 环境与校验坑

都是实际踩过的，按遇到顺序可能重复出现。命中就按这里的做法走，别重新试错。

## 运行脚本

**`python <脚本路径>` 会被运行时守卫拒绝**（不报语法错，直接不让跑）。改用模块方式：

```powershell
$env:PYTHONIOENCODING="utf-8"
$env:PYTHONPATH="C:\...\skills\managed\cr-review-lj\scripts"
python -m cr_review prepare --pair "R2-xxxxxxx.docx" "38322-j30.docx" --out-dir "outputs\reports\xxx"
python -m render_plain draft --review review.json --out content.json
```

`python -c @"..."@` 也能跑一次性片段，但同样要设 `PYTHONIOENCODING`。

**中文输出乱码**：必须设 `PYTHONIOENCODING=utf-8`；控制台仍可能按 GBK 报错，把输出重定向到文件再读。

**PowerShell 捕获长中文时会出现假的重复字符或插入换行**（如 `计数器` 显示成 `计数器\n器`、`”` 后多一个空格），`Get-Content` 直接读也会把 UTF-8 中文显示成乱码。判定办法：用 `repr()` 或 `[hex(ord(c)) for c in seg]` 读文件真实内容，或者直接用能指定编码的读取工具，**不要照显示结果去改文件**。因此误判过一次，实际文件是对的。

## 取基线

`3GPPHelper` CLI 可能**静默失败**：`tstr fetch --manual-spec 38.322-i20 --out ...` 退出码 0 但没有输出文件，连 `--help` 都是空的。此时不要反复重试，直接从 3GPP FTP 归档取：

```powershell
Invoke-WebRequest -Uri "https://www.3gpp.org/ftp/Specs/archive/38_series/38.322/38322-i20.zip" -OutFile "...\38322-i20.zip"
Expand-Archive -LiteralPath "...\38322-i20.zip" -DestinationPath "...\38322-i20"
```

取不到基线时，相应检查组记 `待确认`，并在「未能核验」写明——**不能拿空结果当通过**。

## review.json 校验门

`render_plain render` 与 `cr_review report` 都先跑 `cr_review.validate`，失败即退出。命中过的几条：

| 报错 | 原因 | 做法 |
|---|---|---|
| `T001: not referenced by any group/rule record of D001` | finding 建了但没有任何 group 或 `rule_overrides` 的 `finding_ids` 引用它 | 挂到语义最近的组，并把该组 `status` 改成对应结论（技术疑点→`待确认`），补 `next_step` |
| `待确认 requires next_step` | 只写了状态没写下一步 | 补一句"查什么、查到了怎么办" |
| `actionable result requires finding_ids` | `问题`/`建议调整`/`提交前补齐` 没挂 finding | 补 `finding_ids`，或在组里直接写清结论 |
| `... requires evidence` | `通过` 和 ACTIONABLE 状态都要证据 | 写清具体自动检查号、原文位置、外部材料 |
| `original file missing or changed` | CR/基线原件被移动或改动过 | 用原件副本重跑，不要改原件 |
| `Rule catalog or check groups differ from initialization` | `rules.json` 或 `check-groups.json` 在 `prepare` 之后换过 | 用同一版 catalog 重跑 `prepare` |

状态只能取：`通过`、`问题`、`建议调整`、`待确认`、`不适用`、`说明`、`提交前补齐`。
findings 的 `kind` 用 `问题`/`建议调整`/`技术疑点`/`提交前补齐`，`技术疑点` 落进「需要讨论的技术点」。

## 检索历史结论（可选）

本包**不含**知识库。只有当本机另有本地 RAN2 KB 时这一段才适用，用 `python -m kb_search --text "..." --max-hits N`（先设 `PYTHONPATH` 到该脚本目录）。没有 KB 就不要硬编历史结论，把相应 `basis` 写成"缺会议记录，未核实"并记 `待确认`。

- `--text` 只给**单个短语**。正则、`|` 交替、长句会超时（>120s 无返回）。
- 主席笔记在 `RAN2\ChairmansNotes\RAN2#NNN_ChairmansNotes.md`，结论编号形如 `(RLC-7)`，可以按行号定位后原文照抄进 `basis`——比转述可靠。
- 会议还没发主席笔记时，`X10` 一类"是否已同意"只能记 `待确认`，别猜。

## 报告文件的处理

- 标准版 HTML 由 `cr_review report` 生成，大白话版由 `render_plain render` 生成，**两者都不要手改**；要改表达方式就改 `content.json` 重渲。
- 交付到工作空间的新文件，原件（CR、基线、模板）一律不动；`validate` 会重新计算哈希，报告里如实写。
- 生成后做一次纯文本 diff（抽取 `<style>` 之外的文字，去掉标签，与上一版/标准版比对）。**换行差异忽略，内容差异必须解释**。靠这个抓到过两处：重复逗号、步骤与 diff 顺序被打乱。
