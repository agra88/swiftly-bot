"""
SQLite database service.
Tables:
  clients     — one row per client engagement
  documents   — one row per deliverable file
  access_log  — every download event
"""

import aiosqlite
import hashlib
from datetime import datetime
from config import DATABASE_PATH


CREATE_CLIENTS = """
CREATE TABLE IF NOT EXISTS clients (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    code_hash       TEXT NOT NULL UNIQUE,
    drive_folder_id TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    created_by      INTEGER,
    active          INTEGER NOT NULL DEFAULT 1,
    telegram_ids    TEXT DEFAULT ''
);
"""

CREATE_DOCUMENTS = """
CREATE TABLE IF NOT EXISTS documents (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id       INTEGER NOT NULL REFERENCES clients(id),
    doc_id          TEXT NOT NULL,
    title           TEXT NOT NULL,
    phase           INTEGER NOT NULL DEFAULT 1,
    drive_file_id   TEXT NOT NULL,
    filename        TEXT NOT NULL,
    released        INTEGER NOT NULL DEFAULT 0,
    released_at     TEXT,
    released_by     INTEGER,
    notified        INTEGER NOT NULL DEFAULT 0,
    UNIQUE(client_id, doc_id)
);
"""

CREATE_ACCESS_LOG = """
CREATE TABLE IF NOT EXISTS access_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id     INTEGER NOT NULL,
    telegram_id   INTEGER NOT NULL,
    doc_id        TEXT NOT NULL,
    downloaded_at TEXT NOT NULL
);
"""


async def init_db():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(CREATE_CLIENTS)
        await db.execute(CREATE_DOCUMENTS)
        await db.execute(CREATE_ACCESS_LOG)
        await db.commit()


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode()).hexdigest()


# ── Clients ──────────────────────────────────────────────────────────────────

async def add_client(name: str, code: str, drive_folder_id: str, created_by: int) -> int:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            """INSERT INTO clients (name, code_hash, drive_folder_id, created_at, created_by)
               VALUES (?, ?, ?, ?, ?)""",
            (name, _hash_code(code), drive_folder_id,
             datetime.utcnow().isoformat(), created_by)
        )
        await db.commit()
        return cursor.lastrowid


async def get_client_by_code(code: str):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM clients WHERE code_hash = ? AND active = 1",
            (_hash_code(code),)
        ) as c:
            row = await c.fetchone()
            return dict(row) if row else None


async def get_client_by_id(client_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM clients WHERE id = ?", (client_id,)
        ) as c:
            row = await c.fetchone()
            return dict(row) if row else None


async def list_clients():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM clients WHERE active = 1 ORDER BY name"
        ) as c:
            rows = await c.fetchall()
            return [dict(r) for r in rows]


async def deactivate_client(client_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("UPDATE clients SET active = 0 WHERE id = ?", (client_id,))
        await db.commit()


async def link_telegram_to_client(client_id: int, telegram_id: int):
    client = await get_client_by_id(client_id)
    if not client:
        return
    existing = client.get("telegram_ids") or ""
    ids = set(x for x in existing.split(",") if x)
    ids.add(str(telegram_id))
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE clients SET telegram_ids = ? WHERE id = ?",
            (",".join(ids), client_id)
        )
        await db.commit()


# ── Documents ────────────────────────────────────────────────────────────────

async def add_document(client_id, doc_id, title, phase, drive_file_id,
                        filename, released=False, released_by=None) -> int:
    released_at = datetime.utcnow().isoformat() if released else None
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            """INSERT OR REPLACE INTO documents
               (client_id, doc_id, title, phase, drive_file_id, filename,
                released, released_at, released_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (client_id, doc_id, title, phase, drive_file_id, filename,
             1 if released else 0, released_at, released_by)
        )
        await db.commit()
        return cursor.lastrowid


async def release_document(client_id: int, doc_id: str, released_by: int) -> bool:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            """UPDATE documents SET released = 1, released_at = ?, released_by = ?
               WHERE client_id = ? AND doc_id = ?""",
            (datetime.utcnow().isoformat(), released_by, client_id, doc_id)
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_released_documents(client_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT * FROM documents WHERE client_id = ? AND released = 1
               ORDER BY phase, doc_id""", (client_id,)
        ) as c:
            return [dict(r) for r in await c.fetchall()]


async def get_all_documents(client_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM documents WHERE client_id = ? ORDER BY phase, doc_id",
            (client_id,)
        ) as c:
            return [dict(r) for r in await c.fetchall()]


async def get_unnotified_released():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT d.*, c.name as client_name, c.telegram_ids
               FROM documents d JOIN clients c ON d.client_id = c.id
               WHERE d.released = 1 AND d.notified = 0
               AND c.active = 1 AND c.telegram_ids != ''"""
        ) as c:
            return [dict(r) for r in await c.fetchall()]


async def mark_notified(doc_db_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("UPDATE documents SET notified = 1 WHERE id = ?", (doc_db_id,))
        await db.commit()


# ── Access log ───────────────────────────────────────────────────────────────

async def log_download(client_id: int, telegram_id: int, doc_id: str):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            """INSERT INTO access_log (client_id, telegram_id, doc_id, downloaded_at)
               VALUES (?, ?, ?, ?)""",
            (client_id, telegram_id, doc_id, datetime.utcnow().isoformat())
        )
        await db.commit()


async def get_download_stats(client_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT doc_id, COUNT(*) as downloads, MAX(downloaded_at) as last_download
               FROM access_log WHERE client_id = ?
               GROUP BY doc_id ORDER BY downloads DESC""", (client_id,)
        ) as c:
            return [dict(r) for r in await c.fetchall()]
