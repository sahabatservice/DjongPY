"""Native SQLite wrapper (`DjongSQLite`) with idempotent migrations and ORM-lite table helpers."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\Z")


def _safe_ident(name: str) -> str:
    """Validates SQL table/column identifiers to prevent SQL injection."""
    if not isinstance(name, str) or not _IDENT_RE.fullmatch(name):
        raise ValueError(f"Invalid SQL identifier: {name!r}")
    return name


class TableHelper:
    """Lightweight CRUD query helper bound to a single SQLite table."""

    def __init__(self, db: "DjongSQLite", table_name: str) -> None:
        """Binds the CRUD helper to `table_name` on the given `DjongSQLite` instance."""
        self._db = db
        self._table = _safe_ident(table_name)

    def insert(self, data: dict[str, Any]) -> dict[str, Any]:
        """Inserts a row from `data` and returns the record with its assigned `id`."""
        cols = [_safe_ident(k) for k in data.keys()]
        placeholders = ", ".join("?" for _ in cols)
        sql = f"INSERT INTO {self._table} ({', '.join(cols)}) VALUES ({placeholders})"
        cur = self._db.execute(sql, list(data.values()))
        return {"id": cur.lastrowid, **data}

    def find_all(self, where: dict[str, Any] | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        """Returns matching rows as dicts, optionally filtered by `where` and capped by `limit`."""
        sql = f"SELECT * FROM {self._table}"
        params: list[Any] = []
        if where:
            clauses = [f"{_safe_ident(k)} = ?" for k in where.keys()]
            sql += " WHERE " + " AND ".join(clauses)
            params.extend(where.values())
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        return self._db.query(sql, params)

    def find_one(self, where: dict[str, Any]) -> dict[str, Any] | None:
        """Returns the first row matching `where`, or `None` if no row matches."""
        rows = self.find_all(where=where, limit=1)
        return rows[0] if rows else None

    def update_by_id(self, row_id: Any, patch: dict[str, Any]) -> int:
        """Updates columns in `patch` for the row with `id = row_id` and returns affected row count."""
        sets = [f"{_safe_ident(k)} = ?" for k in patch.keys()]
        sql = f"UPDATE {self._table} SET {', '.join(sets)} WHERE id = ?"
        cur = self._db.execute(sql, [*patch.values(), row_id])
        return cur.rowcount

    def delete_by_id(self, row_id: Any) -> int:
        """Deletes the row with `id = row_id` and returns the affected row count."""
        cur = self._db.execute(f"DELETE FROM {self._table} WHERE id = ?", [row_id])
        return cur.rowcount


class DjongSQLite:
    """Zero-dependency SQLite database powered by Python's built-in `sqlite3`."""

    def __init__(self, path: str = ":memory:") -> None:
        """Opens a SQLite connection at `path` with row dict access, foreign keys, and WAL mode for disk files."""
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        # Enable WAL mode for concurrent reads on disk-backed databases
        if path != ":memory:":
            self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA foreign_keys=ON;")

    def execute(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> sqlite3.Cursor:
        """Executes a write statement, commits the transaction, and returns the cursor."""
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur

    def query(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Executes a query and returns all resulting rows as dictionaries."""
        cur = self.conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]

    def get(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> dict[str, Any] | None:
        """Executes a query and returns the first row as a dictionary, or `None`."""
        cur = self.conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def migrate(self, migrations: list[dict[str, str]]) -> list[str]:
        """Runs idempotent numbered SQL migrations, skipping already-applied entries."""
        self.execute(
            "CREATE TABLE IF NOT EXISTS _djong_migrations ("
            "id TEXT PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
        )
        applied = {row["id"] for row in self.query("SELECT id FROM _djong_migrations")}
        ran: list[str] = []
        for mig in migrations:
            mig_id = mig["id"]
            if mig_id in applied:
                continue
            self.conn.executescript(mig["sql"])
            self.execute("INSERT INTO _djong_migrations (id) VALUES (?)", [mig_id])
            ran.append(mig_id)
        return ran

    def table(self, name: str) -> TableHelper:
        """Returns a `TableHelper` for ergonomic CRUD operations."""
        return TableHelper(self, name)

    def close(self) -> None:
        """Closes the underlying SQLite database connection."""
        self.conn.close()
