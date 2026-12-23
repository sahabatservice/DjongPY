"""Embedded reactive JSON document database (`DjongDB`)."""

from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any, Callable


class DjongDB:
    """Zero-dependency reactive JSON collection store with optional disk persistence."""

    def __init__(self, file_path: str | Path | None = None) -> None:
        """Initializes the document store and loads existing JSON data from `file_path` if present."""
        self.file_path = Path(file_path) if file_path else None
        self._data: dict[str, list[dict[str, Any]]] = {}
        self._listeners: dict[str, list[Callable[[str, Any], None]]] = {}
        if self.file_path and self.file_path.exists():
            try:
                loaded = json.loads(self.file_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._data = loaded
            except json.JSONDecodeError:
                self._data = {}

    def _persist(self) -> None:
        """Writes the current in-memory collections to `file_path` when disk persistence is enabled."""
        if not self.file_path:
            return
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.file_path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")

    def _emit(self, collection: str, event: str, payload: Any) -> None:
        """Notifies all registered listeners for `collection` of a mutation event."""
        for cb in self._listeners.get(collection, []):
            cb(event, payload)

    def subscribe(self, collection: str, callback: Callable[[str, Any], None]) -> Callable[[], None]:
        """Subscribes to mutations (`insert`, `update`, `delete`) on `collection`."""
        self._listeners.setdefault(collection, []).append(callback)

        def unsubscribe() -> None:
            """Removes the registered listener from `collection`."""
            lst = self._listeners.get(collection, [])
            if callback in lst:
                lst.remove(callback)

        return unsubscribe

    def all(self, collection: str) -> list[dict[str, Any]]:
        """Returns a shallow copy of all documents in `collection`."""
        return [dict(item) for item in self._data.get(collection, [])]

    def find(self, collection: str, predicate: Callable[[dict[str, Any]], bool]) -> list[dict[str, Any]]:
        """Filters documents in `collection` using `predicate`."""
        return [dict(item) for item in self._data.get(collection, []) if predicate(item)]

    def get(self, collection: str, item_id: str) -> dict[str, Any] | None:
        """Finds a single document by `id`."""
        for item in self._data.get(collection, []):
            if item.get("id") == item_id:
                return dict(item)
        return None

    def insert(self, collection: str, doc: dict[str, Any]) -> dict[str, Any]:
        """Inserts a document, auto-assigning a random `id` if omitted."""
        record = dict(doc)
        record.setdefault("id", secrets.token_hex(8))
        self._data.setdefault(collection, []).append(record)
        self._persist()
        self._emit(collection, "insert", dict(record))
        return dict(record)

    def update(self, collection: str, item_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        """Merges `patch` into the matching document and persists."""
        items = self._data.get(collection, [])
        for idx, item in enumerate(items):
            if item.get("id") == item_id:
                updated = {**item, **patch, "id": item_id}
                items[idx] = updated
                self._persist()
                self._emit(collection, "update", dict(updated))
                return dict(updated)
        return None

    def delete(self, collection: str, item_id: str) -> bool:
        """Deletes a document by `id`. Returns True if removed."""
        items = self._data.get(collection, [])
        for idx, item in enumerate(items):
            if item.get("id") == item_id:
                removed = items.pop(idx)
                self._persist()
                self._emit(collection, "delete", dict(removed))
                return True
        return False
