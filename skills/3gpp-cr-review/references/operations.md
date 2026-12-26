# 执行与交付

## 环境和目录

需 Python 3.9+ 和 lxml。使用本机 Python 或虚拟环境安装包内 `requirements.txt`，不擅自更改全局环境。下文 `SKILL` 为本 skill 目录，`OUT` 为本次独立输出目录（如 `outputs/reports/<日期>-<主题>/`），不要覆盖以前的报告。Windows PowerShell 中把 `python3` 换成 `python`。

## 快速路径

在受限运行时里 `python <脚本路径>` 会被拒绝，改用 `PYTHONPATH=<skill>/scripts python -m cr_review ...`（见 `pitfalls.md`）；普通机器上下面的写法都可以直接用。

```bash
# 每份 CR 一个 --pair：CR.docx [准确版本的基线 .docx 或已解析的 baseline JSON]
python3 "$SKILL/scripts/cr_review.py" prepare \
  --pair "/path/R2-xxxxxxx.docx" "/path/38331-hi0.docx" \
  --pair "/path/R2-yyyyyyy.docx" "/path/38322-j30.docx" \
  --out-dir "$OUT"
# 填写 $OUT/review.json 后：
python3 "$SKILL/scripts/cr_review.py" report "$OUT/review.json" --out "$OUT/CR审查报告.html"
```

`prepare` 输出：

| 文件 | 内容 |
|---|---|
| `evidence/crN.json` | CR 完整解析：段落 Original/Accepted、修订、样式、直接格式、表格、批注、外链、封面字段 `cover_fields` |
| `evidence/crN-baseline-comparison.json` | 与基线逐段、整表比对（仅提供基线时） |
| `evidence/crN-digest.md` | **审查者主要阅读材料**：文首、封面字段、正文（修订段落以 `[-删-][+增+]` 标出）、修订清单、批注/外链/解析警告、自动检查、基线不一致项 |
| `evidence/checklist.md` | 24 个检查组的要点及所含原文块 |
| `review.json` | 预填的审查记录：自动检查结果、可自动判定的组（全通过、全为机械问题或条件不适用）、自动问题 A### |

同一基线被多份 CR 使用时只解析一次。CR 必须为 DOCX；DOC 先转换副本并记录。单独的 `inspect` / `compare` / `init` 子命令仍可用于排查。

## 证据解释

- 自动检查只覆盖机械格式项（封面字段格式、TDoc 与文件名、标题冗余、批注、修订标记存在/嵌套/作者、高亮下划线、自动编号、NOTE 与伪代码 tab、条款顺序、Clauses affected 对应）。结果为“待确认”的项须在所属组中人工判断。
- 未识别到变更分隔符（First/Start/Next/End of change 等）时封面/正文边界未知：相关检查记待确认，不得把“封面修订 0 处”解释为通过。
- 基线比对 `exact-text-candidate` 表示该段 Original 与基线同条款候选文本完全一致；`no-exact-text-match` 可能是遗漏修订、基线版本不对、新增条款或有意携带片段，须结合 digest 中的最近候选及差异判断。整表按表头匹配。
- Word 渲染另用可用的 Word/LibreOffice/documents 工具，在副本上操作。外链仅登记，不自动访问。

## 填写 review.json

- `summary`：中文结论，含严重问题和未确认边界（如 handbook 最新性未确认、未渲染）。
- `sources`：handbook、模板、规范、TDoc 清单等，记录 `title`、`path`/`url`、`version`、`retrieved_at`、`sha256`、`use`。
- `documents[].groups[]`：每组一条，字段 `group`、`status`、`note`、`evidence`、`finding_ids`，待确认另加 `next_step`。
  - 状态：通过、问题、建议调整、提交前补齐、待确认、不适用、说明。
  - `note` 写实际判断；组内有多个子要求时分别说明。不适用要说明条件为何不满足。
  - `evidence` 写可追溯定位，例如 `cr1-digest.md p151 修订`、`封面 Date：2026-11-2`、`cr1-baseline-comparison.json exact 153`，不得只写“已查”。
  - 问题/建议调整/提交前补齐须关联 finding。
- `documents[].rule_overrides`：`{"H064": {"status": ..., "note": ..., "evidence": [...], "finding_ids": [...]}}`。用于纠正自动结论或对组内个别规则给出与组结论不同的结果。
- `findings[]`：`id`、`kind`（确定问题 / 提交前补齐 / 模板建议 / 建议调整 / 技术疑点）、`title`、`document_ids`、`location`、`evidence`、`basis`、`recommendation`。自动问题（`auto: true`）的建议是通用文本，宜改写为具体修改操作；误报则删除并在 `rule_overrides` 记录。

示例（组记录）：

```json
{"group": "G15", "status": "通过",
 "note": "Current version 17.18.0 为 Rel-17 最新版本；CR Original 153 段与基线完全一致，7.1.1 整表一致；只保留受影响条款。",
 "evidence": ["cr1-baseline-comparison.json：paragraphs exact 153、tables exact 1"], "finding_ids": []}
```

## 报告校验

`report` 拒绝：组缺失/重复、未检查、缺少说明、通过或问题无证据、待确认无下一步、问题未关联 finding、finding 未被任何组/规则引用或字段缺失、未知规则覆盖、catalog/分组与初始化时不一致、原件哈希变化。**它只验证记录结构，不证明证据真实或技术判断正确**。

报告顺序：结论与计数 → 文稿 → 问题与修改建议（按严重程度）→ 待确认事项 → 检查组结果 → 附录（来源；每份 CR 完整 204 条覆盖矩阵，折叠）。检查桌面/窄屏显示及问题锚点链接。

## 维护验证

一条命令看全：`python -m selfcheck`（环境 + 完整性 + 规则映射 + 三套自检）。单项排查时按下表跑；三个都不需要真实 CR。

```bash
python3 -m selfcheck            # 全量；--fast 跳过测试，--install 缺 lxml 时自动装
python3 -m test_cr_review       # 改了 cr_review.py / rules.json / check-groups.json
python3 -m test_render_plain    # 改了 render_plain.py 或报告排版
python3 -m test_make_manifest   # 改了 make_manifest.py 或出包方式
# 可选：用真实 CR 回归（目录含 R2-2608328/、R2-2608332/ 及 specs/38331-hi0/、specs/38322-j30/）
python3 -m test_cr_review --case-dir "/path/to/case" --out "$OUT/skill-validation.json"
# 改完文件、转交之前刷新包清单，再核对一次
python3 -m make_manifest
python3 -m make_manifest --check
# 出分发包：刷新清单 + 按清单打 zip（含清单与 selfcheck 启动脚本），已存在时拒绝覆盖
python3 -m make_manifest --zip ~/Desktop/cr-review-lj.zip
```

修改 `check-groups.json` 后脚本会校验每条规则恰好映射一次。适配新案例时不要把个案结论写进通用解析代码。

## 输出与旧记录

默认 HTML 用 render_plain draft 和 render，两个命令支持与 prepare 相同的 --rules。保持 finding_id，结论和待确认直接从 review.json 生成。初稿已包含已有问题、依据和改法，可按需要补逐字 diff。v1 旧审查记录直接用 report 重出，随包的 rules-v1.json 对应旧版默认 catalog。使用过自定义 catalog 时仍指定原文件。适用性和资料查验状态写进 review.json。
