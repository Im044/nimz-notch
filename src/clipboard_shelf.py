"""In-memory clipboard history shelf for quick copy/paste inside the notch."""

from __future__ import annotations


class ClipboardShelf:
    """Stores the most recent unique text snippets up to `limit`."""

    def __init__(self, limit: int = 6) -> None:
        self.limit = max(1, limit)
        self._items: list[str] = []

    def add(self, text: str) -> bool:
        cleaned = text.strip()
        if not cleaned:
            return False
        if cleaned in self._items:
            self._items.remove(cleaned)
        self._items.insert(0, cleaned)
        self._items = self._items[: self.limit]
        return True

    def items(self) -> list[str]:
        return list(self._items)

    def clear(self) -> None:
        self._items.clear()
