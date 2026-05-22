"""YouTube chapter markers generator.

Computes the `⏱ Chapitres` block for a microlearning episode's UPLOAD pack.
Source of truth = `voice_timings_<voice>.json`. Anchors are detected
heuristically from the script (section transitions, "Technique numéro N"
intros, récap, CTA).

The v06_sommeil 2026-05-22 manual recomputation gave us the right outputs
but cost ~15 min of bash+python+ffprobe. This helper closes that loop.

Public API :
    chapter_anchors(project, episode) -> list[ChapterAnchor]
    chapters_block(project, episode, voice, speed=1.0) -> str  (md-ready)
    write_chapters_to_upload_pack(...) -> Path  (writes into UPLOAD_<ep>.md)
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Section → human-readable label fallback for chapters when no explicit
# label is set in the script. The script's `section` field uses kebab-case
# tags like "hook", "explication", "technique_1", "recap", "cta".
SECTION_LABEL = {
    "hook": "Hook",
    "intro": "Intro",
    "explication": "Mise en contexte",
    "technique_1": "Technique 1",
    "technique_2": "Technique 2",
    "technique_3": "Technique 3",
    "technique_4": "Technique 4",
    "technique_5": "Technique 5",
    "recap": "Récap",
    "récap": "Récap",
    "cta": "À toi de jouer",
    "outro": "Outro",
}

# Pattern : "Technique numéro <chiffre/lettre>" — list-card intros
_RE_TECHNIQUE = re.compile(
    r"^Technique\s+num[ée]ro\s+(un|deux|trois|quatre|cinq|six|sept|"
    r"huit|neuf|dix|\d+)",
    re.IGNORECASE,
)
_NUM_FR = {
    "un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
    "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
}


@dataclass
class ChapterAnchor:
    """One chapter marker."""

    shot_id: int
    label: str
    start_s: float  # in BASE audio time (un-sped)

    def start_at(self, speed: float = 1.0) -> float:
        return self.start_s / speed

    def hms(self, speed: float = 1.0) -> str:
        s = int(self.start_at(speed))  # floor for YouTube chapter format
        return f"{s // 60:02d}:{s % 60:02d}"


def _detect_anchor(
    shot: dict, prev_section: str | None
) -> tuple[bool, str | None, str | None]:
    """Decide if this shot starts a new chapter and what to label it.

    Returns (is_anchor, label, source). `source` is :
      * "first"     : shot id == 1
      * "list_card" : text starts with "Technique numéro N" (canonical)
      * "section"   : section field changed since previous shot
    None when not an anchor.
    """
    text = shot.get("text", "").strip()
    section = shot.get("section", "").strip()

    # Always anchor the first shot
    if shot.get("id") == 1:
        return True, "Hook", "first"

    # Explicit "Technique numéro N" list-card intro
    m = _RE_TECHNIQUE.match(text)
    if m:
        num_raw = m.group(1).lower()
        n = _NUM_FR.get(num_raw, None)
        if n is None:
            try:
                n = int(num_raw)
            except ValueError:
                n = None
        if n is not None:
            # Try to pull the actual technique name from the text
            # e.g. "Technique numéro un : la règle des 90 minutes."
            after = text.split(":", 1)[-1].strip().rstrip(".") if ":" in text else ""
            label = f"Technique {n}" + (f" — {after}" if after else "")
            return True, label, "list_card"

    # Section change → anchor on the first shot of the new section
    if section and section != prev_section:
        return True, SECTION_LABEL.get(section, section.replace("_", " ").title()), "section"

    return False, None, None


def chapter_anchors(project: str, episode: str) -> list[ChapterAnchor]:
    """Heuristic anchor detection from the script.

    Two-pass logic to avoid double anchors on "Technique N" :
      Pass 1 : collect both section-based anchors AND explicit "Technique
               numéro N" anchors.
      Pass 2 : if a "Technique numéro N" list-card intro exists for a
               section labeled `technique_N`, the section anchor is
               DROPPED in favor of the explicit list-card intro (which
               is the actual chapter start the viewer sees).

    Returns a list of ChapterAnchor with `start_s` still UNSET (0.0). The
    caller must fill `start_s` from voice_timings.
    """
    script_path = ROOT / f"projects/{project}/scripts/script_{episode}.json"
    script = json.loads(script_path.read_text())
    shots = script.get("shots", [])

    raw: list[tuple[ChapterAnchor, str]] = []  # (anchor, source)
    prev_section: str | None = None
    for shot in shots:
        is_anchor, label, source = _detect_anchor(shot, prev_section)
        if is_anchor:
            raw.append(
                (
                    ChapterAnchor(
                        shot_id=int(shot.get("id", 0)),
                        label=label or shot.get("section", ""),
                        start_s=0.0,
                    ),
                    source,
                )
            )
        if shot.get("section"):
            prev_section = shot["section"]

    # De-dupe : if an explicit "Technique N" list-card anchor exists,
    # remove any section-based "Technique N" anchor that comes earlier
    # (the section starts in the wrap-up of the previous technique).
    list_card_nums: set[int] = set()
    for a, src in raw:
        if src == "list_card":
            m = re.match(r"Technique\s+(\d+)", a.label)
            if m:
                list_card_nums.add(int(m.group(1)))

    filtered: list[ChapterAnchor] = []
    for a, src in raw:
        if src == "section":
            m = re.match(r"Technique\s+(\d+)", a.label)
            if m and int(m.group(1)) in list_card_nums:
                continue  # superseded by explicit list-card intro
        filtered.append(a)

    return filtered


def chapters_block(
    project: str,
    episode: str,
    voice: str,
    speed: float = 1.0,
    *,
    header: str = "⏱ Chapitres",
) -> str:
    """Return the full chapter block, ready to paste into UPLOAD.md.

    `speed` is the final video speed factor (1.10 if you applied x1.10
    speedup to the assembly). Audio times in voice_timings are divided
    by `speed` to get final video time.
    """
    timings_path = (
        ROOT / f"projects/{project}/segments/{episode}/voice_timings_{voice}.json"
    )
    timings = json.loads(timings_path.read_text())
    audio_by_id = {s["id"]: s for s in timings.get("shots", [])}

    anchors = chapter_anchors(project, episode)
    lines = [header]
    seen_hms: set[str] = set()
    for a in anchors:
        if a.shot_id not in audio_by_id:
            # Skip anchors that have no audio counterpart (drift). The
            # audio_validator should have caught this — but render
            # defensively here.
            continue
        a.start_s = audio_by_id[a.shot_id]["start"]
        hms = a.hms(speed)
        # YouTube refuses duplicate timestamps (e.g. 2 anchors at 00:00).
        # Skip duplicates after the first one; the strict rule is
        # also "first chapter must be 00:00".
        if hms in seen_hms:
            continue
        seen_hms.add(hms)
        lines.append(f"{hms}  {a.label}")
    return "\n".join(lines)


# Sentinel markers that delimit the auto-managed chapter block in
# UPLOAD_<ep>.md, so re-runs can rewrite cleanly without touching
# surrounding hand-edited copy.
_AUTOGEN_BEGIN = "<!-- AUTO-CHAPTERS:BEGIN -->"
_AUTOGEN_END = "<!-- AUTO-CHAPTERS:END -->"


def write_chapters_to_upload_pack(
    project: str,
    episode: str,
    voice: str,
    speed: float = 1.0,
) -> Path:
    """Update the chapter section in `UPLOAD_<episode>.md` in-place.

    If the file has the autogen sentinels, only the block between them is
    rewritten. Otherwise the block replaces the existing
    `⏱ Chapitres` paragraph (best-effort regex). If nothing matches,
    appends a new section at the end.
    """
    pack = (
        ROOT
        / f"projects/{project}/output/{episode}/UPLOAD_{episode}.md"
    )
    if not pack.exists():
        raise FileNotFoundError(f"UPLOAD pack not found: {pack}")

    block = chapters_block(project, episode, voice, speed)
    wrapped = f"{_AUTOGEN_BEGIN}\n{block}\n{_AUTOGEN_END}"

    content = pack.read_text()

    # Path 1 : sentinel block already present → replace verbatim
    if _AUTOGEN_BEGIN in content and _AUTOGEN_END in content:
        content = re.sub(
            re.escape(_AUTOGEN_BEGIN) + r".*?" + re.escape(_AUTOGEN_END),
            wrapped,
            content,
            count=1,
            flags=re.DOTALL,
        )
    else:
        # Path 2 : try to find an existing "⏱ Chapitres" block (hand-written)
        # and replace it. The block is: header line + N consecutive "MM:SS  text" lines.
        pattern = re.compile(
            r"⏱\s*Chapitres\n(?:\d{1,2}:\d{2}\s+[^\n]+\n?)+",
            re.MULTILINE,
        )
        if pattern.search(content):
            content = pattern.sub(wrapped + "\n", content, count=1)
        else:
            content = content.rstrip() + "\n\n" + wrapped + "\n"

    pack.write_text(content)
    return pack


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Generate YouTube chapter markers")
    ap.add_argument("--project", default="microlearning_youtube")
    ap.add_argument("--episode", required=True)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--speed", type=float, default=1.0,
                    help="Final video speed factor (1.10 if x1.10 applied)")
    ap.add_argument("--write", action="store_true",
                    help="Write the block back into UPLOAD_<ep>.md")
    args = ap.parse_args()

    block = chapters_block(args.project, args.episode, args.voice, args.speed)
    print(block)
    if args.write:
        out = write_chapters_to_upload_pack(args.project, args.episode,
                                            args.voice, args.speed)
        print(f"\n→ Written to {out}", flush=True)
