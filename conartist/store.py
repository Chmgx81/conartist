"""Persistent progress on the Sprite's own disk.

SQLite on the Sprite's ext4 filesystem is the memory. It survives sleep,
and it survives the process being restarted, which is the entire reason
this agent lives on a Sprite instead of a request handler.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .corpus import Drill

# Resolved on every call, not at import. Tests and a Sprite both set this, and
# a module-level read would freeze whichever value happened to be there first.
DEFAULT_DB = "data/conartist.db"


def _default_db() -> Path:
    return Path(os.environ.get("CONARTIST_DB", DEFAULT_DB))


SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    name       TEXT PRIMARY KEY,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    profile   TEXT NOT NULL,
    drill_key TEXT NOT NULL,
    category  TEXT NOT NULL,
    level     INTEGER NOT NULL,
    action    TEXT NOT NULL,
    outcome   TEXT NOT NULL,
    score     INTEGER NOT NULL,
    ts        REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS events_profile ON events(profile, ts);
CREATE TABLE IF NOT EXISTS writes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS variants (
    key          TEXT PRIMARY KEY,
    category     TEXT NOT NULL,
    level        INTEGER NOT NULL,
    sender       TEXT NOT NULL,
    body         TEXT NOT NULL,
    flags        TEXT NOT NULL,
    safe_actions TEXT NOT NULL,
    origin       TEXT NOT NULL,
    created_at   REAL NOT NULL,
    reason       TEXT NOT NULL DEFAULT '',
    target_profile TEXT NOT NULL DEFAULT '',
    channel      TEXT NOT NULL DEFAULT 'sms',
    handle       TEXT NOT NULL DEFAULT ''
);
"""

# Columns added after the first deploy. A Sprite that has been running keeps
# its database, so adding a field means adding the column in place rather than
# asking the owner to delete their family's progress.
MIGRATIONS: tuple[tuple[str, str], ...] = (
    ("reason", "TEXT NOT NULL DEFAULT ''"),
    ("target_profile", "TEXT NOT NULL DEFAULT ''"),
    ("channel", "TEXT NOT NULL DEFAULT 'sms'"),
    ("handle", "TEXT NOT NULL DEFAULT ''"),
)


@dataclass
class CategoryStat:
    """One category's record for one person."""

    attempts: int = 0
    correct: int = 0
    streak: int = 0
    last_level: int = 1

    @property
    def misses(self) -> int:
        """How often this category has fooled them."""
        return self.attempts - self.correct


def _migrate(conn: sqlite3.Connection) -> None:
    """Add columns that were introduced after a database was first created."""
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(variants)")}
    for column, definition in MIGRATIONS:
        if column not in existing:
            conn.execute(f"ALTER TABLE variants ADD COLUMN {column} {definition}")
    conn.commit()


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else _default_db()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn


_local = threading.local()


def thread_conn(db_path: Path | str | None = None) -> sqlite3.Connection:
    """One connection per thread.

    The HTTP server is threaded, and sqlite3 connections are not shareable
    across threads. Opening one per thread is cheap and keeps every request
    independent.
    """
    path = Path(db_path) if db_path else _default_db()
    cached = getattr(_local, "conn", None)
    if cached is None or getattr(_local, "path", None) != str(path):
        cached = connect(path)
        _local.conn = cached
        _local.path = str(path)
    return cached


def close_thread_conn() -> None:
    """Release this thread's connection.

    The HTTP server gives every request its own thread, so the cached
    connection would otherwise live until the garbage collector noticed. One
    request, one connection, closed on the way out.
    """
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
    _local.conn = None
    _local.path = None


def ensure_profile(conn: sqlite3.Connection, name: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO profiles(name, created_at) VALUES (?, ?)",
        (name, time.time()),
    )
    conn.commit()


def list_profiles(conn: sqlite3.Connection) -> list[dict[str, object]]:
    rows = conn.execute(
        """
        SELECT p.name,
               COUNT(e.id) AS drills,
               COALESCE(SUM(e.score), 0) AS correct
        FROM profiles p
        LEFT JOIN events e ON e.profile = p.name
        GROUP BY p.name
        ORDER BY p.created_at
        """
    ).fetchall()
    return [dict(r) for r in rows]


