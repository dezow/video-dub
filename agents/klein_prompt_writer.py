"""LLM auto-writer for Klein 4B / Flux 2 doodle prompts.

Takes a shot (text + section + optional emotion), calls a small language
model with the canonical system prompt (`klein_prompt_writer_system_v1.md`),
parses the JSON output, and assembles the final Klein prompt via the
canonical builders in `shared.klein_prompt_recipe`.

USAGE — single shot ::

    from agents.klein_prompt_writer import write_prompt_for_shot

    result = write_prompt_for_shot(
        shot_text="Tu te dis souvent : pourquoi je galère ?",
        section="hook",
        emotion=None,
    )
    print(result["klein_prompt"])     # final prompt
    print(result["mode"])              # "A" | "B" | "C"
    print(result["rationale"])         # why mode was chosen

USAGE — batch ::

    .venv/bin/python -m agents.klein_prompt_writer \
        --episode v09_intelligence \
        --shots 1,34,111 \
        --dry-run

Output goes to stdout (dry-run) or to a sidecar JSON keyed by shot_id.

BACKENDS — defaults to local Ollama gemma3:12b dual-endpoint
(11434 + 11435), free. Can also use Anthropic Claude API if
ANTHROPIC_API_KEY is set and --backend=claude is passed (better
quality, ~$0.50 per 100 shots via Haiku).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.klein_prompt_recipe import (  # noqa: E402
    Mode,
    build_from_concept,
    validate,
)

SYSTEM_PROMPT_PATH = Path(__file__).parent / "klein_prompt_writer_system_v1.md"

# Ollama dual setup — see memory/tech_ollama_dual.md
OLLAMA_HOSTS = [
    "http://127.0.0.1:11434",
    "http://127.0.0.1:11435",
]


def _load_system_prompt() -> str:
    return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")


def _build_user_prompt(shot_text: str, section: str | None,
                       emotion: str | None) -> str:
    parts = [f"SHOT TEXT (French) : {shot_text!r}"]
    if section:
        parts.append(f"SECTION : {section}")
    if emotion:
        parts.append(f"EMOTION HINT : {emotion}")
    parts.append("\nProduce the JSON object now. No prose, no markdown, JSON only.")
    return "\n".join(parts)


def _call_ollama(system: str, user: str, model: str = "gemma3:12b",
                 host: str | None = None, timeout: int = 60) -> str:
    """Single-endpoint call. Returns raw string response."""
    host = host or OLLAMA_HOSTS[0]
    resp = requests.post(
        f"{host}/api/chat",
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "options": {
                "temperature": 0.2,    # low — we want deterministic JSON
                "num_predict": 512,
                "num_gpu": 49,          # full-GPU offload (see tech_ollama_dual)
            },
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json().get("message", {}).get("content", "").strip()


def _call_claude(system: str, user: str,
                 model: str = "claude-haiku-4-5-20251001") -> str:
    """Anthropic API call. Requires ANTHROPIC_API_KEY env var."""
    import anthropic
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=model,
        max_tokens=512,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return msg.content[0].text.strip()


def _parse_json(raw: str) -> dict:
    """Extract the first JSON object from a string. SLMs sometimes wrap
    in markdown fences despite instructions."""
    # Strip code fences
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = raw.strip()
    # Find first {...} block
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError(f"No JSON object in response : {raw[:200]!r}")
    obj = json.loads(raw[start:end + 1])
    if not isinstance(obj, dict):
        raise ValueError(f"Expected JSON object, got {type(obj)} : {obj}")
    return obj


def write_prompt_for_shot(
    *,
    shot_text: str,
    section: str | None = None,
    emotion: str | None = None,
    backend: str = "ollama",
    model: str | None = None,
    host: str | None = None,
    max_retries: int = 2,
) -> dict:
    """Produce a klein_prompt for one shot.

    Returns ::
        {
            "klein_prompt": str,
            "mode": "A" | "B" | "C",
            "kwargs": dict,
            "rationale": str,
            "backend": str,
            "model": str,
            "validation_issues": list,
            "retries": int,
        }
    """
    system = _load_system_prompt()
    user = _build_user_prompt(shot_text, section, emotion)
    last_err = None
    for attempt in range(max_retries + 1):
        try:
            if backend == "claude":
                model_id = model or "claude-haiku-4-5-20251001"
                raw = _call_claude(system, user, model=model_id)
            else:
                model_id = model or "gemma3:12b"
                raw = _call_ollama(system, user, model=model_id, host=host)
            obj = _parse_json(raw)
            mode_str = obj.get("mode", "").upper().strip()
            if mode_str not in ("A", "B", "C"):
                raise ValueError(f"Bad mode {mode_str!r} (expected A/B/C)")
            mode = Mode(mode_str)
            kwargs = obj.get("kwargs", {}) or {}
            rationale = obj.get("rationale", "")
            prompt = build_from_concept(mode, **kwargs)
            issues = validate(prompt)
            if issues and attempt < max_retries:
                # Retry with the issues as feedback
                user = (_build_user_prompt(shot_text, section, emotion)
                        + f"\n\nPREVIOUS ATTEMPT FAILED VALIDATION : {issues}. "
                          "Rewrite avoiding these.")
                last_err = ValueError(f"Validation failed (will retry) : {issues}")
                continue
            return {
                "klein_prompt": prompt,
                "mode": mode_str,
                "kwargs": kwargs,
                "rationale": rationale,
                "backend": backend,
                "model": model_id,
                "validation_issues": [list(x) for x in issues],
                "retries": attempt,
            }
        except Exception as e:
            last_err = e
            if attempt < max_retries:
                time.sleep(0.5)
                continue
            raise
    raise RuntimeError(f"klein_prompt_writer exhausted retries : {last_err}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--episode", help="Episode id (loads script JSON to get shots)")
    p.add_argument("--shots", help="Comma-separated shot IDs (default = all)")
    p.add_argument("--shot-text", help="Single shot text (dev mode, no episode)")
    p.add_argument("--section", help="Section hint (hook/explication/etc)")
    p.add_argument("--emotion", help="Emotion hint")
    p.add_argument("--backend", choices=["ollama", "claude"], default="ollama")
    p.add_argument("--model", help="Override default model")
    p.add_argument("--dry-run", action="store_true",
                   help="Print results to stdout, don't write to script")
    p.add_argument("--output", type=Path,
                   help="Write results dict to this JSON path "
                        "(default = dry-run if not specified)")
    args = p.parse_args()

    if args.shot_text:
        # Single shot dev mode
        result = write_prompt_for_shot(
            shot_text=args.shot_text,
            section=args.section,
            emotion=args.emotion,
            backend=args.backend,
            model=args.model,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if not args.episode:
        p.error("--episode or --shot-text required")

    # Load script
    script_path = (ROOT / "projects/microlearning_youtube/scripts"
                   / f"script_{args.episode}.json")
    if not script_path.exists():
        sys.exit(f"Script not found : {script_path}")
    script = json.loads(script_path.read_text(encoding="utf-8"))
    shots = script.get("shots", [])

    if args.shots:
        target = set(int(s) for s in args.shots.split(","))
        shots = [s for s in shots if s["id"] in target]
    if not shots:
        sys.exit("No shots to process")

    print(f"Processing {len(shots)} shot(s) via {args.backend} ...")
    results = {}
    for sh in shots:
        sid = sh["id"]
        try:
            r = write_prompt_for_shot(
                shot_text=sh.get("text", ""),
                section=sh.get("section"),
                emotion=sh.get("emotion"),
                backend=args.backend,
                model=args.model,
            )
            results[sid] = r
            print(f"\n[shot {sid}] mode={r['mode']}  retries={r['retries']}")
            print(f"  text     : {sh.get('text', '')[:80]}")
            print(f"  rationale: {r['rationale'][:120]}")
            print(f"  prompt   : {r['klein_prompt']}")
            if r["validation_issues"]:
                print(f"  ⚠ issues : {r['validation_issues']}")
        except Exception as e:
            print(f"  ✗ shot {sid} failed : {e}")
            results[sid] = {"error": str(e)}

    if args.output and not args.dry_run:
        args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2),
                                encoding="utf-8")
        print(f"\n→ Wrote {args.output}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
