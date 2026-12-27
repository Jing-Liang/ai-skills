#!/usr/bin/env python3
"""
Scaffold a new project's publish_bundle.json (and optionally extract plain text
+ timeline milestones from a Jianying draft_info.json) for creator-publish-studio.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path


def extract_subtitles_from_draft(draft_json: Path) -> list[tuple[str, str]]:
    d = json.loads(draft_json.read_text(encoding="utf-8"))
    tmap = {}
    for m in d.get("materials", {}).get("texts", []):
        try:
            tmap[m["id"]] = json.loads(m["content"]).get("text", "")
        except Exception:
            pass
    rows = []
    for tr in d.get("tracks", []):
        if tr.get("type") == "text" and ("中文" in tr.get("name", "") or "字幕" in tr.get("name", "")):
            for seg in tr.get("segments", []):
                st = seg["target_timerange"]["start"] / 1e6
                txt = tmap.get(seg["material_id"], "").strip()
                if txt:
                    rows.append((f"{int(st//60):02d}:{st%60:04.1f}", txt))
            if rows:
                break
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project-dir", required=True)
    ap.add_argument("--project-id", required=True)
    ap.add_argument("--draft-json", help="Optional plaintext Jianying draft_info.json to dump transcript")
    args = ap.parse_args()

    pdir = Path(args.project_dir)
    for sub in ("candidates", "assets", "exports"):
        (pdir / sub).mkdir(parents=True, exist_ok=True)

    if args.draft_json:
        subs = extract_subtitles_from_draft(Path(args.draft_json))
        txt_path = pdir / "transcript_from_draft.txt"
        txt_path.write_text("\n".join(f"[{t}] {s}" for t, s in subs), encoding="utf-8")
        print(f"Dumped {len(subs)} subtitle cues -> {txt_path}")

    bundle_path = pdir / "publish_bundle.json"
    if not bundle_path.exists():
        template = {
            "project_id": args.project_id,
            "video_title_internal": args.project_id,
            "video_path": "",
            "duration_str": "",
            "cover": {
                "default_layout": "split-stage",
                "font_style": "heavy",
                "theme": "blue-white",
                "badge": "跨国多机位实战",
                "badge_accent": "live",
                "headline_line1": "主标题第一行",
                "headline_line2": "主标题第二行",
                "subline": "一句话补充看点",
                "portrait_cutout": "assets/portrait_main.png",
                "bg_primary": "assets/scene_primary.jpg",
                "bg_secondary": "assets/scene_secondary.jpg",
                "portrait_scale": 1.0,
                "portrait_offset_x": 0,
                "portrait_offset_y": 0,
            },
            "platforms": {
                "bilibili": {"title": "", "description": "", "tags": [], "category": "生活·日常", "pinned_comment": "", "cover_ratio": "16:9", "cover_path": "exports/cover_bilibili_16x9.png"},
                "xiaohongshu": {"title": "", "description": "", "tags": [], "cover_ratio": "3:4", "cover_path": "exports/cover_xhs_douyin_3x4.png"},
                "douyin": {"title": "", "description": "", "tags": [], "collection": "", "cover_ratio": "3:4", "cover_horizontal_path": "exports/cover_bilibili_16x9.png", "cover_path": "exports/cover_xhs_douyin_3x4.png"},
                "shipinhao": {"title": "", "description": "", "tags": [], "extended_link_note": "", "cover_ratio": "6:7", "cover_path": "exports/cover_shipinhao_6x7.png"},
            },
            "published_urls": {"bilibili": "", "xiaohongshu": "", "douyin": "", "shipinhao": ""},
        }
        bundle_path.write_text(json.dumps(template, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Created template -> {bundle_path}")


if __name__ == "__main__":
    main()
