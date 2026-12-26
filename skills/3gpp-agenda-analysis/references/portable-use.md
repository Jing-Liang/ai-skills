# 安装、依赖与跨环境使用

本包包含分析规则、写法示例、简明/详细模式脚本及回归检查。默认始终输出简明报告：技术分类 → 公司（TDoc）→ 简短中文主张及紧邻的英文机制细节；Word 可编辑，中文宋体、英文 Arial、统一 10 磅。指定 topics 时按其含义分组，没有 topics 时自行归纳议题的技术方向。

## 给其他电脑和 agent

- 支持目录型技能的 agent：解压后将整个 `3gpp-agenda-analysis` 文件夹放入该 agent 的 skills 目录，保持 scripts/references/agents 的相对位置。
- Codex 常用位置是用户主目录的 `.codex/skills/`；如果当前环境设置了 CODEX_HOME，则用该目录下的 skills。其他 agent 使用其自身技能目录。
- 不支持自动发现技能的 agent：将整个目录作为工作资料，明确要求先读 `SKILL.md` 并使用相对路径访问引用文件。无需提供此前聊天记录。
- 提供会议、agenda、原始文稿或其本地目录；topics 可选。仅有汇总 Conclusion 不足以宣称完成全文分析。

可直接给 agent 这样的请求：

> 读取本目录的 SKILL.md，分析我提供的会议 agenda 文稿，按该技能默认的简明分类方式输出可编辑 Word。若我给出 topics，仅分析其技术含义覆盖的内容；未给 topics 时归纳整个 agenda。

## 依赖

- Python 3.10+。资料清点、提案抽取、结构校验和 Markdown 输出使用标准库。
- Word 输出需要 python-docx：在目标环境允许的 Python 环境执行 `python -m pip install -r <skill-dir>/requirements.txt`。宿主提供文档运行环境时优先复用。
- 下载/转换可选 3GPPHelper；它不包含在本包。已有可靠本地文稿时可使用其他转换工具，仍须核对原件、TDoc 和损失项。
- 预览需要可用的文档渲染器；通用路径需要 LibreOffice 和 Poppler 的 pdftoppm。字体使用目标电脑合法安装的宋体和 Arial，本包不分发字体。
- 没有宋体时不得把替代字体预览称为宋体检查通过；`--font` 仅显式选择预览字体，生成 Word 中的字体声明仍为宋体/Arial。自定义字体文件需先安装到所用渲染环境。

本包不含会议资料、账号、密码或已安装应用；新电脑的下载、安装和登录遵循该环境与用户授权。

## 渲染与检查

宿主支持 documents skill 时遵循其 marker 与运行环境要求。其他环境不要求安装 Codex 专用插件：

```bash
python <skill-dir>/scripts/render_report.py <report.docx> --output-dir <qa-folder>
```

脚本先查找宿主 documents 渲染器，否则查找 LibreOffice 和 pdftoppm；可显式传入：

```bash
python <skill-dir>/scripts/render_report.py <report.docx> --output-dir <qa-folder> --soffice <LibreOffice-executable> --pdftoppm <pdftoppm-executable> --font <installed-SimSun-font-file>
```

打开每一页图片检查。不能渲染时，可交付生成的 Word 并说明尚未完成视觉检查，不宣称已经验证版式。

## 自检

```bash
python -m unittest discover -s <skill-dir>/scripts -p "test_*.py"
```

这些检查覆盖提案分段、编号、公式符号、局部引文和省略记录等已知问题；不能代替全文阅读、技术归因及观点覆盖的语义回看。正文与底稿生成命令见 SKILL.md，字段与写法见 references/brief-notes.md。
