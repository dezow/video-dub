"""Composite renderer — fond peinture cinematic + texte superposé.

Clone visuel @meninge / @risedzufe (audit 2026-05-23) :
- 1 image AI/painting de fond 1080×1920
- Personnage intégré dans la scène à DROITE (zone négative gauche)
- Texte superposé : titre haut + liste gauche + conclusion centrée + watermark bas
- Highlights mots-clés en rouge bordeaux
- Marqueurs ✅/❌ pour items positifs/négatifs

Public API :
    render_composite(bg_image, script, da, out_path) → Path
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent


def _load_font(font_cfg: dict, base: Path, size_override: int | None = None) -> ImageFont.FreeTypeFont:
    path = font_cfg["file"]
    p = Path(path)
    if not p.is_absolute():
        p = (base / p).resolve()
    size = size_override if size_override is not None else font_cfg["size_px"]
    font = ImageFont.truetype(str(p), size=size)
    wght = font_cfg.get("wght_axis")
    if wght is not None:
        try:
            font.set_variation_by_axes([wght])
        except Exception:
            pass
    return font


def _measure(font: ImageFont.FreeTypeFont, text: str) -> tuple[int, int]:
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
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


def _fit_to_canvas(bg: Image.Image, w: int, h: int, focus: str = "right") -> Image.Image:
    """Crop+scale bg image to (w,h) keeping `focus` side preserved.

    focus="right" : crop preserves the right side of the bg (where the
    character usually is). Suitable for paintings/AI gen with right-side
    composition.
    focus="center" : standard center-crop.
    focus="left" : crop preserves the left side.
    """
    src_w, src_h = bg.size
    target_aspect = w / h
    src_aspect = src_w / src_h
    if src_aspect > target_aspect:
        # source is wider — crop horizontally
        new_w = int(src_h * target_aspect)
        if focus == "right":
            x0 = src_w - new_w
        elif focus == "left":
            x0 = 0
        else:
            x0 = (src_w - new_w) // 2
        bg = bg.crop((x0, 0, x0 + new_w, src_h))
    else:
        # source is taller — crop vertically (favor center keeping faces)
        new_h = int(src_w / target_aspect)
        y0 = max(0, (src_h - new_h) // 3)  # bias slightly up to keep faces
        bg = bg.crop((0, y0, src_w, y0 + new_h))
    return bg.resize((w, h), Image.LANCZOS)


def _apply_vignette(img: Image.Image, strength: float = 0.45) -> Image.Image:
    """Add a soft vignette + warm grade for vintage feel."""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    # Radial bright center, dark edges
    cx, cy = w // 2, int(h * 0.55)
    max_r = int(((w**2 + h**2) ** 0.5) / 2)
    for r in range(max_r, 0, -8):
        a = int(255 * (1.0 - (r / max_r) ** 1.6))
        md.ellipse((cx - r, cy - r, cx + r, cy + r), fill=a)
    mask = mask.filter(ImageFilter.GaussianBlur(60))
    dark = Image.new("RGB", (w, h), (0, 0, 0))
    out = Image.composite(img, dark, mask)
    if strength < 1.0:
        out = Image.blend(img, out, strength)
    return out


def _darken_zone(img: Image.Image, box: tuple[int, int, int, int],
                 alpha: float = 0.35) -> Image.Image:
    """Darken a rectangular zone of `img` for text legibility.

    Returns a new RGB image. Soft feathered edges for clean blend.
    """
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle(box, fill=(10, 6, 0, int(255 * alpha)))
    # Light blur on edges
    overlay = overlay.filter(ImageFilter.GaussianBlur(8))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def _text_with_shadow(draw, xy, text, font, color, shadow_color=(0, 0, 0),
                      shadow_offset=(2, 2)):
    """Draw text with a soft drop shadow for legibility on AI backgrounds."""
    x, y = xy
    sx, sy = shadow_offset
    draw.text((x + sx, y + sy), text, fill=shadow_color, font=font)
    draw.text((x, y), text, fill=color, font=font)


def render_composite(
    bg_path: Path,
    script: dict,
    da: dict,
    out_path: Path,
    base: Path,
    *,
    apply_darken: bool = True,
    apply_vignette: bool = True,
) -> Path:
    """Composite a Dure Réalité card.

    Script shape (template == "composite_list") :
      {
        "template": "composite_list",
        "title": ["5 VÉRITÉS", "QUI BRISENT", "LA NAÏVETÉ"],
        "title_accent_words": ["BRISENT"],   # mots à styliser en rouge bordeaux
        "items": [
          {"polarity": "negative", "head": "Personne ne te sauvera.",
           "body": "C'est à toi de te lever et d'agir."},
          ...
        ],
        "conclusion": "Voilà ce que la vie t'apprend trop tard.",
        "watermark": "Abonnez-vous à notre chaîne",
        "focus": "right"   # côté où le perso est dans bg → crop le préservant
      }
    """
    W, H = 1080, 1920
    pal = da["palette"]
    layout = da["layout"]
    fonts = da["fonts"]

    bg = Image.open(bg_path).convert("RGB")
    if script.get("mirror_bg", False):
        bg = bg.transpose(Image.FLIP_LEFT_RIGHT)
    bg = _fit_to_canvas(bg, W, H, focus=script.get("focus", "right"))
    if apply_vignette:
        bg = _apply_vignette(bg, strength=da.get("vignette_strength", 0.45))

    # Per-script override on text zone width (when the AI bg has a wider/
    # narrower character than expected — manual visual calibration).
    text_zone_frac = float(
        script.get("text_zone_right_fraction_override")
        or da.get("text_zone_right_fraction", 0.62)
    )

    # Darken left zone (where text goes) for legibility — full height
    darken_alpha = da.get("text_zone_alpha", 0.35)
    if apply_darken and darken_alpha > 0:
        text_zone = (0, 0, int(W * text_zone_frac), H)
        bg = _darken_zone(bg, text_zone, alpha=darken_alpha)

    img = bg
    draw = ImageDraw.Draw(img)

    # ── Title ──
    title_font = _load_font(fonts["title"], base)
    title_lines = script["title"]
    accent_words = set(w.upper() for w in script.get("title_accent_words", []))
    text_max_w = int(W * text_zone_frac) - 2 * layout["margin_x"]
    y = layout["margin_top"]
    for line in title_lines:
        line_upper = line.upper() if fonts["title"].get("uppercase", True) else line
        # Render word-by-word so we can color accent words differently
        words = line_upper.split()
        # First measure full line width to center
        widths = [_measure(title_font, w)[0] for w in words]
        space_w = _measure(title_font, " ")[0]
        total_w = sum(widths) + space_w * (len(words) - 1)
        # Anchor text on the LEFT margin (not centered) for the Dure Réalité look
        x = layout["margin_x"]
        h_line = _measure(title_font, "Mg")[1]
        for i, word in enumerate(words):
            color = pal["title_accent"] if word in accent_words else pal["title_primary"]
            _text_with_shadow(draw, (x, y), word, title_font, color)
            x += widths[i] + space_w
        y += h_line + 12

    y += layout.get("title_to_body_gap", 50)

    # ── Items ──
    items = script.get("items", [])
    head_font = _load_font(fonts["body_emphasis"], base)
    body_font = _load_font(fonts["body"], base)
    marker_size = 38
    marker_style = pal.get("marker_positive", "none")
    use_numbered = marker_style == "numbered"
    use_markers = marker_style not in ("none", "numbered")
    marker_indent = (marker_size + 18) if (use_numbered or use_markers) else 0
    overflow_frac = 0.20
    body_max_w = int(W * (text_zone_frac + overflow_frac * (1 - text_zone_frac))) - 2 * layout["margin_x"] - marker_indent

    # Auto-fit: measure total content height, shrink fonts if overflow
    max_y = H - layout.get("margin_bottom", 200)
    available_h = max_y - y
    scale = 1.0
    for attempt in range(5):
        test_y = 0
        h_font_sz = int(fonts["body_emphasis"]["size_px"] * scale)
        b_font_sz = int(fonts["body"]["size_px"] * scale)
        t_head = _load_font(fonts["body_emphasis"], base, size_override=h_font_sz)
        t_body = _load_font(fonts["body"], base, size_override=b_font_sz)
        t_bmw = int(W * (text_zone_frac + overflow_frac * (1 - text_zone_frac))) - 2 * layout["margin_x"] - marker_indent
        for item in items:
            for ln in _wrap(item.get("head", ""), t_head, t_bmw):
                test_y += _measure(t_head, ln)[1] + 8
            test_y += 6
            for ln in _wrap(item.get("body", ""), t_body, t_bmw):
                test_y += _measure(t_body, ln)[1] + 6
            test_y += layout.get("body_line_gap", 20) + 10
        test_y += 80  # conclusion + margin
        if test_y <= available_h:
            break
        scale *= 0.9

    if scale < 1.0:
        head_font = _load_font(fonts["body_emphasis"], base,
                               size_override=int(fonts["body_emphasis"]["size_px"] * scale))
        body_font = _load_font(fonts["body"], base,
                               size_override=int(fonts["body"]["size_px"] * scale))
        body_max_w = int(W * (text_zone_frac + overflow_frac * (1 - text_zone_frac))) - 2 * layout["margin_x"] - marker_indent

    for idx, item in enumerate(items):
        mx = layout["margin_x"]
        if use_numbered:
            my = y + 10
            s = int(marker_size * 0.5)
            sx, sy = mx, my
            draw.rectangle([sx, sy, sx + s * 2, sy + s * 2],
                           outline="#F4ECD7", width=3)
            num_font = _load_font(fonts["title"], base, size_override=int(s * 1.4))
            draw.text((sx + s, sy + s), str(idx + 1),
                      fill="#F4ECD7", font=num_font, anchor="mm")

        text_x = mx + marker_indent
        head = item.get("head", "")
        if fonts.get("body_emphasis", {}).get("uppercase"):
            head = head.upper()
        head_lines = _wrap(head, head_font, body_max_w)
        for ln in head_lines:
            _text_with_shadow(draw, (text_x, y), ln, head_font, pal["title_accent"])
            y += _measure(head_font, ln)[1] + 8

        y += 6
        body = item.get("body", "")
        if body:
            body_lines = _wrap(body, body_font, body_max_w)
            for ln in body_lines:
                _text_with_shadow(draw, (text_x, y), ln, body_font,
                                  pal.get("body_on_dark", "#F4ECD7"))
                y += _measure(body_font, ln)[1] + 6
        y += layout.get("body_line_gap", 20) + 10

    # ── Conclusion (centered, bordeaux bold) ──
    conclusion = script.get("conclusion")
    if conclusion:
        y += 40
        concl_font_cfg = dict(fonts["body_emphasis"])
        concl_font_cfg["size_px"] = fonts["body_emphasis"]["size_px"] + 8
        concl_font = _load_font(concl_font_cfg, base)
        concl_lines = _wrap(conclusion, concl_font, body_max_w + 70)
        for ln in concl_lines:
            tw, th = _measure(concl_font, ln)
            cx = layout["margin_x"]
            _text_with_shadow(draw, (cx, y), ln, concl_font, pal["title_accent"])
            y += th + 8
        line_x = cx + 15
        line_w = min(tw + 20, body_max_w)
        draw.line([(line_x, y + 24), (line_x + line_w, y + 24)],
                  fill="#F4ECD7", width=8)
        y += 12

    watermark = da.get("signature_text", "@DureRéalité")
    sig_font = _load_font(fonts["signature"], base)
    wm_w, wm_h = _measure(sig_font, watermark)
    wm_y = H - wm_h - 50
    wm_x = (W - wm_w) // 2
    _text_with_shadow(draw, (wm_x, wm_y), watermark, sig_font,
                      pal.get("watermark_yellow", "#FFD83A"),
                      shadow_color=(40, 30, 0))

    # White border frame
    fw = da.get("frame_width", 0)
    if fw > 0:
        draw.rectangle([0, 0, W - 1, H - 1], outline=(255, 255, 255), width=fw)
        draw.rectangle([fw + 2, fw + 2, W - fw - 3, H - fw - 3],
                        outline=(255, 255, 255, 80), width=1)

    # Golden ornate frame overlay
    frame_path = da.get("frame_image")
    if frame_path:
        fp = Path(frame_path)
        if not fp.is_absolute():
            fp = (base / fp).resolve()
        if fp.exists():
            frame_raw = Image.open(fp).convert("RGBA")
            fw, fh = frame_raw.size
            border_l = int(fw * 0.065)
            border_t = int(fh * 0.055)
            inner_frame = frame_raw.crop((border_l, border_t, fw - border_l, fh - border_t))
            frame = inner_frame.resize((W, H), Image.LANCZOS)
            pad = 36
            shrunk = img.resize((W - 2 * pad, H - 2 * pad), Image.LANCZOS)
            canvas = Image.new("RGB", (W, H), (30, 20, 10))
            canvas.paste(shrunk, (pad, pad))
            canvas = canvas.convert("RGBA")
            canvas = Image.alpha_composite(canvas, frame)
            img = canvas.convert("RGB")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Render a Dure Réalité composite card")
    ap.add_argument("--project", default="dure_realite")
    ap.add_argument("--bg", required=True, help="Path to background image (painting or AI gen)")
    ap.add_argument("--script", required=True, help="Path to script JSON")
    ap.add_argument("--out", required=True, help="Output PNG path")
    args = ap.parse_args()

    base = ROOT / "projects" / args.project
    config = json.loads((base / "config.json").read_text())
    script = json.loads(Path(args.script).read_text())
    out = render_composite(Path(args.bg), script, config["da"], Path(args.out), base)
    print(f"✓ {out}")
