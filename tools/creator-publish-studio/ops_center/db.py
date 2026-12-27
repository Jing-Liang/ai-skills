#!/usr/bin/env python3
"""
Phase 3 Local SQLite Store for Creator Publish Studio Ops Center.
Stores cross-platform works, historical metric snapshots, unified comments,
sync run logs, and notification/schedule settings strictly on local disk.
"""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "ops_data.db"


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_conn(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS works (
                platform TEXT NOT NULL,
                work_id TEXT NOT NULL,
                title TEXT DEFAULT '',
                url TEXT DEFAULT '',
                cover_url TEXT DEFAULT '',
                publish_time TEXT DEFAULT '',
                views INTEGER DEFAULT 0,
                likes INTEGER DEFAULT 0,
                comments_count INTEGER DEFAULT 0,
                collects INTEGER DEFAULT 0,
                shares INTEGER DEFAULT 0,
                prev_views INTEGER DEFAULT 0,
                prev_likes INTEGER DEFAULT 0,
                prev_collects INTEGER DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (platform, work_id)
            );

            CREATE TABLE IF NOT EXISTS work_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT NOT NULL,
                work_id TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                views INTEGER DEFAULT 0,
                likes INTEGER DEFAULT 0,
                comments_count INTEGER DEFAULT 0,
                collects INTEGER DEFAULT 0,
                shares INTEGER DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_snap_work ON work_snapshots(platform, work_id, captured_at);

            CREATE TABLE IF NOT EXISTS comments (
                platform TEXT NOT NULL,
                comment_id TEXT NOT NULL,
                work_id TEXT DEFAULT '',
                work_title TEXT DEFAULT '',
                author TEXT DEFAULT '',
                content TEXT DEFAULT '',
                comment_time TEXT DEFAULT '',
                likes INTEGER DEFAULT 0,
                reply_url TEXT DEFAULT '',
                status TEXT DEFAULT 'unread',
                first_seen_at TEXT NOT NULL,
                notified INTEGER DEFAULT 0,
                PRIMARY KEY (platform, comment_id)
            );
            CREATE INDEX IF NOT EXISTS idx_comments_status ON comments(status, first_seen_at);

            CREATE TABLE IF NOT EXISTS sync_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                finished_at TEXT DEFAULT '',
                platforms TEXT DEFAULT '',
                status TEXT DEFAULT 'running',
                summary_json TEXT DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT DEFAULT ''
            );
            """
        )
        import secrets as _sec
        defaults = {
            "wecom_webhook": "",
            "bark_url": "",
            "auto_sync_enabled": "0",
            "auto_sync_times": "09:30,21:30",
            "notify_on_new_comments": "1",
            "notify_daily_summary": "1",
            "mobile_pin": "2026",
            "auth_secret": _sec.token_hex(24),
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, v))
        conn.commit()


def get_settings(db_path: Path = DB_PATH) -> dict[str, str]:
    init_db(db_path)
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows}


def update_settings(updates: dict[str, Any], db_path: Path = DB_PATH) -> dict[str, str]:
    init_db(db_path)
    with get_conn(db_path) as conn:
        for k, v in updates.items():
            if isinstance(v, bool):
                sv = "1" if v else "0"
            else:
                sv = str(v if v is not None else "")
            conn.execute(
                "INSERT INTO settings(key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (k, sv),
            )
        conn.commit()
    return get_settings(db_path)


def upsert_works(platform: str, items: list[dict[str, Any]], db_path: Path = DB_PATH) -> int:
    init_db(db_path)
    ts = now_iso()
    count = 0
    with get_conn(db_path) as conn:
        for it in items:
            wid = str(it.get("work_id") or "").strip()
            if not wid:
                continue
            views = int(it.get("views") or 0)
            likes = int(it.get("likes") or 0)
            comments_cnt = int(it.get("comments_count") or 0)
            collects = int(it.get("collects") or 0)
            shares = int(it.get("shares") or 0)

            old = conn.execute(
                "SELECT views, likes, collects FROM works WHERE platform=? AND work_id=?",
                (platform, wid),
            ).fetchone()
            prev_v = old["views"] if old else views
            prev_l = old["likes"] if old else likes
            prev_c = old["collects"] if old else collects

            conn.execute(
                """
                INSERT INTO works (
                    platform, work_id, title, url, cover_url, publish_time,
                    views, likes, comments_count, collects, shares,
                    prev_views, prev_likes, prev_collects, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(platform, work_id) DO UPDATE SET
                    title = CASE WHEN excluded.title != '' THEN excluded.title ELSE works.title END,
                    url = CASE WHEN excluded.url != '' THEN excluded.url ELSE works.url END,
                    cover_url = CASE WHEN excluded.cover_url != '' THEN excluded.cover_url ELSE works.cover_url END,
                    publish_time = CASE WHEN excluded.publish_time != '' THEN excluded.publish_time ELSE works.publish_time END,
                    prev_views = works.views,
                    prev_likes = works.likes,
                    prev_collects = works.collects,
                    views = excluded.views,
                    likes = excluded.likes,
                    comments_count = excluded.comments_count,
                    collects = excluded.collects,
                    shares = excluded.shares,
                    updated_at = excluded.updated_at
                """,
                (
                    platform,
                    wid,
                    str(it.get("title") or "")[:200],
                    str(it.get("url") or ""),
                    str(it.get("cover_url") or ""),
                    str(it.get("publish_time") or ""),
                    views,
                    likes,
                    comments_cnt,
                    collects,
                    shares,
                    prev_v,
                    prev_l,
                    prev_c,
                    ts,
                ),
            )
            conn.execute(
                """
                INSERT INTO work_snapshots (platform, work_id, captured_at, views, likes, comments_count, collects, shares)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (platform, wid, ts, views, likes, comments_cnt, collects, shares),
            )
            count += 1
        conn.commit()
    return count