def record(
    conn: sqlite3.Connection,
    profile: str,
    drill: Drill,
    action: str,
    outcome: str,
    score: int,
) -> None:
    """Store one answered drill. This is the only write path in the product."""
    conn.execute(
        """INSERT INTO events(profile, drill_key, category, level, action,
                              outcome, score, ts)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            profile,
            drill.key,
            drill.category,
            drill.level,
            action,
            outcome,
            score,
            time.time(),
        ),
    )
    conn.commit()


def category_stats(conn: sqlite3.Connection, profile: str) -> dict[str, CategoryStat]:
    """Per-category attempts, accuracy and current correct streak."""
    rows = conn.execute(
        "SELECT category, level, score FROM events WHERE profile = ? "
        "ORDER BY ts ASC, id ASC",
        (profile,),
    ).fetchall()

    stats: dict[str, CategoryStat] = {}
    for row in rows:
        stat = stats.setdefault(row["category"], CategoryStat())
        stat.attempts += 1
        stat.correct += row["score"]
        stat.streak = stat.streak + 1 if row["score"] else 0
        stat.last_level = row["level"]
    return stats


def answered(
    conn: sqlite3.Connection, profile: str, drill_key: str, action: str
) -> bool:
    """Whether this person has actually given this answer before.

    The coach route spends model credit, so it must not be drivable by someone
    who never played. A recorded event is the proof.
    """
    row = conn.execute(
        "SELECT 1 FROM events WHERE profile = ? AND drill_key = ? AND action = ? "
        "LIMIT 1",
        (profile, drill_key, action),
    ).fetchone()
    return row is not None


def last_drill_key(conn: sqlite3.Connection, profile: str) -> str | None:
    row = conn.execute(
        "SELECT drill_key FROM events WHERE profile = ? "
        "ORDER BY ts DESC, id DESC LIMIT 1",
        (profile,),
    ).fetchone()
    return row["drill_key"] if row else None


def reserve_write(conn: sqlite3.Connection, limit: int, seconds: float) -> bool:
    """Take one write slot if fewer than ``limit`` were taken in ``seconds``.

    One statement, so two requests cannot both read the same count and both
    take the last slot. The row is written before the model is called, so a
    generation the validator rejects still spends the slot it used.
    """
    cursor = conn.execute(
        """INSERT INTO writes (ts)
           SELECT ? WHERE (
               SELECT COUNT(*) FROM writes WHERE ts > ?
           ) < ?""",
        (time.time(), time.time() - seconds, limit),
    )
    conn.commit()
    return cursor.rowcount > 0


def writes_since(conn: sqlite3.Connection, seconds: float) -> int:
    """How many model writes were attempted in the last ``seconds``."""
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM writes WHERE ts > ?",
        (time.time() - seconds,),
    ).fetchone()
    return int(row["n"]) if row else 0


def save_variant(
    conn: sqlite3.Connection, drill: Drill, target_profile: str = ""
) -> bool:
    """Store a model-written drill. False if that exact text already exists."""
    cursor = conn.execute(
        """INSERT OR IGNORE INTO variants
               (key, category, level, sender, body, flags, safe_actions,
                origin, created_at, reason, target_profile, channel, handle)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            drill.key,
            drill.category,
            drill.level,
            drill.sender,
            drill.body,
            json.dumps(list(drill.flags)),
            json.dumps(list(drill.safe_actions)),
            drill.origin,
            time.time(),
            drill.reason,
            target_profile,
            drill.channel,
            drill.handle,
        ),
    )
    conn.commit()
    return cursor.rowcount > 0


def _row_to_drill(row: sqlite3.Row) -> Drill:
    return Drill(
        key=row["key"],
        category=row["category"],
        level=row["level"],
        sender=row["sender"],
        body=row["body"],
        flags=tuple(json.loads(row["flags"])),
        safe_actions=tuple(json.loads(row["safe_actions"])),
        is_scam=True,
        origin=row["origin"],
        channel=row["channel"],
        handle=row["handle"],
        reason=row["reason"],
    )


def load_variants(conn: sqlite3.Connection, category: str | None = None) -> list[Drill]:
    """The shared shelf of generated drills, oldest first.

    A drill written for one person is not on the shelf: serving it to someone
    else would show them a message that says it was written for another
    learner. Those are reached through ``pending_target`` instead.
    """
    sql = "SELECT * FROM variants WHERE target_profile = ''"
    params: tuple[object, ...] = ()
    if category is not None:
        sql += " AND category = ?"
        params = (category,)
    rows = conn.execute(sql + " ORDER BY created_at", params).fetchall()
    return [_row_to_drill(row) for row in rows]


def load_variant(conn: sqlite3.Connection, key: str) -> Drill | None:
    row = conn.execute("SELECT * FROM variants WHERE key = ?", (key,)).fetchone()
    return _row_to_drill(row) if row else None


def pending_target(conn: sqlite3.Connection, profile: str) -> Drill | None:
    """A drill written for this person that they have not answered yet.

    Newest first: if the agent wrote twice, the last one is the one it wants
    to show. A drill that has already been answered is never returned, so a
    targeted message appears exactly once.
    """
    row = conn.execute(
        """SELECT * FROM variants
           WHERE target_profile = ?
             AND key NOT IN (SELECT drill_key FROM events WHERE profile = ?)
           ORDER BY created_at DESC LIMIT 1""",
        (profile, profile),
    ).fetchone()
    return _row_to_drill(row) if row else None


def variant_count(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) AS n FROM variants").fetchone()["n"])


def last_generated_at(conn: sqlite3.Connection) -> float | None:
    row = conn.execute("SELECT MAX(created_at) AS newest FROM variants").fetchone()
    return float(row["newest"]) if row and row["newest"] is not None else None


def summary(conn: sqlite3.Connection, profile: str) -> dict[str, object]:
    """The scoreboard the browser renders, and the numbers the demo quotes."""
    row = conn.execute(
        """SELECT COUNT(*) AS drills,
                  COALESCE(SUM(score), 0) AS correct,
                  COALESCE(SUM(CASE WHEN outcome = 'harmful' THEN 1 ELSE 0 END), 0)
                      AS harmful
           FROM events WHERE profile = ?""",
        (profile,),
    ).fetchone()
    stats = category_stats(conn, profile)
    weakest = sorted(
        (
            {"category": category, **asdict(stat)}
            for category, stat in stats.items()
            if stat.attempts >= 1
        ),
        key=lambda entry: (
            float(entry["correct"]) / float(entry["attempts"]),
            -int(entry["attempts"]),
        ),
    )[:3]
    drills = int(row["drills"])
    streak = 0
    for (score,) in conn.execute(
        "SELECT score FROM events WHERE profile = ? ORDER BY ts DESC, id DESC",
        (profile,),
    ):
        if not score:
            break
        streak += 1

    return {
        "profile": profile,
        "drills": drills,
        "correct": int(row["correct"]),
        "harmful": int(row["harmful"]),
        "streak": streak,
        "accuracy": (int(row["correct"]) / drills) if drills else None,
        "weakest": weakest,
        "categories": {category: asdict(stat) for category, stat in stats.items()},
    }
