from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest
from bson import ObjectId


class InsertOneResult:
    def __init__(self, inserted_id: ObjectId) -> None:
        self.inserted_id = inserted_id


class UpdateOneResult:
    modified_count = 1


class FakeCursor:
    def __init__(self, items: list[dict[str, Any]]) -> None:
        self.items = items

    def sort(self, field: str, direction: int) -> "FakeCursor":
        reverse = direction < 0
        self.items.sort(key=lambda item: item[field], reverse=reverse)
        return self

    def skip(self, count: int) -> "FakeCursor":
        self.items = self.items[count:]
        return self

    def limit(self, count: int) -> "FakeCursor":
        self.items = self.items[:count]
        return self

    def __aiter__(self) -> "FakeCursor":
        self.index = 0
        return self

    async def __anext__(self) -> dict[str, Any]:
        if self.index >= len(self.items):
            raise StopAsyncIteration
        item = self.items[self.index]
        self.index += 1
        return item


class FakeCollection:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    async def insert_one(self, document: dict[str, Any]) -> InsertOneResult:
        stored = document.copy()
        stored["_id"] = ObjectId()
        self.items.append(stored)
        return InsertOneResult(stored["_id"])

    async def find_one(self, query: dict[str, Any]) -> dict[str, Any] | None:
        return next((item for item in self.items if self._matches(item, query)), None)

    def find(self, query: dict[str, Any]) -> FakeCursor:
        return FakeCursor([item for item in self.items if self._matches(item, query)])

    async def count_documents(self, query: dict[str, Any]) -> int:
        return len([item for item in self.items if self._matches(item, query)])

    async def update_one(
        self, query: dict[str, Any], update: dict[str, Any]
    ) -> UpdateOneResult:
        item = await self.find_one(query)
        if item is not None:
            item.update(update.get("$set", {}))
        return UpdateOneResult()

    async def find_one_and_update(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
        sort: list[tuple[str, int]] | None = None,
        return_document: Any = None,
    ) -> dict[str, Any] | None:
        matches = [item for item in self.items if self._matches(item, query)]
        if not matches:
            return None
        if sort:
            field, direction = sort[0]
            matches.sort(key=lambda item: item[field], reverse=direction < 0)
        item = matches[0]
        item.update(update.get("$set", {}))
        return item

    @staticmethod
    def _matches(item: dict[str, Any], query: dict[str, Any]) -> bool:
        return all(item.get(key) == value for key, value in query.items())


class FakeDB:
    def __init__(self) -> None:
        self.documents = FakeCollection()


class FakeLimiter:
    def __init__(self, limit: int = 3) -> None:
        self.limit = limit
        self.active: dict[str, int] = {}
        self.released: list[str] = []

    async def acquire(self, user_id: str) -> bool:
        count = self.active.get(user_id, 0)
        if count >= self.limit:
            return False
        self.active[user_id] = count + 1
        return True

    async def release(self, user_id: str) -> None:
        self.released.append(user_id)
        self.active[user_id] = max(self.active.get(user_id, 0) - 1, 0)


class FakeCache:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], dict[str, Any]] = {}

    async def get(self, user_id: str, content_hash: str) -> dict[str, Any] | None:
        return self.values.get((user_id, content_hash))

    async def set(
        self, user_id: str, content_hash: str, summary: dict[str, Any]
    ) -> None:
        self.values[(user_id, content_hash)] = summary


@pytest.fixture
def fake_db() -> FakeDB:
    return FakeDB()


@pytest.fixture
def document_payload() -> dict[str, str]:
    return {
        "user_id": "user-123",
        "title": "Quarterly Notes",
        "content": (
            "The platform processed substantially more documents this quarter. "
            "Latency stayed stable because the worker pool handled backpressure."
        ),
    }


def utc_now() -> datetime:
    return datetime.now(timezone.utc)