SELF_AUTHORS = {"蓝移", "蓝移Cosmos", "蓝的移", "Blueshift_Jing"}


def upsert_comments(platform: str, items: list[dict[str, Any]], db_path: Path = DB_PATH) -> tuple[int, list[dict[str, Any]]]:
    """Upsert comments and return (total_processed, list_of_newly_discovered_comments)."""
    init_db(db_path)
    ts = now_iso()
    total = 0
    newly_added: list[dict[str, Any]] = []
    with get_conn(db_path) as conn:
        for it in items:
            cid = str(it.get("comment_id") or "").strip()
            if not cid:
                continue
            author = str(it.get("author") or "用户").strip()[:60]
            is_self = author in SELF_AUTHORS
            exists = conn.execute(
                "SELECT 1 FROM comments WHERE platform=? AND comment_id=?",
                (platform, cid),
            ).fetchone()
            row_data = {
                "platform": platform,
                "comment_id": cid,
                "work_id": str(it.get("work_id") or ""),
                "work_title": str(it.get("work_title") or "")[:120],
                "author": author,
                "content": str(it.get("content") or "")[:500],
                "comment_time": str(it.get("comment_time") or ""),
                "likes": int(it.get("likes") or 0),
                "reply_url": str(it.get("reply_url") or ""),
            }
            if not exists:
                init_status = "replied" if is_self else "unread"
                init_notified = 1 if is_self else 0
                conn.execute(
                    """
                    INSERT INTO comments (
                        platform, comment_id, work_id, work_title, author, content,
                        comment_time, likes, reply_url, status, first_seen_at, notified
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row_data["platform"],
                        row_data["comment_id"],
                        row_data["work_id"],
                        row_data["work_title"],
                        row_data["author"],
                        row_data["content"],
                        row_data["comment_time"],
                        row_data["likes"],
                        row_data["reply_url"],
                        init_status,
                        ts,
                        init_notified,
                    ),
                )
                if not is_self:
                    newly_added.append(row_data)
            else:
                conn.execute(
                    """
                    UPDATE comments SET
                        likes = ?,
                        work_title = CASE WHEN ? != '' THEN ? ELSE work_title END,
                        reply_url = CASE WHEN ? != '' THEN ? ELSE reply_url END
                    WHERE platform=? AND comment_id=?
                    """,
                    (
                        row_data["likes"],
                        row_data["work_title"],
                        row_data["work_title"],
                        row_data["reply_url"],
                        row_data["reply_url"],
                        platform,
                        cid,
                    ),
                )
            total += 1
        conn.commit()
    return total, newly_added


def mark_comment_status(platform: str, comment_id: str, status: str, db_path: Path = DB_PATH) -> None:
    if status not in ("unread", "replied", "ignored"):
        raise ValueError("Invalid status")
    init_db(db_path)
    with get_conn(db_path) as conn:
        conn.execute(
            "UPDATE comments SET status=? WHERE platform=? AND comment_id=?",
            (status, platform, comment_id),
        )
        conn.commit()


def mark_all_comments_read(platform: str = "all", db_path: Path = DB_PATH) -> int:
    if platform not in ("all", "bilibili", "douyin", "shipinhao", "xiaohongshu"):
        raise ValueError("Invalid platform")
    init_db(db_path)
    with get_conn(db_path) as conn:
        if platform == "all":
            cur = conn.execute("UPDATE comments SET status='replied' WHERE status='unread'")
        else:
            cur = conn.execute(
                "UPDATE comments SET status='replied' WHERE status='unread' AND platform=?",
                (platform,),
            )
        conn.commit()
        return int(cur.rowcount or 0)


def mark_comments_notified(pairs: list[tuple[str, str]], db_path: Path = DB_PATH) -> None:
    if not pairs:
        return
    init_db(db_path)
    with get_conn(db_path) as conn:
        conn.executemany(
            "UPDATE comments SET notified=1 WHERE platform=? AND comment_id=?",
            pairs,
        )
        conn.commit()


def record_sync_run(platforms: list[str], status: str, summary: dict[str, Any], started_at: str, db_path: Path = DB_PATH) -> None:
    init_db(db_path)
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO sync_runs(started_at, finished_at, platforms, status, summary_json) VALUES (?, ?, ?, ?, ?)",
            (started_at, now_iso(), ",".join(platforms), status, json.dumps(summary, ensure_ascii=False)),
        )
        conn.commit()


def get_dashboard_data(db_path: Path = DB_PATH) -> dict[str, Any]:
    init_db(db_path)
    with get_conn(db_path) as conn:
        works = [dict(r) for r in conn.execute(
            "SELECT * FROM works ORDER BY publish_time DESC, updated_at DESC LIMIT 200"
        ).fetchall()]
        comments = [dict(r) for r in conn.execute(
            "SELECT * FROM comments ORDER BY CASE status WHEN 'unread' THEN 0 ELSE 1 END, comment_time DESC, first_seen_at DESC LIMIT 200"
        ).fetchall()]
        last_run = conn.execute(
            "SELECT * FROM sync_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()

    totals = {
        "works_count": len(works),
        "views": sum(w["views"] for w in works),
        "likes": sum(w["likes"] for w in works),
        "collects": sum(w["collects"] for w in works),
        "comments_total": sum(w["comments_count"] for w in works),
        "unread_comments": sum(1 for c in comments if c["status"] == "unread"),
    }
    by_platform: dict[str, dict[str, int]] = {}
    for w in works:
        pk = w["platform"]
        slot = by_platform.setdefault(pk, {"works": 0, "views": 0, "likes": 0, "collects": 0, "comments": 0})
        slot["works"] += 1
        slot["views"] += w["views"]
        slot["likes"] += w["likes"]
        slot["collects"] += w["collects"]
        slot["comments"] += w["comments_count"]

    return {
        "totals": totals,
        "by_platform": by_platform,
        "works": works,
        "comments": comments,
        "last_sync": dict(last_run) if last_run else None,
        "settings": get_settings(db_path),
    }
