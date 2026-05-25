"""PIL renderer — produit 1 carte statique 1080×1920 pour un short.

Pas d'animation : tout le texte est affiché d'un coup, le viewer lit
pendant la durée du short (typiquement 6-10s). Format observé sur
@PenséesP et @Merci-M (audit 2026-05-23).

Trois templates supportés :
    - list_numbered : liste 5-10 items (clone Merci-M)
    - comparison_table : 2 colonnes comparatives (clone PenséesP)
    - single_quote : une grande citation centrée

Le rendu prend en entrée :
    1. config DA (couleurs, fonts, layout) — `projects/<id>/config.json::da`
    2. script JSON spécifiant template + contenu
Et produit un PNG 1080×1920 RGB.

Public API :
    render_card(config_da, script, out_path) → Path
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent


def _resolve(p: str | Path, base: Path) -> Path:
    """Resolve relative paths against `base` (the project directory)."""
    p = Path(p)
    if p.is_absolute():
        return p
    return (base / p).resolve()


def _load_font(font_cfg: dict, base: Path, size_override: int | None = None) -> ImageFont.FreeTypeFont:
    """Load a font from config. Supports variable-font wght axis."""
    path = _resolve(font_cfg["file"], base)
    size = size_override if size_override is not None else font_cfg["size_px"]
    font = ImageFont.truetype(str(path), size=size)
    wght = font_cfg.get("wght_axis")
    if wght is not None:
        try:
            font.set_variation_by_axes([wght])
        except Exception:
            # Static font, no variable axis — ignore
            pass
    return font


def _measure(font: ImageFont.FreeTypeFont, text: str) -> tuple[int, int]:
    """Return (width, height) of `text` rendered with `font`."""
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """Split `text` into lines that fit within `max_w` pixels."""
    words = text.split()
    if not words:
        return []
    lines, current = [], words[0]
    for w in words[1:]:
        trial = current + " " + w
        if _measure(font, trial)[0] <= max_w:
            current = trial
        else:
            lines.append(current)
            current = w
    lines.append(current)
    return lines


def _fit_font_size(text: str, font_cfg: dict, base: Path, max_w: int,
                   max_h: int | None = None, min_size: int = 28) -> ImageFont.FreeTypeFont:
    """Try sizes from cfg.size_px down until text fits."""
    target_size = font_cfg["size_px"]
    for size in range(target_size, min_size - 1, -2):
        font = _load_font(font_cfg, base, size_override=size)
        if max_h is None:
            if _measure(font, text)[0] <= max_w:
                return font
        else:
            lines = _wrap_text(text, font, max_w)
            total_h = sum(_measure(font, ln)[1] for ln in lines) + (len(lines) - 1) * 12
            if total_h <= max_h:
                return font
    return _load_font(font_cfg, base, size_override=min_size)


def _draw_underline_swash(draw: ImageDraw.ImageDraw, cx: int, y: int, width: int, color: str) -> None:
    """Thin gilded line under the title — signature visuelle."""
    half = width // 2
    draw.rounded_rectangle(
        [cx - half, y, cx + half, y + 4],
        radius=2,
        fill=color,
    )


def _draw_diamond(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: str) -> None:
    """Small filled diamond used as signature ornament (Great Vibes has no ✦)."""
    s = size // 2
    draw.polygon(
        [(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)],
        fill=color,
    )


def _draw_signature(
    draw: ImageDraw.ImageDraw,
    canvas_w: int,
    y_center: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    color: str,
) -> None:
    """Render "Petit Sage" script + 2 ornament diamonds flanking.

    `text` is the script font text (e.g. "Petit Sage"). Diamonds drawn
    on left/right to avoid relying on font glyphs that aren't present.
    """
    tw, th = _measure(font, text)
    sig_x = (canvas_w - tw) // 2
    draw.text((sig_x, y_center - th // 2), text, fill=color, font=font)
    # Diamonds ~50 px from text edges, sized proportional to font height
    diamond_size = max(16, th // 4)
    margin = 60
    cy = y_center
    _draw_diamond(draw, sig_x - margin, cy, diamond_size, color)
    _draw_diamond(draw, sig_x + tw + margin, cy, diamond_size, color)


# ---------------------------------------------------------------------------
# Public renderers — un par template
# ---------------------------------------------------------------------------

def render_list_numbered(da: dict, script: dict, out_path: Path, base: Path) -> Path:
    """Render the 'list_numbered' template — clone visuel Merci-M.

    Two-pass layout : 1st pass measures total content height, 2nd pass
    centers vertically between top and signature.

    Script shape :
        {
          "template": "list_numbered",
          "title": ["10 HABITUDES SILENCIEUSES", "qui détruisent lentement", "votre santé"],
          "title_accent_line": 0,          # index of line styled in title_accent color
          "items": ["Boire du café avant l'eau.", "Sauter l'exposition au soleil.", ...],
          "items_emphasis_word": ["Boire", "Sauter", ...],  # optional, mot à mettre en bold
          "closing_quote": "Les petites habitudes quotidiennes façonnent...",
          "signature": "Petit Sage"             # optional override
        }
    """
    W, H = 1080, 1920
    pal = da["palette"]
    layout = da["layout"]
    fonts = da["fonts"]

    img = Image.new("RGB", (W, H), pal["background"])
    draw = ImageDraw.Draw(img)

    # ── Title block (measure first) ──
    title_lines = script["title"]
    title_accent_line = script.get("title_accent_line", 0)
    title_renderables: list[tuple[ImageFont.FreeTypeFont, str, str, int, int]] = []
    for i, line in enumerate(title_lines):
        line_str = line.upper() if fonts["title"].get("uppercase", True) else line
        fitted = _fit_font_size(
            line_str, fonts["title"], base,
            max_w=W - 2 * layout["margin_x"],
            min_size=46,
        )
        w, h = _measure(fitted, line_str)
        color = pal["title_accent"] if i == title_accent_line else pal["title_primary"]
        title_renderables.append((fitted, line_str, color, w, h))
    title_h = sum(h for _, _, _, _, h in title_renderables) + 12 * (len(title_renderables) - 1)
    if da.get("title_decoration", {}).get("type") == "underline_swash":
        title_h += 40

    # ── Items (Poppins Bold for numbers — lining figures + same as PM canon) ──
    items = script["items"]
    emph_words = script.get("items_emphasis_word", [None] * len(items))
    body_font = _load_font(fonts["body"], base)
    body_emph_font = _load_font(fonts["body_emphasis"], base)
    # Use the title font (Poppins Bold) at a smaller size for the numbers.
    # This gives crisp lining digits like Merci-M, not oldstyle serif figures.
    num_font_cfg = dict(fonts["title"])
    num_font_cfg["size_px"] = max(36, fonts["body"]["size_px"] - 4)
    num_font = _load_font(num_font_cfg, base)
    item_indent = 80  # space between number column and text
    line_h_typical = max(_measure(body_font, "Mg")[1], _measure(num_font, "9")[1])
    items_h = len(items) * (line_h_typical + layout["body_line_gap"])

    # ── Closing quote (measure) ──
    closing_h = 0
    closing_lines: list[str] = []
    if script.get("closing_quote"):
        italic_font = _load_font(fonts["body_italic"], base)
        closing_lines = _wrap_text(script["closing_quote"], italic_font,
                                   max_w=W - 2 * layout["margin_x"] - 40)
        closing_h = layout["body_section_gap"]
        for ln in closing_lines:
            closing_h += _measure(italic_font, ln)[1] + 10

    # ── Total content height ──
    title_to_body = layout["title_to_body_gap"]
    total_h = title_h + title_to_body + items_h + closing_h

    # ── Vertical centering: place block centered between top margin and signature line ──
    available_top = layout["margin_top"]
    available_bottom = layout["signature_y"] - 80  # 80px breathing above signature
    block_top = available_top + max(0, (available_bottom - available_top - total_h) // 2)
    y = block_top

    # ── Render title ──
    for fitted, line_str, color, w, h in title_renderables:
        cx = (W - w) // 2
        draw.text((cx, y), line_str, fill=color, font=fitted)
        y += h + 12
    if da.get("title_decoration", {}).get("type") == "underline_swash":
        _draw_underline_swash(draw, W // 2, y + 14, width=200, color=pal["title_accent"])
        y += 40
    y += title_to_body

    # ── Render items ──
    text_x = layout["margin_x"] + item_indent
    num_x = layout["margin_x"] + 20
    for i, (item_text, emph) in enumerate(zip(items, emph_words), 1):
        num_str = f"{i}."
        # Anchor number baseline with body text baseline
        nw, nh = _measure(num_font, num_str)
        bh = _measure(body_font, "Mg")[1]
        # Visually align number's baseline with body's baseline
        num_y_offset = max(0, bh - nh)
        draw.text((num_x, y + num_y_offset // 2), num_str, fill=pal["body"], font=num_font)
        if emph and item_text.startswith(emph):
            rest = item_text[len(emph):]
            ew, eh = _measure(body_emph_font, emph)
            draw.text((text_x, y), emph, fill=pal["body"], font=body_emph_font)
            draw.text((text_x + ew, y), rest, fill=pal["body"], font=body_font)
            line_h = max(eh, _measure(body_font, rest)[1] if rest else 0)
        else:
            draw.text((text_x, y), item_text, fill=pal["body"], font=body_font)
            line_h = _measure(body_font, item_text)[1]
        y += line_h + layout["body_line_gap"]

    # ── Closing italic quote ──
    if closing_lines:
        y += layout["body_section_gap"] - layout["body_line_gap"]
        italic_font = _load_font(fonts["body_italic"], base)
        for ln in closing_lines:
            w, h = _measure(italic_font, ln)
            cx = (W - w) // 2
            draw.text((cx, y), ln, fill=pal["body"], font=italic_font)
            y += h + 10

    # ── Signature with drawn diamonds ──
    sig_text = script.get("signature") or "Petit Sage"
    sig_font = _load_font(fonts["signature"], base)
    _draw_signature(draw, W, layout["signature_y"], sig_text, sig_font, pal["signature"])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


def render_comparison_table(da: dict, script: dict, out_path: Path, base: Path) -> Path:
    """Render the 'comparison_table' template — clone visuel PenséesP.

    Script shape :
        {
          "template": "comparison_table",
          "title": "DEUX TYPES DE FEMMES",
          "sections": [
            {"label": "FEMME CÉLIBATAIRE",
             "rows": [
               {"prefix": "À 23 ans —", "highlight": "tous les garçons la veulent."},
               ...
             ]},
            ...
          ],
          "closing_question": "Selon vous, quelle est la clé pour..."
        }
    """
    W, H = 1080, 1920
    pal = da["palette"]
    layout = da["layout"]
    fonts = da["fonts"]

    img = Image.new("RGB", (W, H), pal["background"])
    draw = ImageDraw.Draw(img)

    title_font = _load_font(fonts["title"], base)
    body_font = _load_font(fonts["body"], base)
    body_emph_font = _load_font(fonts["body_emphasis"], base)
    italic_font = _load_font(fonts["body_italic"], base)

    title = script["title"]
    if fonts["title"].get("uppercase", True):
        title = title.upper()
    title_font_fit = _fit_font_size(
        title, fonts["title"], base,
        max_w=W - 2 * layout["margin_x"],
    )
    w, h = _measure(title_font_fit, title)
    y = layout["margin_top"]
    draw.text(((W - w) // 2, y), title, fill=pal["title_accent"], font=title_font_fit)
    y += h + 12
    _draw_underline_swash(draw, W // 2, y + 14, width=180, color=pal["title_accent"])
    y += 50

    for section in script.get("sections", []):
        label = section["label"]
        if fonts["title"].get("uppercase", True):
            label = label.upper()
        lab_font = _load_font(fonts["title"], base, size_override=46)
        lw, lh = _measure(lab_font, label)
        draw.text((layout["margin_x"], y), label, fill=pal["title_accent"], font=lab_font)
        y += lh + 24
        for row in section.get("rows", []):
            prefix = row.get("prefix", "")
            hi = row.get("highlight", "")
            full = (prefix + " " + hi).strip()
            lines = _wrap_text(full, body_font, max_w=W - 2 * layout["margin_x"])
            for ln in lines:
                # Render prefix in body color, highlight in accent
                if prefix and ln.startswith(prefix):
                    pw, ph = _measure(body_font, prefix)
                    draw.text((layout["margin_x"], y), prefix, fill=pal["body"], font=body_font)
                    rest = ln[len(prefix):].lstrip()
                    if rest:
                        draw.text((layout["margin_x"] + pw + 8, y), rest,
                                  fill=pal["emphasis"], font=body_emph_font)
                else:
                    draw.text((layout["margin_x"], y), ln,
                              fill=pal["emphasis"], font=body_emph_font)
                y += _measure(body_font, ln)[1] + 10
            y += 8
        y += layout["body_section_gap"]

    if script.get("closing_question"):
        y += 20
        q_lines = _wrap_text(script["closing_question"], italic_font,
                             max_w=W - 2 * layout["margin_x"])
        for ln in q_lines:
            w, h = _measure(italic_font, ln)
            draw.text((layout["margin_x"], y), ln, fill=pal["body"], font=italic_font)
            y += h + 8

    sig_text = script.get("signature") or da.get("signature_text", "✦  Petit Sage  ✦")
    sig_font = _load_font(fonts["signature"], base)
    w, h = _measure(sig_font, sig_text)
    draw.text(((W - w) // 2, layout["signature_y"]), sig_text,
              fill=pal["signature"], font=sig_font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


def render_single_quote(da: dict, script: dict, out_path: Path, base: Path) -> Path:
    """Render a single large quote with attribution.

    Script shape :
        {
          "template": "single_quote",
          "quote": "Le silence est la réponse des sages.",
          "attribution": "— Marc Aurèle, Pensées pour moi-même"
        }
    """
    W, H = 1080, 1920
    pal = da["palette"]
    layout = da["layout"]
    fonts = da["fonts"]

    img = Image.new("RGB", (W, H), pal["background"])
    draw = ImageDraw.Draw(img)

    quote = script["quote"]
    quote_font_cfg = dict(fonts["body_emphasis"])
    quote_font_cfg["size_px"] = 88  # large
    quote_font = _fit_font_size(
        quote, quote_font_cfg, base,
        max_w=W - 2 * layout["margin_x"],
        max_h=900,
        min_size=42,
    )
    quote_lines = _wrap_text(quote, quote_font, max_w=W - 2 * layout["margin_x"])
    line_heights = [_measure(quote_font, ln)[1] for ln in quote_lines]
    block_h = sum(line_heights) + (len(quote_lines) - 1) * 16
    y = (H - block_h) // 2 - 100
    for ln, lh in zip(quote_lines, line_heights):
        w, _ = _measure(quote_font, ln)
        draw.text(((W - w) // 2, y), ln, fill=pal["body"], font=quote_font)
        y += lh + 16

    if script.get("attribution"):
        attr = script["attribution"]
        attr_font = _load_font(fonts["body_italic"], base)
        w, h = _measure(attr_font, attr)
        draw.text(((W - w) // 2, y + 40), attr, fill=pal["highlight"], font=attr_font)

    sig_text = script.get("signature") or da.get("signature_text", "✦  Petit Sage  ✦")
    sig_font = _load_font(fonts["signature"], base)
    w, h = _measure(sig_font, sig_text)
    draw.text(((W - w) // 2, layout["signature_y"]), sig_text,
              fill=pal["signature"], font=sig_font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

_DISPATCH = {
    "list_numbered": render_list_numbered,
    "comparison_table": render_comparison_table,
    "single_quote": render_single_quote,
}


def render_card(da: dict, script: dict, out_path: Path, base: Path) -> Path:
    """Dispatch to the renderer matching `script.template`."""
    template = script.get("template", "list_numbered")
    if template not in _DISPATCH:
        raise ValueError(f"Unknown template: {template}. Available: {list(_DISPATCH)}")
    return _DISPATCH[template](da, script, out_path, base)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Render a Petit Sage card")
    ap.add_argument("--project", default="petit_sage")
    ap.add_argument("--script", required=True, help="Path to script JSON")
    ap.add_argument("--out", required=True, help="Output PNG path")
    args = ap.parse_args()

    base = ROOT / "projects" / args.project
    config = json.loads((base / "config.json").read_text())
    script = json.loads(Path(args.script).read_text())
    out = render_card(config["da"], script, Path(args.out), base)
    print(f"✓ {out}")
