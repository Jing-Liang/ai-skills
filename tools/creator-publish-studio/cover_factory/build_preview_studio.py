#!/usr/bin/env python3
"""
Builds a self-contained interactive browser preview & 4-platform copy workbench
(`preview_studio.html`) inside any project directory from its `publish_bundle.json`.
Double-click `preview_studio.html` in Chrome/Safari to:
  - Toggle all 4 Blue-White layouts x 3 platform ratios live
  - Swap between extracted cutout portraits & scene backgrounds
  - Toggle Heavy vs Brush font style & Bilibili 4:3 safe-zone overlay
  - Edit cover text & portrait scale/position interactively
  - Review & 1-click copy Bilibili / Xiaohongshu / Douyin / Shipinhao titles, descriptions & tags
"""
from __future__ import annotations
import argparse, json
from pathlib import Path

HERE = Path(__file__).parent
STUDIO_ROOT = HERE.parent


HTML_TPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Creator Publish Studio · 封面与四平台文案工作台</title>
<style>
  :root {
    --bg: #070d1a;
    --panel: #0e182e;
    --card: #13203d;
    --border: rgba(105, 165, 255, 0.22);
    --blue: #1870ff;
    --blue-hi: #4ea2ff;
    --text: #eef5ff;
    --muted: #93add6;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, 'PingFang SC', 'Helvetica Neue', sans-serif;
    min-height: 100vh;
  }
  header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 16px 28px;
    background: rgba(11, 20, 40, 0.92);
    border-bottom: 1px solid var(--border);
    position: sticky; top: 0; z-index: 50;
    backdrop-filter: blur(12px);
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .brand-badge {
    padding: 5px 12px; border-radius: 999px;
    background: linear-gradient(135deg, #1870ff, #0046c7);
    font-size: 12px; font-weight: 800; letter-spacing: 0.06em;
  }
  .brand h1 { font-size: 18px; font-weight: 700; }
  .tabs { display: flex; gap: 8px; }
  .tab-btn {
    padding: 9px 18px; border-radius: 10px; border: 1px solid var(--border);
    background: transparent; color: var(--muted); font-size: 14px; font-weight: 600;
    cursor: pointer; transition: all .15s;
  }
  .tab-btn.active {
    background: var(--blue); border-color: var(--blue-hi); color: #fff;
    box-shadow: 0 4px 16px rgba(24, 112, 255, 0.35);
  }

  .section { display: none; padding: 24px 28px; max-width: 1580px; margin: 0 auto; }
  .section.active { display: block; }

  /* Cover Workbench */
  .studio-grid { display: grid; grid-template-columns: 360px 1fr; gap: 24px; align-items: start; }
  .controls {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 20px; display: flex; flex-direction: column; gap: 16px;
  }
  .ctrl-group label { display: block; font-size: 12px; color: var(--muted); font-weight: 600; margin-bottom: 6px; letter-spacing: 0.04em; }
  .pill-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .pill-row.three { grid-template-columns: 1fr 1fr 1fr; }
  .opt-btn {
    padding: 9px 10px; border-radius: 10px; border: 1px solid var(--border);
    background: var(--card); color: var(--text); font-size: 13px; font-weight: 600;
    cursor: pointer; text-align: center; transition: all .15s;
  }
  .opt-btn:hover { border-color: var(--blue-hi); }
  .opt-btn.active { background: var(--blue); border-color: #7cc0ff; color: #fff; }

  input[type="text"], select {
    width: 100%; padding: 9px 12px; border-radius: 10px;
    border: 1px solid var(--border); background: #091224; color: #fff;
    font-size: 14px; outline: none;
  }
  input[type="text"]:focus, select:focus { border-color: var(--blue-hi); }
  input[type="range"] { width: 100%; accent-color: var(--blue); }
  .slider-row { display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); margin-bottom: 3px; }
  .check-row { display: flex; align-items: center; gap: 8px; font-size: 13px; cursor: pointer; }
  .check-row input { width: 16px; height: 16px; accent-color: var(--blue); }

  .preview-stage-wrap {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 20px; display: flex; flex-direction: column; align-items: center; gap: 14px;
  }
  .stage-meta {
    width: 100%; display: flex; justify-content: space-between; align-items: center;
    font-size: 13px; color: var(--muted);
  }
  .iframe-box {
    position: relative;
    background: #040812;
    border-radius: 12px;
    overflow: hidden;
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55), 0 0 0 1px rgba(120, 175, 255, 0.25);
  }
  .iframe-box iframe {
    border: 0;
    transform-origin: top left;
    display: block;
  }
  .cli-box {
    width: 100%; background: #070e1d; border: 1px solid var(--border);
    border-radius: 10px; padding: 12px 14px;
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
  }
  .cli-box code { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 12px; color: #9ed0ff; word-break: break-all; }

  /* Exported PNG Gallery Strip */
  .gallery-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 18px; margin-top: 22px; }
  .gal-card { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; overflow: hidden; }
  .gal-card h3 { padding: 12px 16px; font-size: 14px; border-bottom: 1px solid var(--border); color: #cde2ff; }
  .gal-card img { width: 100%; display: block; background: #040812; }

  /* Copy Matrix */
  .platform-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; }
  @media (max-width: 1024px) { .studio-grid, .platform-grid { grid-template-columns: 1fr; } }
  .p-card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 20px; display: flex; flex-direction: column; gap: 14px;
  }
  .p-head { display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid var(--border); padding-bottom: 12px; }
  .p-name { font-size: 18px; font-weight: 800; display: flex; align-items: center; gap: 10px; }
  .ratio-chip {
    padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700;
    background: rgba(24, 112, 255, 0.22); color: #8ec5ff; border: 1px solid rgba(78, 162, 255, 0.4);
  }
  .field-box { background: #091224; border: 1px solid rgba(105, 165, 255, 0.16); border-radius: 12px; padding: 12px 14px; }
  .field-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .field-label { font-size: 12px; color: var(--muted); font-weight: 700; }
  .field-val { font-size: 14px; line-height: 1.65; white-space: pre-wrap; color: #eef5ff; }
  .tag-list { display: flex; flex-wrap: wrap; gap: 8px; }
  .tag-chip { padding: 4px 10px; border-radius: 8px; background: rgba(24, 112, 255, 0.16); color: #9ed0ff; font-size: 13px; }
  .copy-btn {
    padding: 5px 12px; border-radius: 8px; border: 1px solid rgba(78, 162, 255, 0.45);
    background: rgba(24, 112, 255, 0.18); color: #cce5ff; font-size: 12px; font-weight: 600;
    cursor: pointer; transition: all .15s; white-space: nowrap;
  }
  .copy-btn:hover { background: var(--blue); color: #fff; }
  .copy-btn.ok { background: #149954; border-color: #36d380; color: #fff; }
</style>
</head>
<body>
<header>
  <div class="brand">
    <span class="brand-badge">PUBLISH STUDIO · PHASE 1</span>
    <h1 id="projectTitle">加拿大直播 · 封面与四平台发布工作台</h1>
  </div>
  <div class="tabs">
    <button class="tab-btn active" onclick="switchTab('covers', this)">🎨 蓝白封面工厂（4版式 × 3尺寸）</button>
    <button class="tab-btn" onclick="switchTab('copy', this)">📝 四平台文案与 Tag 矩阵</button>
    <button class="tab-btn" onclick="switchTab('gallery', this)">🖼️ 已导出成品一览</button>
  </div>
</header>

<!-- TAB 1: Interactive Cover Workbench -->
<section id="tab-covers" class="section active">
  <div class="studio-grid">
    <div class="controls">
      <div class="ctrl-group">
        <label>版式切换（防止看腻 · 4套蓝白结构）</label>
        <div class="pill-row" id="layoutBtns">
          <button class="opt-btn active" data-val="split-stage">1. 实景人物版</button>
          <button class="opt-btn" data-val="center-drama">2. 杂志景深版</button>
          <button class="opt-btn" data-val="before-after">3. 斜切对撞版</button>
          <button class="opt-btn" data-val="tech-card">4. 极简科技版</button>
        </div>
      </div>

      <div class="ctrl-group">
        <label>平台画幅比例</label>
        <div class="pill-row three" id="ratioBtns">
          <button class="opt-btn active" data-val="16:9">B站 16:9</button>
          <button class="opt-btn" data-val="3:4">小红书 3:4</button>
          <button class="opt-btn" data-val="6:7">视频号 6:7</button>
        </div>
      </div>

      <div class="ctrl-group">
        <label>字体风格</label>
        <div class="pill-row" id="fontBtns">
          <button class="opt-btn active" data-val="heavy">思源超黑（现代硬核）</button>
          <button class="opt-btn" data-val="brush">魏碑手写（国潮张力）</button>
        </div>
      </div>

      <div class="ctrl-group">
        <label>真人抠图切换（AI 从视频自动挑帧）</label>
        <select id="portraitSelect"></select>
      </div>

      <div class="ctrl-group">
        <label>背景实景切换</label>
        <select id="bgSelect"></select>
      </div>

      <div class="ctrl-group">
        <label>顶部蓝白角标</label>
        <input type="text" id="inBadge" />
      </div>
      <div class="ctrl-group">
        <label>主标题第一行（纯白高亮）</label>
        <input type="text" id="inLine1" />
      </div>
      <div class="ctrl-group">
        <label>主标题第二行（电光蓝 + 厚白描边）</label>
        <input type="text" id="inLine2" />
      </div>
      <div class="ctrl-group">
        <label>副标题条（实景版/斜切版显示）</label>
        <input type="text" id="inSubline" />
      </div>

      <div class="ctrl-group">
        <div class="slider-row"><span>人像缩放</span><span id="valScale">1.00x</span></div>
        <input type="range" id="inScale" min="0.80" max="1.25" step="0.02" value="1.00" />
        <div class="slider-row" style="margin-top:8px;"><span>人像左右微调</span><span id="valOx">0px</span></div>
        <input type="range" id="inOx" min="-160" max="160" step="4" value="0" />
      </div>

      <label class="check-row">
        <input type="checkbox" id="inSafezone" />
        显示 B站 4:3 安全区 &amp; 右下角时长避让框
      </label>
    </div>

    <div class="preview-stage-wrap">
      <div class="stage-meta">
        <span id="metaDims">画布：1920 × 1080（B站 / 抖音横屏 / 视频号横屏）</span>
        <span>蓝白个人 IP 设计系统 · 实时渲染</span>
      </div>
      <div class="iframe-box" id="iframeBox">
        <iframe id="coverFrame"></iframe>
      </div>
      <div class="cli-box">
        <code id="cliCmd"></code>
        <button class="copy-btn" onclick="copyText(document.getElementById('cliCmd').textContent, this)">复制重新导出命令</button>
      </div>
    </div>
  </div>
</section>

<!-- TAB 2: 4-Platform Copy & Tag Matrix -->
<section id="tab-copy" class="section">
  <div class="platform-grid" id="platformGrid"></div>
</section>

<!-- TAB 3: Exported Static Gallery -->
<section id="tab-gallery" class="section">
  <div class="gallery-grid" id="galleryGrid"></div>
</section>

<script>
const BUNDLE = __BUNDLE_JSON__;
const TEMPLATE_REL = "__TEMPLATE_REL__";
const RENDER_SCRIPT_ABS = "__RENDER_SCRIPT_ABS__";
const BUNDLE_ABS = "__BUNDLE_ABS__";
const PORTRAIT_OPTIONS = __PORTRAIT_OPTIONS__;
const BG_OPTIONS = __BG_OPTIONS__;

const DIMS = {
  '16:9': { w: 1920, h: 1080, desc: '1920 × 1080（B站 16:9，内置 4:3 安全区 / 抖音与视频号横封）' },
  '3:4':  { w: 1080, h: 1440, desc: '1080 × 1440（小红书首图 / 抖音主页竖封）' },
  '6:7':  { w: 1080, h: 1260, desc: '1080 × 1260（微信视频号推荐流竖版大卡）' },
};

const state = {
  layout: BUNDLE.cover.default_layout || 'split-stage',
  ratio: '16:9',
  font: BUNDLE.cover.font_style || 'heavy',
  portrait: BUNDLE.cover.portrait_cutout,
  bg_primary: BUNDLE.cover.bg_primary,
  bg_secondary: BUNDLE.cover.bg_secondary,
  badge: BUNDLE.cover.badge,
  line1: BUNDLE.cover.headline_line1,
  line2: BUNDLE.cover.headline_line2,
  subline: BUNDLE.cover.subline,
  location_tag: BUNDLE.cover.location_tag || '',
  portrait_scale: BUNDLE.cover.portrait_scale || 1.0,
  portrait_offset_x: BUNDLE.cover.portrait_offset_x || 0,
  portrait_offset_y: BUNDLE.cover.portrait_offset_y || 0,
  safezone: false,
};

function switchTab(id, btn) {
  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('tab-' + id).classList.add('active');
  btn.classList.add('active');
  if (id === 'covers') fitIframe();
}

function copyText(txt, btn) {
  navigator.clipboard.writeText(txt).then(() => {
    const old = btn.textContent;
    btn.textContent = '已复制 ✓';
    btn.classList.add('ok');
    setTimeout(() => { btn.textContent = old; btn.classList.remove('ok'); }, 1400);
  });
}

function relToAbs(relPath) {
  // Resolve relative to preview_studio.html location
  return new URL(relPath, window.location.href).href;
}

function fitIframe() {
  const { w, h } = DIMS[state.ratio];
  const box = document.getElementById('iframeBox');
  const frame = document.getElementById('coverFrame');
  const maxW = Math.min(window.innerWidth - 460, 980);
  const maxH = Math.min(window.innerHeight - 260, 680);
  const scale = Math.min(maxW / w, maxH / h, 1);
  box.style.width = Math.round(w * scale) + 'px';
  box.style.height = Math.round(h * scale) + 'px';
  frame.style.width = w + 'px';
  frame.style.height = h + 'px';
  frame.style.transform = `scale(${scale})`;
}

function refreshCover() {
  const { desc } = DIMS[state.ratio];
  document.getElementById('metaDims').textContent = '画布：' + desc;
  const payload = {
    layout: state.layout,
    ratio: state.ratio,
    font: state.font,
    badge: state.badge,
    line1: state.line1,
    line2: state.line2,
    subline: state.subline,
    location_tag: state.location_tag,
    portrait: relToAbs(state.portrait),
    bg_primary: relToAbs(state.bg_primary),
    bg_secondary: relToAbs(state.bg_secondary),
    portrait_scale: state.portrait_scale,
    portrait_offset_x: state.portrait_offset_x,
    portrait_offset_y: state.portrait_offset_y,
    safezone: state.safezone,
  };
  const b64 = btoa(unescape(encodeURIComponent(JSON.stringify(payload))));
  document.getElementById('coverFrame').src = `${TEMPLATE_REL}?cfg_b64=${encodeURIComponent(b64)}`;
  document.getElementById('cliCmd').textContent =
    `python3 "${RENDER_SCRIPT_ABS}" --bundle "${BUNDLE_ABS}" --layout ${state.layout} --font ${state.font}`;
  fitIframe();
}

function bindGroup(id, key) {
  const container = document.getElementById(id);
  container.querySelectorAll('.opt-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      container.querySelectorAll('.opt-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      state[key] = btn.dataset.val;
      refreshCover();
    });
  });
}

function initControls() {
  document.getElementById('projectTitle').textContent = BUNDLE.video_title_internal || BUNDLE.project_id;
  bindGroup('layoutBtns', 'layout');
  bindGroup('ratioBtns', 'ratio');
  bindGroup('fontBtns', 'font');

  const ps = document.getElementById('portraitSelect');
  PORTRAIT_OPTIONS.forEach(o => {
    const opt = document.createElement('option');
    opt.value = o.path; opt.textContent = o.label;
    if (o.path === state.portrait) opt.selected = true;
    ps.appendChild(opt);
  });
  ps.addEventListener('change', e => { state.portrait = e.target.value; refreshCover(); });

  const bs = document.getElementById('bgSelect');
  BG_OPTIONS.forEach(o => {
    const opt = document.createElement('option');
    opt.value = o.path; opt.textContent = o.label;
    if (o.path === state.bg_primary) opt.selected = true;
    bs.appendChild(opt);
  });
  bs.addEventListener('change', e => { state.bg_primary = e.target.value; refreshCover(); });

  const bindInput = (id, key) => {
    const el = document.getElementById(id);
    el.value = state[key];
    el.addEventListener('input', () => { state[key] = el.value; refreshCover(); });
  };
  bindInput('inBadge', 'badge');
  bindInput('inLine1', 'line1');
  bindInput('inLine2', 'line2');
  bindInput('inSubline', 'subline');

  const inScale = document.getElementById('inScale');
  inScale.addEventListener('input', () => {
    state.portrait_scale = parseFloat(inScale.value);
    document.getElementById('valScale').textContent = state.portrait_scale.toFixed(2) + 'x';
    refreshCover();
  });
  const inOx = document.getElementById('inOx');
  inOx.addEventListener('input', () => {
    state.portrait_offset_x = parseInt(inOx.value, 10);
    document.getElementById('valOx').textContent = state.portrait_offset_x + 'px';
    refreshCover();
  });
  const inSz = document.getElementById('inSafezone');
  inSz.addEventListener('change', () => { state.safezone = inSz.checked; refreshCover(); });
}

function buildCopyCards() {
  const grid = document.getElementById('platformGrid');
  const order = ['bilibili', 'xiaohongshu', 'douyin', 'shipinhao', 'jike'];
  order.forEach(k => {
    const p = BUNDLE.platforms[k];
    if (!p) return;
    const ctype = p.content_type || 'video';
    const hashStr = (p.tags || []).map(t => '#' + t).join(' ');
    const card = document.createElement('div');
    card.className = 'p-card';
    let badgeText = ctype === 'image_text' ? `原生实拍图文 · ${(p.card_paths||[]).length}张 ${p.cover_ratio || '4:3'}` : (ctype === 'text' ? '纯文字动态' : `视频 · 封面 ${p.cover_ratio}`);
    let extras = '';
    if (p.short_title) extras += `<div class="field-box"><div class="field-top"><span class="field-label">短标题（${p.short_title.length}/16字）</span><button class="copy-btn" data-copy="short_title">复制短标题</button></div><div class="field-val">${p.short_title}</div></div>`;
    if (p.category) extras += `<div class="field-box"><div class="field-top"><span class="field-label">推荐分区</span></div><div class="field-val">${p.category}</div></div>`;
    if (p.collection) extras += `<div class="field-box"><div class="field-top"><span class="field-label">推荐合集</span></div><div class="field-val">${p.collection}</div></div>`;
    if (p.recommended_topics && p.recommended_topics.length) extras += `<div class="field-box"><div class="field-top"><span class="field-label">推荐投放圈子</span></div><div class="tag-list">${p.recommended_topics.map(t => `<span class="tag-chip">${t}</span>`).join('')}</div></div>`;
    if (p.pinned_comment) extras += `<div class="field-box"><div class="field-top"><span class="field-label">建议置顶评论</span><button class="copy-btn" data-copy="pin">复制评论</button></div><div class="field-val">${p.pinned_comment}</div></div>`;
    if (p.extended_link_note) extras += `<div class="field-box"><div class="field-top"><span class="field-label">扩展链接建议</span></div><div class="field-val">${p.extended_link_note}</div></div>`;

    const titleBlock = ctype === 'text' ? '' : `
      <div class="field-box">
        <div class="field-top"><span class="field-label">推荐标题（${(p.title||'').length}字）</span><button class="copy-btn" data-copy="title">复制标题</button></div>
        <div class="field-val">${p.title || ''}</div>
      </div>`;
    const tagBlock = (p.tags && p.tags.length) ? `
      <div class="field-box">
        <div class="field-top"><span class="field-label">话题标签（${p.tags.length}个）</span><button class="copy-btn" data-copy="tags">复制全部 #Tag</button></div>
        <div class="tag-list">${p.tags.map(t => `<span class="tag-chip">#${t}</span>`).join('')}</div>
      </div>` : '';

    card.innerHTML = `
      <div class="p-head">
        <div class="p-name">${p.platform_cn || k}</div>
        <span class="ratio-chip">${badgeText}</span>
      </div>
      ${titleBlock}
      <div class="field-box">
        <div class="field-top"><span class="field-label">${ctype === 'text' ? '纯文字正文（可直接发即刻）' : '正文 / 简介'}</span><button class="copy-btn" data-copy="desc">复制正文</button></div>
        <div class="field-val">${p.description || ''}</div>
      </div>
      ${tagBlock}
      ${extras}
    `;
    const tBtn = card.querySelector('[data-copy="title"]');
    if (tBtn) tBtn.addEventListener('click', e => copyText(p.title || '', e.target));
    const stBtn = card.querySelector('[data-copy="short_title"]');
    if (stBtn) stBtn.addEventListener('click', e => copyText(p.short_title || '', e.target));
    card.querySelector('[data-copy="desc"]').addEventListener('click', e => copyText(p.description || '', e.target));
    const tgBtn = card.querySelector('[data-copy="tags"]');
    if (tgBtn) tgBtn.addEventListener('click', e => copyText(hashStr, e.target));
    const pinBtn = card.querySelector('[data-copy="pin"]');
    if (pinBtn) pinBtn.addEventListener('click', e => copyText(p.pinned_comment || '', e.target));
    grid.appendChild(card);
  });
}

function buildGallery() {
  const g = document.getElementById('galleryGrid');
  const items = [
    ['小红书 5 张蓝移原生风图文总览（实拍封面 + 现场证据 + iPhone备忘录）', 'exports/xhs_cards_grid.jpg'],
    ['视频三平台终稿封面对比（16:9 / 3:4 / 6:7）', 'exports/ratio_comparison.jpg'],
    ['B站 4:3 安全区与时长条自检图', 'exports/qa_safezone_16x9.png'],
  ];
  items.forEach(([title, src]) => {
    const d = document.createElement('div');
    d.className = 'gal-card';
    d.innerHTML = `<h3>${title}</h3><img src="${src}" alt="${title}" loading="lazy" />`;
    g.appendChild(d);
  });
}

window.addEventListener('resize', fitIframe);
initControls();
buildCopyCards();
buildGallery();
refreshCover();
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    args = ap.parse_args()

    bundle_path = Path(args.bundle).resolve()
    proj_dir = bundle_path.parent
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))

    # Discover available portrait cutouts & scenes in assets/
    assets = proj_dir / "assets"
    p_labels = {
        "portrait_main.png": "主推：P03 直视镜头（干练坚定）",
        "portrait_alt1.png": "备选1：M71 微歪头（好奇互动感）",
        "portrait_alt2.png": "备选2：M75 招手打招呼（亲切活泼）",
        "portrait_alt3.png": "备选3：P07 讲述反转（情绪张力）",
    }
    b_labels = {
        "scene_stage_r2.jpg": "主推：R2 蓝白灯光摇滚舞台",
        "scene_stage_neon.jpg": "备选1：R2 蓝粉霓虹摇滚舞台",
        "scene_stage_3gpp.jpg": "备选2：3GPP 巨幕紫色舞台",
        "scene_dome.jpg": "备选3：Palace Theatre 金色穹顶人群",
        "scene_crisis_chat.jpg": "备选4：YouTube 报错弹幕（已隐私打码）",
    }
    portraits = [{"path": f"assets/{p.name}", "label": p_labels.get(p.name, p.name)} for p in sorted(assets.glob("portrait_*.png"))]
    bgs = [{"path": f"assets/{p.name}", "label": b_labels.get(p.name, p.name)} for p in sorted(assets.glob("scene_*.jpg"))]

    rel_template = "../../cover_factory/template.html"
    html = (
        HTML_TPL
        .replace("__BUNDLE_JSON__", json.dumps(bundle, ensure_ascii=False))
        .replace("__TEMPLATE_REL__", rel_template)
        .replace("__RENDER_SCRIPT_ABS__", str((HERE / "render_covers.py").resolve()))
        .replace("__BUNDLE_ABS__", str(bundle_path))
        .replace("__PORTRAIT_OPTIONS__", json.dumps(portraits, ensure_ascii=False))
        .replace("__BG_OPTIONS__", json.dumps(bgs, ensure_ascii=False))
    )
    out = proj_dir / "preview_studio.html"
    out.write_text(html, encoding="utf-8")
    print("Built interactive preview studio ->", out)


if __name__ == "__main__":
    main()
