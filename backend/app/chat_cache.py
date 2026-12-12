import asyncio
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from time import monotonic


class AsyncCache[K, V]:
    """Bounded cache with one active load per key and commit-safe invalidation."""

    def __init__(self, maxsize: int, ttl: float | None = None):
        self.maxsize = maxsize
        self.ttl = ttl
        self.values: OrderedDict[K, tuple[float, V]] = OrderedDict()
        self.pending: dict[K, asyncio.Task[V]] = {}
        self.loads: set[asyncio.Task[V]] = set()

    def peek(self, key: K) -> V | None:
        entry = self.values.get(key)
        if entry is None:
            return None
        expires, value = entry
        if expires <= monotonic():
            del self.values[key]
            return None
        self.values.move_to_end(key)
        return value

    async def get(self, key: K, load: Callable[[], Awaitable[V]]) -> V:
        value = self.peek(key)
        if value is not None:
            return value
        task = self.pending.get(key)
        if task is None:
            task = asyncio.create_task(self._load(key, load))
            self.pending[key] = task
            self.loads.add(task)
            task.add_done_callback(self._finished)
        return await asyncio.shield(task)

    async def _load(self, key: K, load: Callable[[], Awaitable[V]]) -> V:
        task = asyncio.current_task()
        try:
            value = await load()
            if self.pending.get(key) is task:
                expires = float("inf") if self.ttl is None else monotonic() + self.ttl
                self.values[key] = (expires, value)
                self.values.move_to_end(key)
                if len(self.values) > self.maxsize:
                    self.values.popitem(last=False)
            return value
        finally:
            if self.pending.get(key) is task:
                del self.pending[key]

    def _finished(self, task: asyncio.Task[V]):
        self.loads.discard(task)
        if not task.cancelled():
            task.exception()  # The loader may outlive every waiting request.

    def invalidate(self, key: K):
        self.values.pop(key, None)
        # Detach any old load so it can finish for its original callers only.
        self.pending.pop(key, None)

    async def close(self):
        tasks = tuple(self.loads)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


class ChatCache:
    def __init__(self):
        self.content = AsyncCache(maxsize=1, ttl=300)
        self.projects = AsyncCache(maxsize=1, ttl=300)
        self.embeddings = AsyncCache(maxsize=128)

    async def close(self):
        await asyncio.gather(self.content.close(), self.projects.close(), self.embeddings.close())
