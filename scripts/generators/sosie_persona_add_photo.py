#!/usr/bin/env python3
"""Add a user-provided photo to a sosie persona JSON.

Workflow:
    1. User drops a photo in projects/sosie_instagram/segments/<persona_id>/photos/
    2. User asks Claude to add it: "ajoute la photo X, [contexte/intention]"
    3. Claude reads the image (visual analysis), then runs this CLI to record
       the entry with the generated caption + hashtags + observation.

Usage:
    python -m scripts.generators.sosie_persona_add_photo \\
        --persona joules \\
        --photo 01_balcon_matin.jpg \\
        --user-description "Moi sur mon balcon, vue sur la mer, café du matin" \\
        --observation "Photo verticale, lumière matinale dorée, café noir sur le rebord, vue mer floue derrière" \\
        --caption "Petit dej' tranquille comme d'hab' 🌅☕ Marseille à mort frérot" \\
        --hashtags "#13013 #Marseille #DOREDEPLATINE #OM"

Or in DRY-RUN to preview the entry only:
    --dry-run
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PERSONALITIES_DIR = ROOT / "projects" / "sosie_instagram" / "personalities"
SEGMENTS_DIR = ROOT / "projects" / "sosie_instagram" / "segments"


def main():
    parser = argparse.ArgumentParser(description="Add a photo entry to a sosie persona JSON")
    parser.add_argument("--persona", required=True, help="persona_id (e.g. joules)")
    parser.add_argument("--photo", required=True,
                        help="photo filename (relative to segments/<persona>/photos/)")
    parser.add_argument("--user-description", required=True,
                        help="What the user says about the photo")
    parser.add_argument("--observation", default="",
                        help="What Claude observes in the image (visual)")
    parser.add_argument("--caption", required=True,
                        help="Generated Insta-style first-person caption")
    parser.add_argument("--hashtags", default="",
                        help="Space-separated hashtags (will be split into list)")
    parser.add_argument("--validated", action="store_true",
                        help="Mark entry as user-validated immediately")
    parser.add_argument("--notes", default="")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print the entry but don't save")
    args = parser.parse_args()

    persona_path = PERSONALITIES_DIR / f"{args.persona}.json"
    if not persona_path.exists():
        print(f"ERROR: persona file not found: {persona_path}", file=sys.stderr)
        return 1

    photo_path = SEGMENTS_DIR / args.persona / "photos" / args.photo
    if not photo_path.exists() and not args.dry_run:
        print(f"WARNING: photo not on disk: {photo_path}", file=sys.stderr)

    persona = json.loads(persona_path.read_text(encoding="utf-8"))
    if persona.get("approach") != "user_provided_photos":
        print(f"ERROR: persona {args.persona} approach is not 'user_provided_photos'",
              file=sys.stderr)
        return 1

    hashtags = [h.strip() for h in args.hashtags.split() if h.strip()]

    entry = {
        "file": args.photo,
        "added_at": date.today().isoformat(),
        "user_description": args.user_description,
        "claude_observation": args.observation,
        "caption": args.caption,
        "hashtags": hashtags,
        "validated": bool(args.validated),
        "notes": args.notes,
    }

    print(f"\n=== New entry for {args.persona}.photos[] ===")
    print(json.dumps(entry, indent=2, ensure_ascii=False))
    print()

    if args.dry_run:
        print("[dry-run] Not saved.")
        return 0

    # Check for dup (same file)
    existing = [p for p in persona.get("photos", []) if p.get("file") == args.photo]
    if existing:
        print(f"WARNING: photo {args.photo} already in persona — appending anyway "
              f"(use --notes to differentiate or remove old entry first)")

    persona.setdefault("photos", []).append(entry)
    persona_path.write_text(
        json.dumps(persona, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"✓ saved to {persona_path.relative_to(ROOT)}")
    print(f"  total photos in persona: {len(persona['photos'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
