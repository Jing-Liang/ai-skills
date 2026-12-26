# 安装与首次验证

解压，保留完整的 `cr-review-lj` 文件夹。放入产品的技能目录，或让所用代理读取 `SKILL.md` 并访问相对路径。此包承接 `3gpp-cr-review` 与 `ran2-cr-review-lj` 的审查用途，升级时将同类旧安装移到发现目录之外。旧 v1 审查记录和源文件可留存，`cr_review report` 支持重出。

需 Python 3.9+ 和 lxml。可以使用当前产品带的依赖环境，或建立虚拟环境后执行 `python -m pip install -r requirements.txt`。macOS / Linux 从包目录运行 `sh selfcheck.sh`。Windows 用 `selfcheck.cmd`，若 `python` 未加入 PATH，可设 `PYTHONPATH` 到 scripts 目录并运行 `py -3 -m selfcheck`。如需指定解释器，可在 scripts 目录用该解释器运行 `-m selfcheck`。首次验证应跑完整回归，`--fast` 只做基础检查。系统临时目录和报告输出目录需要可写。

手册快照用于离线回退。相应的规范基线、模板核验、历史材料与 Word 页面渲染由实际环境提供，缺失时报告保留待确认。更换资料版本、排障和实际命令查 [操作说明](references/operations.md) 与 [排障](references/pitfalls.md)。
