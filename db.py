"""
SQLite storage for hosted brand pages (privacy policy, SMS terms, contact form).

Document content is versioned: every saved change creates an immutable row in
document_versions, and each form submission records the version and the exact
consent text the visitor saw. That is the evidence trail if consent is ever
questioned, so versions are never edited or deleted.
"""

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator, Optional

DATABASE_PATH = os.getenv("DATABASE_PATH", "data/tendlc.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS brands (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    legal_name TEXT NOT NULL,
    published INTEGER NOT NULL DEFAULT 0,
    current_version_id INTEGER REFERENCES document_versions(id),
    published_version_id INTEGER REFERENCES document_versions(id),
    attested_by TEXT,
    attested_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER NOT NULL REFERENCES brands(id),
    version INTEGER NOT NULL,
    data TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (brand_id, version)
);

CREATE TABLE IF NOT EXISTS form_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER NOT NULL REFERENCES brands(id),
    document_version_id INTEGER NOT NULL REFERENCES document_versions(id),
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT,
    phone TEXT,
    message TEXT,
    consents TEXT NOT NULL,
    ip_address TEXT,
    user_agent TEXT,
    page_url TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_submissions_brand ON form_submissions(brand_id, created_at);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    directory = os.path.dirname(DATABASE_PATH)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60].strip("-") or "brand"


def _unique_slug(conn: sqlite3.Connection, base: str) -> str:
    slug, n = base, 2
    while conn.execute("SELECT 1 FROM brands WHERE slug = ?", (slug,)).fetchone():
        slug, n = f"{base}-{n}", n + 1
    return slug


def _brand_dict(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
    return dict(row) if row else None


def _version_dict(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
    if not row:
        return None
    version = dict(row)
    version["data"] = json.loads(version["data"])
    return version


def list_brands() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT b.*, (SELECT COUNT(*) FROM form_submissions s WHERE s.brand_id = b.id)
                AS submission_count
            FROM brands b ORDER BY b.updated_at DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def get_brand(brand_id: int) -> Optional[dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM brands WHERE id = ?", (brand_id,)).fetchone()
    return _brand_dict(row)


def get_brand_by_slug(slug: str) -> Optional[dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM brands WHERE slug = ?", (slug,)).fetchone()
    return _brand_dict(row)


def find_brand_by_legal_name(legal_name: str) -> Optional[dict[str, Any]]:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM brands WHERE lower(legal_name) = lower(?)",
            (legal_name.strip(),),
        ).fetchone()
    return _brand_dict(row)


def get_version(version_id: int) -> Optional[dict[str, Any]]:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM document_versions WHERE id = ?", (version_id,)
        ).fetchone()
    return _version_dict(row)


def get_brand_version(brand_id: int, version: int) -> Optional[dict[str, Any]]:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM document_versions WHERE brand_id = ? AND version = ?",
            (brand_id, version),
        ).fetchone()
    return _version_dict(row)


def list_versions(brand_id: int) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM document_versions WHERE brand_id = ? ORDER BY version DESC",
            (brand_id,),
        ).fetchall()
    return [v for v in (_version_dict(r) for r in rows) if v]


def save_brand(brand_id: Optional[int], data: dict[str, Any]) -> int:
    """
    Create a brand, or add a new document version to an existing one.

    A new version is only created when the data actually changed. Saving does
    not change what is published: publish_brand() does that.
    """
    stamp = now_iso()
    payload = json.dumps(data, sort_keys=True)
    with connect() as conn:
        if brand_id is None:
            slug = _unique_slug(conn, slugify(data.get("dba_name") or data["legal_name"]))
            cur = conn.execute(
                "INSERT INTO brands (slug, legal_name, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (slug, data["legal_name"], stamp, stamp),
            )
            brand_id = int(cur.lastrowid or 0)
            current = None
        else:
            row = conn.execute(
                "SELECT current_version_id FROM brands WHERE id = ?", (brand_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"Brand {brand_id} not found")
            current = conn.execute(
                "SELECT data FROM document_versions WHERE id = ?",
                (row["current_version_id"],),
            ).fetchone()

        if current is not None and current["data"] == payload:
            return brand_id

        next_version = conn.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM document_versions WHERE brand_id = ?",
            (brand_id,),
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO document_versions (brand_id, version, data, created_at) VALUES (?, ?, ?, ?)",
            (brand_id, next_version, payload, stamp),
        )
        conn.execute(
            "UPDATE brands SET current_version_id = ?, legal_name = ?, updated_at = ? WHERE id = ?",
            (cur.lastrowid, data["legal_name"], stamp, brand_id),
        )
    return brand_id


def publish_brand(brand_id: int, attested_by: str) -> None:
    """Publish the brand's current version and record who attested to it."""
    stamp = now_iso()
    with connect() as conn:
        conn.execute(
            """
            UPDATE brands SET published = 1, published_version_id = current_version_id,
                attested_by = ?, attested_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (attested_by, stamp, stamp, brand_id),
        )


def unpublish_brand(brand_id: int) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE brands SET published = 0, updated_at = ? WHERE id = ?",
            (now_iso(), brand_id),
        )


def add_submission(
    brand_id: int,
    document_version_id: int,
    first_name: str,
    last_name: str,
    email: str,
    phone: str,
    message: str,
    consents: list[dict[str, Any]],
    ip_address: str,
    user_agent: str,
    page_url: str,
) -> int:
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO form_submissions (brand_id, document_version_id, first_name, last_name,
                email, phone, message, consents, ip_address, user_agent, page_url, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                brand_id,
                document_version_id,
                first_name,
                last_name,
                email,
                phone,
                message,
                json.dumps(consents),
                ip_address,
                user_agent,
                page_url,
                now_iso(),
            ),
        )
        return int(cur.lastrowid or 0)


def list_submissions(brand_id: int, limit: Optional[int] = None) -> list[dict[str, Any]]:
    query = """
        SELECT s.*, v.version AS document_version
        FROM form_submissions s JOIN document_versions v ON v.id = s.document_version_id
        WHERE s.brand_id = ? ORDER BY s.created_at DESC, s.id DESC
    """
    params: tuple[Any, ...] = (brand_id,)
    if limit:
        query += " LIMIT ?"
        params = (brand_id, limit)
    with connect() as conn:
        rows = conn.execute(query, params).fetchall()
    submissions = []
    for row in rows:
        submission = dict(row)
        submission["consents"] = json.loads(submission["consents"])
        submissions.append(submission)
    return submissions
