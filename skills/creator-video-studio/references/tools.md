# 本地工具

Python 3.9+，FFmpeg 和 FFprobe 放在 PATH。ExifTool 为可选项。渲染示例需要 FFmpeg 支持 libass、libx264 与中文字体。默认字体 PingFang SC，换平台可编辑 assets/base.ass。先切换到包含 SKILL.md 的目录，在独立工作区运行。

```sh
python3 scripts/studio.py doctor
python3 scripts/studio.py scan "/素材目录或文件" "/工作区/素材索引"
python3 scripts/studio.py qc "/工作区/样片.mp4" "/工作区/质检01.json"
python3 scripts/studio.py subs assets/cues.json "/工作区/字幕01"
python3 scripts/studio.py demo "/工作区/排版01.mp4"
```

- scan 递归读取所给范围，跳过符号链接。按路径、大小和修改时间复用探测结果，扫描前确认范围与磁盘。每次单独写 index，缓存不含素材本身。对 LUT 仅登记，rights 未确认不能据此发布。项目 JSON 的素材记录可关联文件名，记录授权和适用条件。不要上传私有索引。
- qc 解码首路音视频，汇总响度、真峰值、黑场、冻结、静音候选，阈值见脚本。无音频的文件没有响度结果。它不能验证剪点、隐私、字幕含义、嘴型和审美。
- subs 使用 assets/cues.json 的毫秒格式。每条中文、英文各一行，focus 可选。检查空行、时间、重叠和重点词，生成 SRT、双样式 ASS。超长句需人工断句，模板为横屏试排。demo 仅为无声排版校验。未内置 ASR、翻译、剪映解析、调色或完整混音。
- 除索引缓存可追加外，都使用新输出名。命令打印本次耗时。跨 AI 只发干净工具包和经过检查的任务书。不要分享缓存、账号或带私人路径的附件。

动态包装选型时，HTML/CSS/SVG 适合快速排版，可交给 HyperFrames 做局部时序。多次复用且需要帧级控制时可用 Remotion 组件。保持时间数据与图形独立，先用 3 秒输出验证中文字体、透明边缘、编码时基和授权，再决定是否引入。两者都不属于工具包依赖。
