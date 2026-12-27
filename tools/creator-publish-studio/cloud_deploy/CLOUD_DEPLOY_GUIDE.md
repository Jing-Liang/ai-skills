# Publish Studio 24 小时云端部署指南（彻底脱离 Mac）

> 目标：在你的国内阿里云服务器上 24 小时无人值守运行跨平台数据同步、评论汇总、企业微信红点推送，并通过独立子域名 **`https://studio.yourdomain.com`** 在 iPhone 主屏幕像原生 App 一样使用——**100% 不影响你现有的 `yourdomain.com` 个人网站**。

---

## 阶段 A：ICP 备案审核期间就能先跑起来（不动域名解析，绝不影响备案）

1. **在阿里云控制台安全组放行 `TCP 8765`**（等阶段 B 换 HTTPS 443 后再关掉 8765）。
2. **在你的 Mac 终端执行一条一键部署命令**（把 `<服务器IP>` 和 `<强口令>` 换成你的）：
   ```bash
   cd /path/to/creator-publish-studio
   chmod +x cloud_deploy/deploy_from_mac.sh
   ./cloud_deploy/deploy_from_mac.sh root@<你的服务器IP> "http://<你的服务器IP>:8765" "<你的6~8位强口令>"
   ```
   这一条命令会自动完成：
   - 同步代码 + 把你本地已同步好的 **52 条作品和评论 SQLite 数据库**无损迁到云端；
   - 自动给 2G 内存服务器配好 **2GB Swap 虚拟内存** + 中文字体 + Playwright Chromium；
   - 注册 **`publish-studio.service`**（24h 开机自启，强制 PIN 口令保护）和 **`publish-studio-sync.timer`**（每天 `08:30 / 12:30 / 16:30 / 20:30 / 23:30` 自动静默同步四平台并推企业微信）。
3. **打开 `http://<你的服务器IP>:8765` 完成一次性扫码登录 + 企业微信配置**：
   - 输入你刚设的强口令进入 → 点「📊 评论与数据中心」；
   - 贴上你的**企业微信群机器人 Webhook** 点测试；
   - 点页面里的 **「微信视频号扫码 / 小红书扫码 / 抖音扫码 / B站扫码」**，直接看网页里刷出来的官方二维码扫码登录（以后哪天视频号登录过期，企业微信会自动发提醒，手机打开再扫 5 秒就续上，全程无需连电脑）。

---

## 阶段 B：ICP 备案通过后 1 分钟切到 `https://studio.yourdomain.com`

1. 在你的域名 DNS 解析后台，新增一条 **仅针对子域名 `studio`** 的 `A` 记录指向你的服务器公网 IP（**绝对不要动 `@` 和 `www`，确保 `yourdomain.com` 主站 100% 原样不动**）。
2. 在服务器上启用我们准备好的独立 Nginx 配置并一键申请免费 HTTPS 证书：
   ```bash
   # Ubuntu / Debian:
   cp /opt/publish-studio/cloud_deploy/nginx_studio_creator.conf /etc/nginx/sites-available/studio.yourdomain.com
   ln -sf /etc/nginx/sites-available/studio.yourdomain.com /etc/nginx/sites-enabled/
   nginx -t && systemctl reload nginx
   apt-get install -y certbot python3-certbot-nginx
   certbot --nginx -d studio.yourdomain.com
   ```
   *(若使用阿里云 ESA 免费版，也可以直接在 ESA 里把 `studio.yourdomain.com` 源站指向这台服务器 IP，0 元开启国内加速和 HTTPS。)*
3. 更新推送链接环境变量为 `https://studio.yourdomain.com`（重跑一次 `deploy_from_mac.sh root@<IP> https://studio.yourdomain.com` 即可），并可在阿里云安全组关闭 8765 端口（只保留 80/443）。
4. 用 iPhone Safari 打开 **`https://studio.yourdomain.com`** → 输一次强口令 → 点底部「分享 → **添加到主屏幕**」，完成！
