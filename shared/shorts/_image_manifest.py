"""Lineage manifest pour Dure Réalité images Flux 2.

Append-only JSON file qui track chaque image AI générée :
- prompt complet
- seed, steps, cfg, dimensions
- modèle + endpoint utilisés
- timestamp
- verdict utilisateur (approved | refine | rejected)

Permet de reproduire/itérer chaque image identiquement et de filtrer par
verdict pour le pipeline downstream.

Public API :
    register_image(strategy_dir, entry: dict)
    find_by_id(strategy_dir, image_id) → entry | None
    set_verdict(strategy_dir, image_id, verdict: str)
    list_approved(strategy_dir, method: str | None = None) → list[entry]
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

MANIFEST_NAME = "_image_manifest.json"


def _load(strategy_dir: Path) -> dict:
    p = strategy_dir / MANIFEST_NAME
    if p.exists():
        return json.loads(p.read_text())
    return {"version": "v1", "entries": []}


def _save(strategy_dir: Path, manifest: dict) -> None:
    p = strategy_dir / MANIFEST_NAME
    p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))


def register_image(strategy_dir: Path, entry: dict) -> dict:
    """Append a new entry to the manifest.

    `entry` must have at least `id` and `file`. `generated_at` filled in
    automatically if absent. Raises if id already exists.
    """
    strategy_dir = Path(strategy_dir)
    strategy_dir.mkdir(parents=True, exist_ok=True)
    entry = dict(entry)
    entry.setdefault("generated_at", datetime.now().isoformat(timespec="seconds"))
    entry.setdefault("verdict", "pending")
    manifest = _load(strategy_dir)
    existing_ids = {e["id"] for e in manifest["entries"]}
    if entry["id"] in existing_ids:
        raise ValueError(
            f"Image id {entry['id']!r} already in manifest. Use set_verdict() "
            f"to update or pick a different id."
        )
    manifest["entries"].append(entry)
    _save(strategy_dir, manifest)
    return entry


def find_by_id(strategy_dir: Path, image_id: str) -> dict | None:
    manifest = _load(Path(strategy_dir))
    for e in manifest["entries"]:
        if e["id"] == image_id:
            return e
    return None


def set_verdict(strategy_dir: Path, image_id: str, verdict: str) -> None:
    if verdict not in ("approved", "refine", "rejected", "pending"):
        raise ValueError(f"verdict must be one of approved/refine/rejected/pending (got {verdict!r})")
    strategy_dir = Path(strategy_dir)
    manifest = _load(strategy_dir)
    for e in manifest["entries"]:
        if e["id"] == image_id:
            e["verdict"] = verdict
            e["verdict_at"] = datetime.now().isoformat(timespec="seconds")
            _save(strategy_dir, manifest)
            return
    raise KeyError(f"No image with id {image_id!r} in manifest")


def list_approved(strategy_dir: Path, method: str | None = None) -> list[dict]:
    """Return entries with verdict='approved', optionally filtered by method."""
    manifest = _load(Path(strategy_dir))
    out = [e for e in manifest["entries"] if e.get("verdict") == "approved"]
    if method:
        out = [e for e in out if e.get("method") == method]
    return out


def list_all(strategy_dir: Path) -> list[dict]:
    return _load(Path(strategy_dir))["entries"]
