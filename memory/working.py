"""Working memory — transient state for the current agent cycle."""


class WorkingMemory:
    """In-memory key-value store for the current processing cycle."""

    def __init__(self):
        self._store: dict = {}

    def get(self, key: str, default=None):
        return self._store.get(key, default)

    def set(self, key: str, value):
        self._store[key] = value

    def update(self, data: dict):
        self._store.update(data)

    def clear(self):
        self._store.clear()

    def snapshot(self) -> dict:
        return dict(self._store)
