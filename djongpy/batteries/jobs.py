"""Background job queue with priority, retries, dead-letter queue (DLQ), and cron scheduler."""

from __future__ import annotations

import asyncio
import inspect
import secrets
import time
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(order=True)
class _QueuedJob:
    """Internal priority-ordered representation of a queued background job."""

    sort_priority: int
    created_at: float
    job_id: str = field(compare=False)
    name: str = field(compare=False)
    payload: Any = field(compare=False)
    retries: int = field(compare=False, default=0)
    max_retries: int = field(compare=False, default=2)


class DjongJobs:
    """Zero-dependency async background job queue and interval scheduler."""

    def __init__(self) -> None:
        """Initializes empty job handler registries, queues, DLQ, and scheduler state."""
        self._handlers: dict[str, Callable[[Any], Any]] = {}
        self._queue: list[_QueuedJob] = []
        self.dlq: list[dict[str, Any]] = []
        self.completed: list[dict[str, Any]] = []
        self.crons: list[dict[str, Any]] = []
        self.paused = False

    def register(self, name: str, handler: Callable[[Any], Any]) -> None:
        """Registers a job processor function under `name`."""
        self._handlers[name] = handler

    def enqueue(self, name: str, payload: Any = None, *, priority: int = 0, max_retries: int = 2) -> str:
        """Adds a job to the queue (higher `priority` runs first)."""
        job_id = secrets.token_hex(6)
        job = _QueuedJob(
            sort_priority=-priority,
            created_at=time.monotonic(),
            job_id=job_id,
            name=name,
            payload=payload,
            max_retries=max_retries,
        )
        self._queue.append(job)
        self._queue.sort()
        return job_id

    def pause(self) -> None:
        """Pauses processing of queued jobs."""
        self.paused = True

    def resume(self) -> None:
        """Resumes processing of queued jobs."""
        self.paused = False

    def cron(self, name: str, interval_seconds: float, handler: Callable[[], Any]) -> None:
        """Registers a named periodic task metadata entry."""
        self.crons.append({"name": name, "interval_seconds": interval_seconds, "handler": handler})

    async def process_all(self) -> dict[str, int]:
        """Processes all queued jobs (unless paused), retrying failures up to `max_retries`."""
        processed = 0
        failed = 0
        while self._queue and not self.paused:
            job = self._queue.pop(0)
            handler = self._handlers.get(job.name)
            if not handler:
                self.dlq.append({"id": job.job_id, "name": job.name, "error": "Unknown job handler"})
                failed += 1
                continue
            try:
                res = handler(job.payload)
                if inspect.isawaitable(res):
                    res = await res
                self.completed.append({"id": job.job_id, "name": job.name, "result": res})
                processed += 1
            except Exception as exc:
                if job.retries < job.max_retries:
                    job.retries += 1
                    self._queue.append(job)
                    self._queue.sort()
                else:
                    self.dlq.append({"id": job.job_id, "name": job.name, "payload": job.payload, "error": str(exc)})
                    failed += 1
        return {"processed": processed, "failed": failed, "dlq": len(self.dlq)}

    def run_sync(self) -> dict[str, int]:
        """Synchronous helper to drain the queue in scripts or tests."""
        return asyncio.run(self.process_all())
