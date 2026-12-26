---
name: 3gpp-agenda-analysis
description: Analyze 3GPP agenda contributions into concise Chinese technical notes with company names, TDoc numbers and exact English excerpts. Produce editable Word by default; detailed mechanism and Proposal audits are optional. Use for agenda synthesis and company-position comparison; use 3gpphelper-cli for acquisition alone or 3gpp-cr-review for CR audits.
---

# 3GPP Agenda Analysis — v2.6 (Plug-and-Play)

默认交付简明技术笔记：少量大类，按技术方向列公司观点，关键论点/论据就地保留英文原文。Word（`.docx`）为默认格式，可直接修改、批注和添加笔记；需要分享阅览时可同步输出一份可检索 HTML。用户给出的结构、语言和格式优先。

## 两种开箱运行模式

1. **极速本地文件夹模式（零外部 CLI 依赖，推荐默认）**：用户直接指定一个已下载好 `.docx` / `.zip` 文稿的文件夹即可开跑，无需安装 `3gpphelper-cli` 或任何特定宿主技能。核心脚本仅需 Python 3.10+ 与 `python-docx`。
2. **自动拉取模式（可选）**：若本机已安装 `3gpphelper-cli`，可自动按会议号与议题号抓取并转换文稿；未安装时无缝回退到模式 1。

所有议题默认采用此简明写法；是否指定 topics 只改变分类依据。换电脑或换 agent 时，先读 [安装、依赖与跨环境使用](references/portable-use.md)，无需原会话即可遵循本技能。

## 正文怎么写

- 按实际内容归成少量大类，例如沿用基线、重选考虑因素、机制优化、其他增强。类名和数量服从内容，不机械套四类。
- 用户指定 topics 时，默认沿用已认可的 9.4.1/9.4.2 报告形式：一级标题按 Topic 编号与含义，二级标题按技术方向，每个方向下列简短公司观点。Topic 名称可按实际含义澄清，不按字面关键词限制内容。没有指定 topics 时，直接按议题内容归类。
- 每点直接写 **公司（R2-xxxxxxx）：主张/机制/必要理由**。同方向合并写；观点有差异就直接并列差异。公司后紧跟文稿号，便于检索。联署文稿列共同提交方。
- 中文简述公司想做什么；括号内英文优先回答“怎么工作”：动作顺序、输入信息、阈值/公式、触发/更新条件、信息由谁发给谁，或具体例子。不要主要摘仅重复中文主张的 Proposal 来作确认。若机制已用中文讲清楚，且原文无新增信息，可以不加括号。
- 每个括号紧接其解释的中文短句，放在下一家公司/观点之前；不可把整段引用统一堆到末尾。多公司合并时也分别绑定。优先选正文中的技术细节，其次才是必要的边界或原因。保留原文否定、条件、范围、对象、运算符和参数；不要把节选标为完整 Proposal。
- “RSRP variation”“unified framework”等名称本身不算解释。继续查正文的具体判据、程序或例子；例如参考值与当前测量量怎么比较、参考值何时更新。引用的 NR 参考机制与公司新提议需分清，不能把 A 的公式补到 B 名下。没有展开到阈值、状态映射或流程时直说，不自行补全。
- 区分“支持”“想研究”“有条件支持”和“保留意见”。没有展开机制的写“没提具体方案”，不要替公司补方案。针对协议复杂度的顾虑也不要扩写为全面反对。
- 每个方向通常一至数个短点。只在说明具体机制或分歧时写理由；删除重复背景、泛泛收益和套话。允许自然使用 MSE、MRSS、barring 等工程术语。
- 默认不写执行摘要、逐点“待决问题/方案关系/综合判断”、Options 大表、逐公司长篇复述、全文引文附录、审计清单或预留空白笔记区。不要为显示完整性而把每个 Proposal 打印一遍。
- 范围内的当前公司立场，包括支持沿用、基础功能、单公司建议及保留意见，都要保留。简洁靠归类、合并和缩写，不能以“不新颖/不是增强/没有具体方案”为由删除。合并时核对各独立动作、选项、适用条件和异议，不能只挂上 Proposal ID 而漏掉内容；不必逐 Proposal 打印。

先读 [简明笔记格式与数据](references/brief-notes.md)。技术判断遵循 [technical-analysis.md](references/technical-analysis.md) 的归因和证据原则；其详细 decision-point/Options 表述仅用于需要深入比较的方向，不强制搬进简明正文。

## 取得并审阅全部文稿

获取和转换资料时优先使用已安装的 `3gpphelper-cli`；已有有效本地资料优先复用。没有该工具时可使用用户提供的文稿及可靠转换工具，按同样口径核对；不因缺少获取工具阻止已有资料的分析。核对原稿与 Markdown 的 TDoc、版本及失败项；排除撤回/被修订替代稿，不能把 Conclusion 汇总文件当完整来源清单。下载原件保持不变。

```bash
python <skill-dir>/scripts/prepare_agenda.py --agenda-folder "<folder>" --meeting "<meeting>" --agenda "<agenda>"
python <skill-dir>/scripts/extract_proposal_inventory.py --manifest analysis-work/source_manifest.json --output analysis-work/proposal_inventory.json
```

