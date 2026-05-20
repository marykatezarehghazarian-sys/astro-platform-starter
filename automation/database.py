import sqlite3
import json
from datetime import datetime
from pathlib import Path
from config import DB_PATH


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS videos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            topic           TEXT NOT NULL,
            title           TEXT,
            description     TEXT,
            tags            TEXT,          -- JSON array
            script          TEXT,
            script_path     TEXT,
            audio_path      TEXT,
            footage_paths   TEXT,          -- JSON array
            video_path      TEXT,
            thumbnail_path  TEXT,
            youtube_id      TEXT,
            youtube_url     TEXT,
            status          TEXT DEFAULT 'pending',
            -- pending | scripted | produced | scheduled | published | failed
            scheduled_at    TEXT,
            published_at    TEXT,
            created_at      TEXT DEFAULT (datetime('now')),
            updated_at      TEXT DEFAULT (datetime('now')),
            views           INTEGER DEFAULT 0,
            watch_time_mins REAL DEFAULT 0,
            ctr             REAL DEFAULT 0,
            revenue_usd     REAL DEFAULT 0,
            thumbnail_concept TEXT,
            affiliate_links TEXT           -- JSON object
        );

        CREATE TABLE IF NOT EXISTS analytics_snapshots (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id    INTEGER REFERENCES videos(id),
            snapshot_at TEXT DEFAULT (datetime('now')),
            views       INTEGER,
            watch_time  REAL,
            likes       INTEGER,
            comments    INTEGER,
            ctr         REAL,
            revenue_usd REAL
        );

        CREATE TABLE IF NOT EXISTS affiliate_clicks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id    INTEGER REFERENCES videos(id),
            affiliate   TEXT,
            clicks      INTEGER DEFAULT 0,
            conversions INTEGER DEFAULT 0,
            revenue_usd REAL DEFAULT 0,
            recorded_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS ab_tests (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id     INTEGER REFERENCES videos(id),
            variant      TEXT,   -- 'A' or 'B'
            title        TEXT,
            thumbnail_url TEXT,
            impressions  INTEGER DEFAULT 0,
            clicks       INTEGER DEFAULT 0,
            ctr          REAL DEFAULT 0,
            winner       INTEGER DEFAULT 0,
            created_at   TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS community_posts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            content     TEXT,
            post_type   TEXT,   -- 'poll' | 'text' | 'video_promo'
            video_id    INTEGER REFERENCES videos(id),
            posted_at   TEXT,
            status      TEXT DEFAULT 'draft'
        );
        """)


def upsert_video(data: dict) -> int:
    cols = ", ".join(data.keys())
    placeholders = ", ".join(["?"] * len(data))
    vals = list(data.values())
    with get_conn() as conn:
        cur = conn.execute(
            f"INSERT INTO videos ({cols}) VALUES ({placeholders})", vals
        )
        return cur.lastrowid


def update_video(video_id: int, data: dict):
    data["updated_at"] = datetime.utcnow().isoformat()
    sets = ", ".join([f"{k} = ?" for k in data])
    vals = list(data.values()) + [video_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE videos SET {sets} WHERE id = ?", vals)


def get_video(video_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        return dict(row) if row else None


def list_videos(status: str | None = None, limit: int = 50) -> list[dict]:
    with get_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM videos WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM videos ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]


def save_analytics_snapshot(video_id: int, data: dict):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO analytics_snapshots
               (video_id, views, watch_time, likes, comments, ctr, revenue_usd)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                video_id,
                data.get("views", 0),
                data.get("watch_time", 0),
                data.get("likes", 0),
                data.get("comments", 0),
                data.get("ctr", 0),
                data.get("revenue_usd", 0),
            ),
        )


def get_revenue_summary() -> dict:
    with get_conn() as conn:
        row = conn.execute(
            """SELECT
               COUNT(*) as total_videos,
               SUM(views) as total_views,
               SUM(revenue_usd) as total_revenue,
               AVG(ctr) as avg_ctr,
               AVG(watch_time_mins) as avg_watch_time
               FROM videos WHERE status = 'published'"""
        ).fetchone()
        aff = conn.execute(
            "SELECT affiliate, SUM(revenue_usd) as rev FROM affiliate_clicks GROUP BY affiliate"
        ).fetchall()
        return {
            "channel": dict(row) if row else {},
            "affiliates": {r["affiliate"]: r["rev"] for r in aff},
        }


init_db()
