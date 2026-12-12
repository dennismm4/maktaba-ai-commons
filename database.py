"""SQLite-backed document approvals and full-text search for Maktaba Prototype 01.

Important: FTS is a derived index, not an authorization boundary. The search
query ALSO checks the authoritative documents.status value for each result.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(str(path), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=10000")
    return db


def initialize(db_path: str | Path) -> None:
    with connect(db_path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            creator TEXT NOT NULL,
            license TEXT NOT NULL,
            source_url TEXT NOT NULL DEFAULT '',
            body TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft'
                CHECK(status IN ('draft','approved','withdrawn')),
            created_at TEXT NOT NULL,
            changed_at TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS passages_fts USING fts5(title, body);
        CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY(document_id) REFERENCES documents(id)
        );
        """)


def add_document(db_path: str | Path, *, title: str, body: str,
                 creator: str, license: str, source_url: str = "") -> int:
    values = [title, body, creator, license]
    if any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError("Title, text, creator, and licence must not be blank")
    if len(body) > 100_000:
        raise ValueError("Document text is limited to 100,000 characters in this demo")
    if len(title) > 300 or len(creator) > 300 or len(license) > 150 or len(source_url) > 1000:
        raise ValueError("Metadata too long")
    if source_url and not source_url.startswith(("https://", "http://")):
        raise ValueError("Source URL must start with https:// or http://")
    ts = now_utc()
    with connect(db_path) as db:
        row = db.execute("""INSERT INTO documents
            (title, creator, license, source_url, body, status, created_at, changed_at)
            VALUES (?, ?, ?, ?, ?, 'draft', ?, ?)""",
            (title.strip(), creator.strip(), license.strip(), source_url.strip(), body.strip(), ts, ts))
        document_id = int(row.lastrowid)
        db.execute("INSERT INTO audit_events (document_id, action, occurred_at) VALUES (?, 'created_draft', ?)",
                   (document_id, ts))
        return document_id


def set_status(db_path: str | Path, document_id: int, status: str) -> bool:
    if status not in ('approved', 'withdrawn'):
        raise ValueError("Invalid status")
    ts = now_utc()
    with connect(db_path) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT id,title,body,status FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            return False
        # Delete from the derived index on withdrawal; keep authoritative status check in search.
        db.execute("DELETE FROM passages_fts WHERE rowid=?", (document_id,))
        if status == 'approved':
            db.execute("INSERT INTO passages_fts(rowid,title,body) VALUES (?,?,?)",
                       (document_id, row['title'], row['body']))
        db.execute("UPDATE documents SET status=?, changed_at=? WHERE id=?", (status, ts, document_id))
        db.execute("INSERT INTO audit_events (document_id, action, occurred_at) VALUES (?,?,?)",
                   (document_id, status, ts))
        return True


def documents(db_path: str | Path) -> list[dict]:
    with connect(db_path) as db:
        rows = db.execute("""SELECT id,title,creator,license,source_url,status,created_at,changed_at
                             FROM documents ORDER BY id""").fetchall()
        return [dict(r) for r in rows]


def audit_events(db_path: str | Path) -> list[dict]:
    with connect(db_path) as db:
        rows = db.execute("SELECT document_id,action,occurred_at FROM audit_events ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def search(db_path: str | Path, query: str, limit: int = 10) -> list[dict]:
    if not isinstance(query, str) or len(query) > 300:
        raise ValueError("Search must be text under 300 characters")
    # Quote each user word for FTS5 so supplied syntax/operators do not break the query.
    words = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
    if not words:
        return []
    match_expr = ' '.join('"' + w.replace('"', '""') + '"' for w in words[:12])
    limit = min(max(int(limit), 1), 25)
    with connect(db_path) as db:
        rows = db.execute("""
            SELECT d.id,d.title,d.creator,d.license,d.source_url,d.body
            FROM passages_fts AS p
            JOIN documents AS d ON d.id=p.rowid
            WHERE passages_fts MATCH ? AND d.status='approved'
            ORDER BY bm25(passages_fts) LIMIT ?
        """, (match_expr, limit)).fetchall()
        return [{**dict(r), 'excerpt': excerpt(r['body'], words)} for r in rows]


def excerpt(body: str, words: list[str], context: int = 115) -> str:
    lowered = body.casefold()
    starts = [lowered.find(word.casefold()) for word in words]
    starts = [s for s in starts if s >= 0]
    pivot = min(starts) if starts else 0
    start = max(0, pivot - context)
    end = min(len(body), pivot + 2 * context)
    return ('…' if start else '') + body[start:end] + ('…' if end < len(body) else '')


def raw_index_contains(db_path: str | Path, document_id: int) -> bool:
    """Test-only inspection of derived index rows."""
    with connect(db_path) as db:
        return db.execute("SELECT 1 FROM passages_fts WHERE rowid=?", (document_id,)).fetchone() is not None
