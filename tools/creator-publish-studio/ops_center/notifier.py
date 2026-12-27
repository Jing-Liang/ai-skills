#!/usr/bin/env python3
"""
WeCom (企业微信群机器人 Webhook) & macOS Notification Helper for Phase 3 Ops Center.
Sends clean, low-noise Chinese summaries (zero marketing fluff).
"""
from __future__ import annotations

import json
import subprocess
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any

PLAT_CN = {
    "bilibili": "B站",
    "douyin": "抖音",
    "shipinhao": "微信视频号",
    "xiaohongshu": "小红书",
    "jike": "即刻",
}


def notify_mac(title: str, message: str) -> None:
    try:
        t = title.replace('"', "'")
        m = message.replace('"', "'")
        subprocess.run(
            ["osascript", "-e", f'display notification "{m}" with title "{t}"'],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except Exception:
        pass


def send_wecom_markdown(webhook_url: str, content: str) -> tuple[bool, str]:
    url = (webhook_url or "").strip()
    if not url:
        return False, "尚未配置企业微信机器人 Webhook 地址"
    if not url.startswith("https://qyapi.weixin.qq.com/"):
        return False, "Webhook 地址应以 https://qyapi.weixin.qq.com/ 开头"
    payload = json.dumps(
        {"msgtype": "markdown", "markdown": {"content": content[:3900]}},
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if body.get("errcode") == 0:
            return True, "企业微信推送成功"
        return False, f"企业微信返回错误：{body.get('errmsg', body)}"
    except Exception as e:
        return False, f"请求失败：{e}"


def send_test_message(webhook_url: str) -> tuple[bool, str]:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    md = (
        f"### Publish Studio 推送连通测试\n"
        f"> 时间：{ts}\n"
        f"> 状态：<font color=\"info\">企业微信群机器人连接正常</font>\n\n"
        f"后续新评论提醒与跨平台数据简报会自动推到这里。"
    )
    return send_wecom_markdown(webhook_url, md)


def _fmt_cn_num(n: Any) -> str:
    v = int(n or 0)
    if v >= 10000:
        s = f"{v / 10000:.1f}".rstrip("0").rstrip(".")
        return f"{s}万"
    return f"{v:,}"


def build_summary_markdown(
    dashboard: dict[str, Any],
    new_comments: list[dict[str, Any]] | None = None,
    expired_platforms: list[str] | None = None,
    studio_url: str = "",
) -> str:
    """
    Ultra-scannable mobile-first WeCom Markdown card (~8-12 lines max).
    Priority order:
      1. Login expiry warning (if any)
      2. New/unread comments (top 3, clean quote format)
      3. Compact 2-line cross-platform data snapshot + top growing works (only if growing)
    """
    ts = datetime.now().strftime("%m-%d %H:%M")
    t = dashboard.get("totals") or {}
    by_p = dashboard.get("by_platform") or {}
    works = dashboard.get("works") or []
    nc = new_comments or []
    exp = expired_platforms or []
    unread = int(t.get("unread_comments") or 0)

    lines: list[str] = []

    # Title line — adapts to what's actually important right now
    if nc:
        lines.append(f"**💬 新评论提醒（{len(nc)} 条）**  <font color=\"comment\">{ts}</font>")
    else:
        lines.append(f"**📊 跨平台数据简报**  <font color=\"comment\">{ts}</font>")

    # 1. Login expiry alert (compact, actionable)
    if exp:
        exp_names = "、".join(PLAT_CN.get(p, p) for p in exp)
        lines.append(f"\n<font color=\"warning\">⚠️ 登录已过期：{exp_names}</font>（打开控制台点扫码即可续期）")

    # 2. Comments section (top 3 max, clean & readable)
    if nc:
        lines.append("")
        for c in nc[:3]:
            p_cn = PLAT_CN.get(c["platform"], c["platform"])
            author = (c.get("author") or "用户")[:16]
            text = (c.get("content") or "").replace("\n", " ").strip()[:48]
            work_t = (c.get("work_title") or "").strip()[:20]
            work_hint = f"  <font color=\"comment\">· {work_t}</font>" if work_t else ""
            lines.append(f"> `{p_cn}` **{author}**：{text}{work_hint}")
        if len(nc) > 3:
            lines.append(f"<font color=\"comment\">……还有 {len(nc) - 3} 条未读，打开控制台查看</font>")

    # 3. Ultra-compact data snapshot (2 lines total!)
    lines.append("")
    unread_part = f" ｜ 未读 <font color=\"warning\">**{unread}**</font>" if unread > 0 else " ｜ <font color=\"info\">评论已清零</font>"
    lines.append(
        f"总播 **{_fmt_cn_num(t.get('views'))}** ｜ 赞 **{_fmt_cn_num(t.get('likes'))}** ｜ 藏 **{_fmt_cn_num(t.get('collects'))}**{unread_part}"
    )

    plat_bits = []
    for pk in ("bilibili", "xiaohongshu", "shipinhao", "douyin"):
        if pk in by_p:
            plat_bits.append(f"{PLAT_CN.get(pk, pk)} {_fmt_cn_num(by_p[pk].get('views'))}")
    if plat_bits:
        lines.append(f"<font color=\"comment\">{' · '.join(plat_bits)}</font>")

    # 4. Only show works that actually grew since last sync (max 2, zero noise)
    growing = [w for w in works if (int(w.get("views") or 0) - int(w.get("prev_views") or 0)) > 0]
    growing.sort(key=lambda w: int(w.get("views") or 0) - int(w.get("prev_views") or 0), reverse=True)
    if growing:
        lines.append("")
        for w in growing[:2]:
            dv = int(w.get("views") or 0) - int(w.get("prev_views") or 0)
            p_cn = PLAT_CN.get(w["platform"], w["platform"])
            title = (w.get("title") or "作品")[:18]
            lines.append(f"📈 `{p_cn}` {title}  <font color=\"info\">+{_fmt_cn_num(dv)} 播</font>")

    # 5. Clean footer link (only show clickable link if a real public/LAN URL is set)
    if studio_url and "127.0.0.1" not in studio_url and "localhost" not in studio_url:
        lines.append(f"\n[👉 打开控制台一键回复]({studio_url})")
    else:
        lines.append("\n<font color=\"comment\">打开 Publish Studio 查看全部与一键回复</font>")

    return "\n".join(lines)


# ==============================================================================
# iPhone Bark Native Push (Zero-Config iOS APNs Notifications + Red Badge!)
# ==============================================================================
def _parse_bark_url(raw_url: str) -> tuple[str, str]:
    """
    Accepts any format the user pastes from Bark App:
      - https://api.day.app/AbCdEf123456/
      - https://api.day.app/AbCdEf123456/这里改成你自己的推送内容
      - https://my-bark.example.com/AbCdEf123456/
      - AbCdEf123456 (raw device key)
    Returns (push_endpoint, device_key).
    """
    s = (raw_url or "").strip()
    if not s:
        return "", ""
    if not s.startswith("http://") and not s.startswith("https://"):
        key = s.strip("/").split("/")[0]
        return "https://api.day.app/push", key
    parsed = urllib.parse.urlparse(s)
    if not parsed.netloc:
        return "", ""
    segs = [seg for seg in parsed.path.split("/") if seg]
    if not segs:
        return "", ""
    base = f"{parsed.scheme}://{parsed.netloc}"
    return f"{base}/push", segs[0]


def send_bark_push(
    bark_url: str,
    title: str,
    body: str,
    *,
    badge: int | None = None,
    click_url: str = "",
    group: str = "PublishStudio",
) -> tuple[bool, str]:
    endpoint, device_key = _parse_bark_url(bark_url)
    if not endpoint or not device_key:
        return False, "请粘贴 Bark App 里复制的推送地址（形如 https://api.day.app/你的Key/）"

    payload_obj: dict[str, Any] = {
        "device_key": device_key,
        "title": title[:80],
        "body": body[:1200],
        "group": group,
    }
    if badge is not None:
        payload_obj["badge"] = max(0, int(badge))
    if click_url and (click_url.startswith("http://") or click_url.startswith("https://")):
        payload_obj["url"] = click_url

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload_obj, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        if int(res.get("code") or 0) == 200:
            return True, "iPhone Bark 推送成功（请看手机锁屏通知）"
        return False, f"Bark 返回错误：{res.get('message', res)}"
    except Exception as e:
        return False, f"Bark 请求失败：{e}"


def send_bark_test(bark_url: str, click_url: str = "") -> tuple[bool, str]:
    ts = datetime.now().strftime("%H:%M")
    return send_bark_push(
        bark_url,
        title="Publish Studio · 推送测试成功",
        body=f"时间 {ts}｜手机实时提醒已连通，后续各平台新评论、播放数据简报和登录过期提醒都会直接弹到这里。",
        badge=1,
        click_url=click_url,
    )


def build_bark_summary(
    dashboard: dict[str, Any],
    new_comments: list[dict[str, Any]] | None = None,
    expired_platforms: list[str] | None = None,
) -> tuple[str, str, int]:
    t = dashboard.get("totals") or {}
    nc = new_comments or []
    exp = expired_platforms or []
    unread = int(t.get("unread_comments") or 0)

    if exp:
        exp_names = "、".join(PLAT_CN.get(p, p) for p in exp)
        title = f"⚠️ 登录已过期：{exp_names}"
    elif nc:
        title = f"💬 收到 {len(nc)} 条新评论（待看 {unread}）"
    else:
        title = f"📊 跨平台数据简报（总播 {t.get('views', 0):,}）"

    lines: list[str] = []
    if exp:
        lines.append(f"请打开控制台扫码续期：{'、'.join(PLAT_CN.get(p, p) for p in exp)}")
    if nc:
        for c in nc[:4]:
            p_cn = PLAT_CN.get(c["platform"], c["platform"])
            author = c.get("author") or "用户"
            text = (c.get("content") or "").replace("\n", " ")[:42]
            lines.append(f"[{p_cn}] {author}：{text}")
        if len(nc) > 4:
            lines.append(f"…还有 {len(nc) - 4} 条新评论")
    lines.append(
        f"合计 {t.get('works_count', 0)} 作品｜播放 {t.get('views', 0):,}｜赞 {t.get('likes', 0):,}｜藏 {t.get('collects', 0):,}"
    )
    return title, "\n".join(lines), unread
