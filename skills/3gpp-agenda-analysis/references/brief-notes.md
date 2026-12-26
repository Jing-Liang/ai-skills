# 简明技术笔记

## 结构示例

指定 topics 的默认形式与已交付 9.4.1/9.4.2 一致：**Topic → 技术方向 → 公司（TDoc）：中文主张，紧接对应机制的英文节选**。例如 Topic 2 下分“报告承载”“报告配置关联”“报告内容”，Topic 3 下分“事件输入”“模块化条件”“AND/OR 组合”；具体方向服从本次来源，不固定套用这些名称。基础沿用和增强放入各自技术方向，不能只保留新方案。内部覆盖底稿不作为报告正文。

以下仅展示写法，A/B 与编号为占位，不是会议事实：

> 1、沿用基线
>
> - 测量放松：A（R2-xxxxxxx）、B（R2-yyyyyyy）支持沿用 low mobility / not-at-cell-edge 原则。
>
> 2、机制优化
>
> - MSE：A（R2-xxxxxxx）想给重选计数加过滤条件（“[原文中的信号衰减门限及计数条件]”）；B（R2-yyyyyyy）想换测量指标（“[原文中的参考值、比较公式或更新规则]”）。
> - Inter-RAT：A（R2-xxxxxxx）想保留源 RAT context 供返回时恢复；B（R2-yyyyyyy）研究收益，没提具体方案。

不要在每个条目后再加“综合判断”“下一步”“方案关系”。单公司观点仍可单列；相近观点合并公司，但不要用一家的英文引文替所有公司背书。用户的 #135/#135bis 示例决定表达风格，不自动成为其他会议的已核实证据。

## 括号的任务

中文说主张，英文补充工作方式。仅写“想用 RSRP change”（“RSRP change shall be used”）没有信息增量，应继续查正文。原文若给公式就保留公式，给流程就保留关键步骤，给例子就保留例子；原文若只建议借鉴 RRM relaxation，应说明未给新阈值/状态映射，而非用同义 Proposal 填括号。

每个摘录必须贴紧其解释的短句，不能跨过下一家公司的观点。一个中文短句可绑定多段确切节选，必要时用“累加/择一”“条件/更新”等短标签。删掉其他公司的句子后，引用与主张仍应自洽。来源属于旧 NR 判据的，明确这是公司借鉴的基线，不当作已定义的 6G 新算法。

原文匹配正确也可能挂错关系。例如中文写“研究 partial MAC reset”，后接“flush all HARQ buffers”会让人误以为 partial reset 要清空全部 HARQ；这是文稿用来说明问题的 full reset 行为，应标“完整 reset 的动作/现有问题”。引用仿真中的窗口、阈值或收益时也标明其角色，不写成选定参数或会议结论。标签用于解除实际歧义，不必给每条引文机械加标签。

## 已认可写法示例

以下取自用户认可的 RAN2#136 9.3.2.6 修订版，仅作为表达标尺；其他会议必须重新查证，不沿用这里的公司立场或技术结论。

- **机制有细节时**：LG（R2-2609162）：借鉴 NR 低移动性测量放松，比较服务小区参考值 SrxlevRef 与当前值 Srxlev（“(SrxlevRef – Srxlev) < SSearchDeltaP”）；信号上升时重置参考值（条件：“If (Srxlev - SrxlevRef) > 0”；动作：“The UE shall set the value of SrxlevRef to the current Srxlev value of the serving cell.”）。这是所引 NR 判据，尚未给出完整 6G 三状态算法。
- **来源没有展开时**：InterDigital（R2-2608862）：想将服务小区 RSRP variation 用于 HSDN mobility-state 判断；只指向 RRM relaxation，没有给公式、门限或状态映射。

第一例演示局部引文如何补充比较关系及更新动作，并非 LG 完整机制清单。不要用“支持 serving-cell measurement variation”（“measurement variation shall be used”）这种同义引文代替解释；也不要把第一家的具体判据移给第二家。缺失说明写具体缺什么，避免每点都机械追加“未给具体方案”。

## brief.json

```json
{
  "schema_version": "brief-3",
  "analysis_scope": "按用户所指技术含义记录本次全部议题或指定 topic 的范围。",
  "title": "RAN2 136 议题 9.3.2.6 文稿总结",
  "scope_note": "议题范围、资料日期以及必要的会议状态说明，一句话。",
  "sections": [{
    "title": "机制优化",
    "items": [{
      "id": "b01",
      "label": "MSE",
      "points": [{
        "sources": [{"company": "公司原名或常用简称", "tdoc": "R2-xxxxxxx"}],
        "text": "中文主张及必要机制；后续观点另写。",
        "proposal_ids": ["来自已核对 inventory 的当前观点 ID"],
        "excerpts": [{
          "tdoc": "R2-xxxxxxx",
          "after": "中文主张及必要机制",
          "text": "exact contiguous English excerpt",
          "purpose": "mechanism",
          "adds_detail": "摘录比中文多说明了哪些动作、条件或参数，供语义回看。"
        }]
      }]
    }]
  }],
  "omitted_positions": {}
}
```

