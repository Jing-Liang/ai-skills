# `publish_bundle.json` 标准协议（衔接第 1~3 期）

每期视频在完成剪辑导出 `16:9` 成片后，在 `projects/<YYYY-MM-slug>/` 目录下生成一份唯一的 `publish_bundle.json`，作为整个运营工作室的**单一事实源（Single Source of Truth）**：

- **第 1 期（封面工厂 & 文案包）**：读取 `cover` 配置生成 `16:9` / `3:4` / `6:7` 三套封面，并把导出路径回写进 `platforms.*.cover_path`。
- **第 2 期（半自动预填发布器）**：读取 `video_path` + `platforms.<name>`（标题、简介、Tags、封面、合集/分区），串行打开真实 Chrome 预填并存草稿。
- **第 3 期（发后数据 & 评论汇总）**：在人工点发布后，将 4 平台的实际作品 ID/链接回填进 `published_urls`，定时只读采集后台数据与新评论。

## 核心字段结构

```json
{
  "project_id": "2026-12-calgary-livestream",
  "video_title_internal": "加拿大卡尔加里跨国直播复盘",
  "video_path": "/abs/path/to/final_16x9.mp4",
  "duration_str": "06:25",
  "cover": {
    "default_layout": "split-stage",
    "font_style": "heavy",
    "theme": "blue-white",
    "badge": "跨国多机位实战",
    "badge_accent": "live",
    "headline_line1": "加拿大直播",
    "headline_line2": "差点翻车",
    "subline": "开播前3分钟断网 · 5G工程师单人救场",
    "portrait_cutout": "assets/portrait_main.png",
    "bg_primary": "assets/scene_stage.jpg",
    "bg_secondary": "assets/scene_crisis.jpg",
    "portrait_scale": 1.0,
    "portrait_offset_x": 0,
    "portrait_offset_y": 0
  },
  "platforms": {
    "bilibili": { "title": "...", "description": "...", "tags": [], "category": "...", "pinned_comment": "...", "cover_ratio": "16:9", "cover_path": "..." },
    "xiaohongshu": { "title": "...", "description": "...", "tags": [], "cover_ratio": "3:4", "cover_path": "..." },
    "douyin": { "title": "...", "description": "...", "tags": [], "collection": "...", "cover_ratio": "3:4", "cover_horizontal_path": "...", "cover_path": "..." },
    "shipinhao": { "title": "...", "description": "...", "tags": [], "extended_link_note": "...", "cover_ratio": "6:7", "cover_path": "..." }
  },
  "published_urls": {
    "bilibili": "",
    "xiaohongshu": "",
    "douyin": "",
    "shipinhao": ""
  }
}
```
