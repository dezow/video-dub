"""Tests for shared.comfyui_pool — round-robin + concurrency guarantees."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from unittest.mock import patch

import pytest

from shared.comfyui_pool import ComfyUIPool, default_urls


def _fake_queue(label: str, delay: float, ledger: list, lock: threading.Lock):
    """Fake ComfyUIClient.queue: records (start, label, end) and sleeps `delay`."""
    def _f(self, prompt, timeout=900):
        t0 = time.monotonic()
        with lock:
            ledger.append(("start", self.api, t0, prompt.get("id")))
        time.sleep(delay)
        t1 = time.monotonic()
        with lock:
            ledger.append(("end", self.api, t1, prompt.get("id")))
        return {"ok": True, "client": self.api, "prompt_id": prompt.get("id")}
    return _f


def test_pool_construction():
    pool = ComfyUIPool(["http://localhost:8188", "http://localhost:8189"])
    assert pool.size == 2
    assert pool.urls == ["http://localhost:8188", "http://localhost:8189"]


def test_empty_pool_rejected():
    with pytest.raises(ValueError):
        ComfyUIPool([])


def test_single_client_pool_works():
    pool = ComfyUIPool(["http://x:8188"])
    assert pool.size == 1


def test_all_clients_used_concurrently():
    """With 2 clients and 4 jobs each taking 0.2 s, total wall time should
    be ~0.4 s (2 jobs/client serially), not ~0.8 s (1 client serially)."""
    pool = ComfyUIPool(["http://a:8188", "http://b:8189"])
    ledger: list = []
    lock = threading.Lock()

    with patch.object(
        type(pool._clients[0]), "queue",
        new=_fake_queue("dummy", delay=0.2, ledger=ledger, lock=lock),
    ):
        t0 = time.monotonic()
        with ThreadPoolExecutor(max_workers=2) as ex:
            futures = [ex.submit(pool.queue, {"id": i}) for i in range(4)]
            results = [f.result() for f in as_completed(futures)]
        elapsed = time.monotonic() - t0

    assert len(results) == 4
    # Both clients used
    used_clients = {r["client"] for r in results}
    assert used_clients == {"http://a:8188", "http://b:8189"}
    # Wall time ~0.4 s, not ~0.8 s. Allow generous slack.
    assert 0.35 < elapsed < 0.7, f"expected ~0.4s, got {elapsed:.2f}s"


def test_per_client_serialization():
    """A single client never runs two prompts overlapping in time."""
    pool = ComfyUIPool(["http://a:8188", "http://b:8189"])
    ledger: list = []
    lock = threading.Lock()

    with patch.object(
        type(pool._clients[0]), "queue",
        new=_fake_queue("x", delay=0.1, ledger=ledger, lock=lock),
    ):
        with ThreadPoolExecutor(max_workers=4) as ex:
            list(as_completed([ex.submit(pool.queue, {"id": i}) for i in range(8)]))

    # For each client, no overlap between consecutive (start, end) pairs
    by_client: dict[str, list] = {}
    for kind, client_url, t, _ in ledger:
        by_client.setdefault(client_url, []).append((kind, t))
    for url, events in by_client.items():
        events.sort(key=lambda e: e[1])
        depth = 0
        for kind, _ in events:
            depth += 1 if kind == "start" else -1
            assert depth in (0, 1), f"client {url} ran 2+ jobs overlapping"


def test_release_on_exception():
    """If client.queue raises, the client is still returned to the pool."""
    pool = ComfyUIPool(["http://a:8188"])

    def boom(self, prompt, timeout=900):
        raise RuntimeError("model OOM")

    with patch.object(type(pool._clients[0]), "queue", new=boom):
        for _ in range(3):
            with pytest.raises(RuntimeError):
                pool.queue({"id": 1})
        # Pool would deadlock if release didn't happen
        assert pool._free.qsize() == 1


def test_default_urls_dual_gpu(monkeypatch):
    monkeypatch.delenv("COMFYUI_POOL_URLS", raising=False)
    fake_gpus = [object(), object()]
    with patch("shared.gpu_config.available_gpus", return_value=fake_gpus):
        urls = default_urls()
    assert urls == ["http://127.0.0.1:8188", "http://127.0.0.1:8189"]


def test_default_urls_single_gpu(monkeypatch):
    monkeypatch.delenv("COMFYUI_POOL_URLS", raising=False)
    with patch("shared.gpu_config.available_gpus", return_value=[object()]):
        urls = default_urls()
    assert urls == ["http://127.0.0.1:8188"]


def test_default_urls_env_override(monkeypatch):
    monkeypatch.setenv("COMFYUI_POOL_URLS", "http://x:1, http://y:2 , http://z:3")
    urls = default_urls()
    assert urls == ["http://x:1", "http://y:2", "http://z:3"]


def test_acquire_release_manual():
    pool = ComfyUIPool(["http://a:8188", "http://b:8189"])
    c1 = pool.acquire()
    c2 = pool.acquire()
    # Pool is empty now — acquire would block. Release one back.
    pool.release(c1)
    c3 = pool.acquire()                # gets c1 back
    assert c3 is c1
    pool.release(c2)
    pool.release(c3)