同一 point 可以合并多家公司，sources 按原文归属列出，text 直接说明共同点或差异。公司简称需人工核实；脚本只检查 TDoc 和观点来源是否对应，不证明简称身份或语义蕴含。英文节选可来自 Proposal、Observation 或正文，由 excerpts.tdoc 确定归属。

`after` 是 text 中恰好出现一次的原样短句，引文插在该短句后；不要选择整段末尾来规避局部对应。同一位置的多段引文合并在一个括号，可用可选 `label` 区分。`purpose` 为 mechanism / condition / rationale / example / boundary；`adds_detail` 只在底稿中，不打印。brief-1/2 仅保留兼容，新的报告使用 brief-3。程序校验新增信息字段不为空，技术信息增量仍需人工语义审阅。

引文归一化只忽略格式，不可丢失算术符号。例如 `(Srxlev - SrxlevRef) > 0` 中的减号必须保留；排版中的列表符号也不能被不加区分的空白清理误当成运算符删除。公式与符号有疑问时核对 Word/PDF 原件。

proposal_ids 是内部追溯映射，通常不在正文显示。每个范围内当前观点至少映射到一处；合并点须实际涵盖其独立动作/选项及关键条件，不以挂 ID 代替内容。基础沿用也属于当前立场；没有更多机制时可以只写一句中文，不强加确认式引文。历史会议引用不要当当前公司建议计入。

只有两种省略记录（仅在底稿，不打印）：

```json
{
  "范围外的观点ID": {
    "kind": "out_of_scope",
    "reason": "说明该观点实际讨论什么，混合内容中哪些已保留。",
    "scope_basis": "指出用户限定的哪一范围边界使这部分不属于本次分析。"
  },
  "同稿重复观点ID": {
    "kind": "duplicate",
    "reason": "说明与保留点重复的实质内容。",
    "covered_by": ["正文已经映射的同稿观点ID"]
  }
}
```

若直接合并入正文，应把 ID 加到该 point，而非记为 omitted。不同公司的相同立场不是可删除的同稿重复，合并时仍列公司/TDoc。不新颖、基础功能、没有详细方案均不是省略依据。脚本只能检查记录结构和引用，不能证明范围判断正确：交付前从原文逐项回看省略项，并对多子项 Proposal 反查正文，核对动作、条件和不同选项是否被压掉。例：ZTE R2-2608598 P5–P7 可以合成一个短点，但广播 PLMN、AS→NAS 上报 PLMN、AS→NAS 上报 TA 三项都需出现。

## 双向覆盖复核

先按用户含义划定范围，例：mobility robustness 可含失败识别/预防，不能只收 RLF/HOF 后恢复；reporting 可含资源与报告配置的关联，不能只收 RRC/MAC CE 承载。相邻范围也需区分：early UL sync 不自动等于 UL-based mobility decision；报告配置动态选用不表示必须全面分析所有测量资源/省电方案。用实际内容判断，不把例子固化为其他任务的必选范围。

`build_brief.py --coverage-review analysis-work/coverage-review.md` 将每个当前观点的原文候选、源文件行号、正文对应句（含局部引文）或省略依据放在一起。它不自动认定语义覆盖；提取器本身漏掉的正文立场仍需全文审阅发现。回看两条方向：

- 原文 → 总结：各独立动作、不同选项、决定性条件和保留意见是否出现？只有编号没有对应内容，算未覆盖。复杂 Proposal 在底稿简记“子项 → 对应句”；短的单一观点不增加这层记录。
- 总结 → 原文：每家公司是否真的持该立场？英文是否解释当前方案，还是历史基线/对照选项？中文因果、适用范围和消息方向是否有支持？

单独复核全部省略项，不用批量套写“通用框架、无新增细节、与已有类似”作为理由。混合内容只排除范围外部分，范围内部分保留并关联原 ID；同一公司同一动作跨小节可以交叉指向，无需全文重复。审计底稿、document_reviews 与正文保持同步；跨文稿相似度或覆盖计数仅是线索，不用于判定公司共识或替代阅读。

`build_brief.py` 不传 --output 时只校验；`.docx` 输出原生可编辑段落，`.md` 输出同内容的 Markdown。Word 创建前遵循 documents skill 的 marker，创建后逐页渲染检查。HTML 不是默认交付；如需 HTML 可按同样笔记结构另行排版，不应为 HTML 请求自动切换到详细模式。
