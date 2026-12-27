# Creator Publish Studio（多平台封面 + 半自动存草稿发布工作室 · 第 1~2 期）

与现有 [creator-video-studio](../creator-video-studio)（剪辑生产）无缝衔接的**成片后五平台发布运营工作台**，覆盖 **B站（长视频）· 抖音（横屏视频）· 微信视频号（完整视频）· 小红书（知识向多图图文）· 即刻（纯文字复盘动态）**。

## 目录结构

```text
creator-publish-studio/
├── README.md
├── publish.sh                        # 🌟 第 2 期一键命令入口（封装 .venv）
├── cover_factory/                    # 第 1 期：可复用封面工厂
│   ├── pick_frames.py                # 自动挑帧
│   ├── cutout.swift + cutout.py      # Apple Neural Engine 原生 0.3s 本地抠图
│   ├── brush_title_hero_svg.html     # 江湖体蓝白干笔刷超大号花字模板（零 AI、无限改字）
│   ├── compose_hybrid_covers.py      # 100% 实拍剧照 + 本地抠图 + 蓝白花字 -> 一键出 16:9 / 3:4 / 6:7
│   ├── xhs_cards_template.html       # 小红书 3:4 蓝白知识卡片模板（1080×1440）
│   ├── render_xhs_cards.py           # 一键把 publish_bundle.json 渲染成 6 张小红书干货图文卡片
│   └── build_preview_studio.py       # 生成浏览器工作台（五平台文案一键复制）
├── copy_factory/                     # 第 1 期：publish_bundle.json 协议与模板
├── publisher/                        # 第 2 期：本机真实 Chrome 五平台半自动存草稿/预填发布器
│   ├── chrome_session.py             # 独立持久化真实 Chrome 管理（~/.creator-publish-chrome-profile）
│   ├── base_uploader.py              # 防风控安全底座：双锁禁点发布 + 遇验证/改版自动降级人工复核
│   ├── publish_cli.py                # 统一命令：dry-run / login / status / run
│   └── uploaders/                    # 五平台适配器：bilibili / xiaohongshu(图文) / douyin / shipinhao / jike(纯文字)
└── projects/
    └── 2026-12-calgary-livestream/   # 首期实战样板：《加拿大直播差点翻车》
```

## 第 2 期：四平台半自动预填与存草稿（3 步上手）

### 第 1 步：离线发布前自检（零浏览器、1 秒查字数/封面/视频）
```bash
./publish.sh dry-run \
  --bundle projects/2026-12-calgary-livestream/publish_bundle.json \
  --video /path/to/你的剪映导出成片.mp4
```

### 第 2 步：首次建立专属真实 Chrome 登录态（仅需扫一次码）
```bash
./publish.sh login
```
会自动唤起你本机的真实 Google Chrome（使用独立配置目录 `~/.creator-publish-chrome-profile`，**不影响你日常正在用的 Chrome**），打开四平台创作后台供你扫码登录并长期保持会话（之后可随时用 `./publish.sh status` 检查登录是否过期，特别是微信视频号）。

### 第 3 步：一键串行半自动上传 + 存草稿（方式 B+，严格不点发布！）
```bash
# 也可以趁视频还没导出前，先单独发小红书知识图文 + 即刻纯文字（无需 --video！）
./publish.sh run \
  --bundle projects/2026-12-calgary-livestream/publish_bundle.json \
  --platforms xiaohongshu,jike \
  --mode draft

# 视频导出后，五平台全量串行半自动预填 + 存草稿：
./publish.sh run \
  --bundle projects/2026-12-calgary-livestream/publish_bundle.json \
  --video /path/to/你的剪映导出成片.mp4 \
  --mode draft
```

> **安全护栏**：代码层彻底不含任何“点击发布”逻辑，`safe_click_draft` 会双锁校验按钮文字**必须包含「草稿/暂存」且绝不包含「发布/发表/投稿」**；遇到滑块/扫码验证绝不尝试绕过，立即通过 macOS 响铃通知你亲手处理。每次运行都会在 `projects/<id>/publish_runs/` 下保留截图与 JSON 日志。
