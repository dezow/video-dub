"""ComfyUIPool — data-parallel dispatch across multiple ComfyUI instances.

Wraps N `ComfyUIClient` (one per GPU/port) so a batch of workflows can run
concurrently — each GPU pulls the next free job from a shared queue.

Single-GPU mode : pool with 1 client = behaves like a plain ComfyUIClient
(no overhead). Dual-GPU mode (since 2026-05-07) : pool with 2 clients on
ports 8188 + 8189, ~2× throughput on long batches.

Typical usage in a batch script::

    from concurrent.futures import ThreadPoolExecutor, as_completed
    from shared.comfyui_pool import ComfyUIPool, default_urls

    pool = ComfyUIPool(default_urls())
    if not pool.all_running():
        sys.exit("ComfyUI not running on all instances")

    with ThreadPoolExecutor(max_workers=pool.size) as ex:
        futures = {ex.submit(pool.queue, wf): meta for meta, wf in jobs}
        for fut in as_completed(futures):
            meta = futures[fut]
            try:
                result = fut.result()
                save(result, meta)
            except Exception as e:
                log_error(meta, e)

The pool acquires a client lock per call so each ComfyUI instance handles at
most one workflow at a time (avoids in-instance queueing of overlapping jobs,
which would defeat the parallelism we want from the OS thread pool).
"""
from __future__ import annotations

import logging
import queue as _queue
from typing import Iterable

from shared.comfyui_client import ComfyUIClient

logger = logging.getLogger(__name__)


def default_urls() -> list[str]:
    """Auto-detect URLs from the GPU count.

    - 0 or 1 GPU → single instance on port 8188
    - 2+ GPUs   → ports 8188 + 8189 (matches `launch_comfyui_dual.sh`)

    Override via env var ``COMFYUI_POOL_URLS`` (comma-separated).
    """
    import os

    if (raw := os.getenv("COMFYUI_POOL_URLS")):
        urls = [u.strip().rstrip("/") for u in raw.split(",") if u.strip()]
        if urls:
            return urls

    try:
        from shared.gpu_config import available_gpus
        n_gpus = len(available_gpus())
    except Exception:
        n_gpus = 1

    if n_gpus >= 2:
        return ["http://127.0.0.1:8188", "http://127.0.0.1:8189"]
    return ["http://127.0.0.1:8188"]


class ComfyUIPool:
    """Pool of ComfyUI clients with one-prompt-at-a-time-per-client guarantee.

    Thread-safe. ``queue()`` blocks until a client is free, runs the workflow
    on it, then releases the client back to the pool.
    """

    def __init__(self, urls: Iterable[str]):
        urls = list(urls)
        if not urls:
            raise ValueError("ComfyUIPool needs at least one URL")
        self._clients: list[ComfyUIClient] = [ComfyUIClient(u) for u in urls]
        self._free: _queue.Queue[ComfyUIClient] = _queue.Queue()
        for c in self._clients:
            self._free.put(c)

    @property
    def size(self) -> int:
        return len(self._clients)

    @property
    def urls(self) -> list[str]:
        return [c.api for c in self._clients]

    def all_running(self) -> bool:
        return all(c.is_running() for c in self._clients)

    def running_urls(self) -> list[str]:
        return [c.api for c in self._clients if c.is_running()]

    def free_memory(self) -> None:
        """Free VRAM on every instance — call before switching models."""
        for c in self._clients:
            c.free_memory()

    def queue(self, prompt: dict, timeout: int = 900) -> dict:
        """Submit `prompt` to the next free client and wait for completion.

        Blocks until a client is free. Returns whatever ``ComfyUIClient.queue``
        returns. Releases the client back to the pool even if the call raises.
        """
        client = self._free.get()
        try:
            logger.debug("[pool] dispatch → %s", client.api)
            return client.queue(prompt, timeout=timeout)
        finally:
            self._free.put(client)

    def acquire(self) -> ComfyUIClient:
        """Block-acquire a client. Must `release(client)` when done.

        Use for advanced cases where you need access to extract_* helpers on
        a specific client instance (the regular ``queue()`` API hides this).
        """
        return self._free.get()

    def release(self, client: ComfyUIClient) -> None:
        self._free.put(client)
