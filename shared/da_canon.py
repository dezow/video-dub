"""shared/da_canon.py
────────────────────────────────────────────────────────────────────────────
DA (Direction Artistique) — SINGLE SOURCE OF TRUTH.

The Petit Malin brand color is `#FF6A00` (orange brûlé). PLAYBOOK §DA states
explicitly : **"JAMAIS #FF3B00 / red"**. Any deviation (e.g. `#FF3B00` alert
variant, `#FF0000` red, custom oranges) is a brand violation.

⚠️ HARDCODING `#FF6A00` (or any DA color) IN PYTHON SCRIPTS IS FORBIDDEN.
Always import from this module. The user has flagged divergence multiple
times — this helper exists to make divergence impossible.

Usage:
    from shared.da_canon import da_accent_hex, da_accent_rgb

    ORANGE = da_accent_hex()      # "#FF6A00"
    ORANGE_RGB = da_accent_rgb()  # (255, 106, 0)

Source of truth (in priority order):
1. `projects/microlearning_youtube/calibration.json::accent_color`
   (production canon, edited via /studio calibration tab)
2. `petitmalin_auto/tools/da.json::accent_hex` (auto-pipeline canon)

At import time we cross-check both files agree. If they diverge → raise
DAColorMismatchError immediately (loud failure, never silent drift).

If you need to display the DA color in a non-canon way (e.g. a darker shade
for hover), DERIVE from the canon — don't redefine. Use
`da_accent_hex_modulated(brightness=0.85)` for variants.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CALIBRATION_JSON = ROOT / "projects/microlearning_youtube/calibration.json"
DA_JSON_AUTO = Path("/media/adam/ssd1to/petitmalin_auto/tools/da.json")


class DAColorError(RuntimeError):
    """Base class for DA color canon failures."""


class DAColorMismatchError(DAColorError):
    """The two source-of-truth files declare different DA colors."""


class DACanonNotFoundError(DAColorError):
    """No canon file readable. Pipeline is misconfigured."""


@lru_cache(maxsize=1)
def _load_canon() -> dict:
    """Load and cross-check the two canon files. Cached for the process life.

    Returns:
        dict with at least keys "accent_hex" and "accent_rgb".

    Raises:
        DAColorMismatchError: cal.accent_color != auto.accent_hex.
        DACanonNotFoundError: neither file exists.
    """
    cal_hex: str | None = None
    auto_hex: str | None = None

    if CALIBRATION_JSON.exists():
        try:
            cal = json.loads(CALIBRATION_JSON.read_text())
            cal_hex = cal.get("accent_color")
        except json.JSONDecodeError:
            pass

    if DA_JSON_AUTO.exists():
        try:
            da = json.loads(DA_JSON_AUTO.read_text())
            auto_hex = da.get("accent_hex")
        except json.JSONDecodeError:
            pass

    if cal_hex is None and auto_hex is None:
        raise DACanonNotFoundError(
            f"Neither {CALIBRATION_JSON} nor {DA_JSON_AUTO} declares accent_color/accent_hex"
        )

    chosen = cal_hex or auto_hex  # production canon wins
    other = auto_hex if cal_hex else cal_hex

    if cal_hex and auto_hex and cal_hex.lower() != auto_hex.lower():
        raise DAColorMismatchError(
            f"calibration.json says accent_color={cal_hex!r} but "
            f"da.json says accent_hex={auto_hex!r} — fix one before producing assets."
        )

    return {
        "accent_hex": chosen.upper(),
        "accent_rgb": _hex_to_rgb(chosen),
        "source": "calibration.json" if cal_hex else "da.json",
    }


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def da_accent_hex() -> str:
    """Return the canonical DA accent color as uppercase hex (e.g. "#FF6A00")."""
    return _load_canon()["accent_hex"]


def da_accent_rgb() -> tuple[int, int, int]:
    """Return the canonical DA accent as (R, G, B) tuple."""
    return _load_canon()["accent_rgb"]


def da_accent_hex_modulated(brightness: float = 1.0) -> str:
    """Derive a brightness-modulated variant of the DA accent.

    Args:
        brightness: 0.0 = black, 1.0 = canon, 2.0 = 2× brighter (clamped at 255).
                    Use 0.8-0.9 for hover states, 1.2 for highlights, etc.
                    NEVER use this to switch to a different hue — for that you
                    must update the canon source files.
    """
    r, g, b = da_accent_rgb()
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(r * brightness))),
        max(0, min(255, int(g * brightness))),
        max(0, min(255, int(b * brightness))),
    )


def assert_color_is_da(hex_color: str, *, allow_brightness_variants: bool = True) -> None:
    """Validate that `hex_color` is the canon DA color (or a brightness variant).

    Useful as a guard in scripts that take a color parameter, e.g.:

        def render(color="#FF6A00"):
            assert_color_is_da(color)  # raises if someone passes #FF3B00

    Raises:
        DAColorError: color is not the DA canon (or a brightness variant if allowed).
    """
    h = hex_color.upper().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    canon = da_accent_hex().lstrip("#")
    if h == canon:
        return
    if allow_brightness_variants:
        # Check if hex matches some brightness scaling of canon
        canon_r, canon_g, canon_b = da_accent_rgb()
        try:
            r, g, b = _hex_to_rgb(hex_color)
        except (ValueError, IndexError) as e:
            raise DAColorError(f"Invalid hex color: {hex_color!r}") from e
        # Find the brightness factor that would map canon → (r,g,b)
        for ref in (canon_r, canon_g, canon_b):
            if ref > 0:
                factor = max(r, g, b) / ref if ref else 1.0
                break
        else:
            factor = 1.0
        # Check all channels match within tolerance
        expected = (
            min(255, int(canon_r * factor)),
            min(255, int(canon_g * factor)),
            min(255, int(canon_b * factor)),
        )
        tol = 3  # ±3 per channel
        if all(abs(a - e) <= tol for a, e in zip((r, g, b), expected)):
            return  # brightness variant accepted
    raise DAColorError(
        f"Color {hex_color!r} is NOT the DA canon {da_accent_hex()!r}. "
        f"PLAYBOOK §DA forbids any other color (notably #FF3B00 alert variant). "
        f"Source : {_load_canon()['source']}"
    )


def audit_png_da_compliant(
    png_path,
    *,
    min_da_pixels: int = 100,
    forbidden_hexes: tuple[str, ...] = ("#FF3B00", "#FF0000", "#FFA500"),
) -> tuple[bool, dict]:
    """Audit a PNG asset for DA color compliance.

    Returns (compliant, report) where:
      - compliant: True iff DA canon present (≥min_da_pixels) and zero
                   forbidden orange variants.
      - report: {'da_pixels': N, 'forbidden': {hex: N, ...}}

    Use in any pipeline that produces brand-colored assets (thumbnails,
    composites, list-cards, etc.) as the last step before declaring "done".
    """
    from PIL import Image
    im = Image.open(png_path).convert("RGB")
    da_rgb = da_accent_rgb()
    forbidden_rgbs = {h: _hex_to_rgb(h) for h in forbidden_hexes}
    pixels = list(im.getdata())
    da_count = sum(1 for p in pixels if p == da_rgb)
    forbidden_counts = {h: sum(1 for p in pixels if p == rgb)
                        for h, rgb in forbidden_rgbs.items()}
    forbidden_any = sum(forbidden_counts.values())
    compliant = (da_count >= min_da_pixels) and (forbidden_any == 0)
    return compliant, {
        "da_pixels": da_count,
        "forbidden": {h: n for h, n in forbidden_counts.items() if n > 0},
        "path": str(png_path),
    }


def assert_pngs_da_compliant(paths, **kw) -> None:
    """Batch DA compliance check. Raises DAColorError on first violation."""
    violations = []
    for p in paths:
        ok, report = audit_png_da_compliant(p, **kw)
        if not ok:
            violations.append(report)
    if violations:
        msg = f"DA color compliance failed for {len(violations)} asset(s):\n"
        for v in violations[:10]:
            msg += f"  - {v['path']}: da_pixels={v['da_pixels']} forbidden={v['forbidden']}\n"
        raise DAColorError(msg)


def main_cli() -> int:
    """CLI : python -m shared.da_canon → prints canon."""
    try:
        c = _load_canon()
        print(f"DA accent : {c['accent_hex']}  rgb={c['accent_rgb']}  source={c['source']}")
        return 0
    except DAColorError as e:
        print(f"✗ {e}")
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main_cli())