先按技术含义给用户 topic 划定范围，在底稿简记包含的设计问题、排除的相邻问题和易混边界，再筛选文稿；不要仅凭标题或关键词判断。范围不清时先读相关正文，不能把不确定项直接归为范围外，也不能因都影响性能就扩成整个议题分析。先记录观点及独立子项，最后再压缩措辞。

全文阅读每篇文稿，包括正文、表格、结论和必要图示。抽取器只提供候选：合并正文/Conclusion 重复，保留原编号，补入无 Proposal 标签的实质建议。区分历史引用、当前公司提议、会议结论。检查 extraction_warnings；标题式候选要读紧随的正文，4a/4b 不得改成重新编排的 5/6。只有全文审阅后才能标记 reviewed；转换有损且影响技术解释时查原件。

底稿保存 `source_manifest.json`、经过人工核对的 `proposal_inventory.json` 和 `brief.json`。每个当前观点归入正文；仅用户指定范围外的部分或有明确保留位置的同稿重复内容可省略。混合范围的 Proposal 分开取舍。不要把所有 Observation 当独立方案；但有实质立场时补入。英文摘录必须在其对应原文中找到，并语义核对中文归纳及公司归属。范围与合并的实例见 [双向覆盖复核](references/brief-notes.md#双向覆盖复核)。

关于规范行为的实质结论需核对具体版本和条款；仅转述公司文稿时不要伪装成独立核验。会议共识须有 chair notes/report 等会议级证据。会前输入写明快照日期，不能写成会后结论。必要范围说明集中为一句，不逐段重复。

## 生成和检查

默认使用精简生成器，**不要默认运行详细报告生成器**：

```bash
python <skill-dir>/scripts/build_brief.py   --manifest analysis-work/source_manifest.json   --proposal-inventory analysis-work/proposal_inventory.json   --brief analysis-work/brief.json   --validation-report analysis-work/brief-validation.json   --coverage-review analysis-work/coverage-review.md   --output "<meeting>_<agenda>_简明总结.docx"
```

新报告使用 brief-3 数据；每段引文用唯一 after 短句绑定位置，并在底稿记录它提供的新增细节。省略项须指明用户范围边界，或对应的已保留同稿观点 ID。脚本检查来源哈希、英文原文存在性、观点出处和覆盖记录；有映射或有省略理由不等于语义完整。阅读 coverage-review.md 中的原文与对应总结句：从原文反查独立子观点是否写到，从总结反查归因、条件及引文关系是否成立；所有省略项另行回看。多子项或多主题的 Proposal，底稿用短句列出各动作/选项及其正文位置，只对这些易丢项增加细分记录。同步 document_reviews 的 selected_position_ids，旧清单不能代替本次复核。公式核对原稿，忽略排版不得删掉减号等运算符。构建时自动校验，不复用过期的检查结果。该复核底稿默认不交付，不增加正文篇幅。

主环境有 `documents` skill 时，使用其运行环境、authoring marker 和逐页渲染流程。其他 agent 使用可用 Python + python-docx 生成，并用 LibreOffice/Word 等渲染检查；`scripts/render_report.py` 支持宿主渲染器及 LibreOffice + Poppler 两种路径。缺少渲染或字体时据实标明未完成的检查，不能把生成成功当成版式检查通过。全部内容必须是可编辑原生段落，不能图片化或加编辑保护。检查公司/TDoc、英文换行和分页。不要为了减页数压小字体。

文稿笔记默认中文宋体、英文 Arial，统一 10 磅（含标题和说明），用加粗及段间距区分层级；用户另行指定时按其要求。混排段落设置 eastAsia=宋体、ascii/hAnsi=Arial，不把整段强制成单一字体。

交付前逐条回看：中文是否清楚分类和主张，括号是否提供机制细节或必要理由，是否贴紧对应公司与句子？引文若描述旧机制、比较对象、未选定选项或仿真假设，正文或短标签须标明，防止被读成公司的新机制。删去与中文同义复述的引文，不能为凑引文而添加括号。对于模糊名称，确认已解释到来源所能支持的程度，或明确未展开。篇幅依据内容，不追求固定页数。最终只链接需要的产物，简短说明关键限制即可。

## 根据反馈修订

用户用某一条举例指出问题时，回看全文中同类问题，不只修示例。机制说明以读者能理解来源给出的判据、动作或例子为准；不为满足固定模板而补出原文没有的步骤。参考 [已认可写法示例](references/brief-notes.md#已认可写法示例)。

从用户最后认可的版本继续修改，保留其分类和简洁度；只补有信息增量的细节。若用户已在 Word 中编辑或批注，以实际文件为准，保留笔记、批注和编辑内容；不能直接从旧 JSON 重建覆盖。修订后同步底稿，另存可比较版本。单纯调整字体或版式时保留已核对的正文，检查文字未变及分页即可；内容或来源发生变化时再核对受影响部分。已完成的检查无需反复运行或向用户播报内部校验名称。

## 何时用详细模式

只有用户要求逐 Proposal 审计、完整证据附录或详细方案比较时，读 [详细流程](references/detailed-workflow.md) 和 [详细分析 schema](references/analysis-schema.md)，再使用 `build_report.py`/`build_html.py`。详细模式仍服从用户篇幅和结构要求。简明模式无需为生成短报告而额外构建庞大的 v2 analysis.json。
