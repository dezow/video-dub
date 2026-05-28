"""Dure Réalité / Belles Années Jadis — v16 composite renderer (LOCKED).

Reconstruction from the lost inline heredoc that produced the original 10
composites in commit 42cb195 (May 25 2026). Constants + visual reference from:
- memory/dure_realite_resume_state.md
- The original committed PNG (de_gaulle_ch1.png etc.)
- The session summary

This file MUST live in git. Never put rendering logic in a heredoc again.

Layout spec (1080×1920 vertical 9:16, Channel 1 seamless dark):

  Title (Y=65, 90px, Poppins Bold, white)
    - 3 lines max, left-aligned at margin_x=60
    - Accent word(s) painted in red bordeaux #C03030 (no shadow — strategy A)
    - Trait blanc séparateur below
  Items (start at title_bottom + 80)
    Item 1 :
      - Carré numéroté 110px outline white, "1" centered
      - Head red (base+16 = ~60px) at x=188 (after big marker)
      - Body white (base = ~36px) at x=128 (column normale), FULL width
      - 2 lignes minimum
    Items 2-3-4 :
      - Carré numéroté 50px outline white, "2"/"3"/"4" centered
      - Head red (base = ~44px) at x=128
      - Body white (base = ~36px) at x=128, 60% width
    Gap item 1 → item 2 = body_line_gap + 45 extra
  Name banner (Y=1670, H=90, full red bordeaux background)
    - "— {Name}" white 62px Poppins Bold, centered vertically
  Watermark (Y=H-80, signature_text yellow #FFD83A with shadow, centered)
  Background : focus=right, darken left half alpha 0.55, vignette 0.55
  Auto-fit : scale all item fonts uniformly down (floor 0.85)

Public API: render_v16(bg_path, script, da, out_path, base) → Path
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Locked constants (DO NOT CHANGE without user OK)
TITLE_TOP = 65
TITLE_FONT_SIZE = 90
TITLE_TO_ITEMS_GAP = 80
FIRST_TO_SECOND_EXTRA = 45
NAME_BANNER_Y = 1685       # 1670 + 15 (v4 drop)
NAME_BANNER_X_START = 540  # fallback if dynamic-fit fails (half of W=1080)
NAME_BANNER_PAD_TAB = 4    # banner starts N "spaces" before name text (~1 tab)
BANNER_FIXED_H = 90
NAME_FONT_SIZE = 62
FIRST_ITEM_BONUS = 18       # head size bonus on item 1 (v8: +2)
FIRST_ITEM_BODY_BONUS = 14  # body size bonus on item 1 (v8: +2)
FIRST_ITEM_BODY_DROP = 8    # extra Y drop on item 1 body
OTHER_ITEM_HEAD_BONUS = 6   # head size bonus on items 2-3-4 (v8: +2)
OTHER_ITEM_BODY_BONUS = 6   # body size bonus on items 2-3-4 (v8: +2)
MARKER_NUM_OTHER_BONUS = 8   # marker number bonus on items 2-3-4 (v12: +2 cumul)
MARKER_NUM_FIRST_BONUS = 11  # marker number bonus on item 1 (v12: +3 cumul)
TITLE_SEP_WIDTH = 2          # trait separator thickness (v12: 4 → 2, half thickness)
TITLE_SEP_LENGTH = 360       # trait separator length
TITLE_SEP_EXTRA_DROP = 5     # trait lowered by N px (v12)
SIGNATURE_BONUS = 2         # watermark @ font bonus (v9)
PURE_WHITE = (255, 255, 255)  # v10: title + name banner use ultra white, not cream
TITLE_SEP_DROP = 15         # lower the title separator line by N px
NAME_ALIGN = "right"        # "left" or "right" — name banner alignment
SCALE_FLOOR = 0.85
MS_FIRST = 110
MS_NORMAL = 50
TX_NORMAL = 128
TX_AFTER_BIG = 188

W = 1080
H = 1920


# ── Helpers ──────────────────────────────────────────────────────────────────
def _load_font(font_cfg: dict, base: Path, size_override: int | None = None):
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


def _measure(font, text: str) -> tuple[int, int]:
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _wrap(text: str, font, max_w: int) -> list[str]:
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


def _fit_to_canvas(bg: Image.Image, focus: str = "right") -> Image.Image:
    src_w, src_h = bg.size
    target_aspect = W / H
    src_aspect = src_w / src_h
    if src_aspect > target_aspect:
        new_w = int(src_h * target_aspect)
        if focus == "right":
            x0 = src_w - new_w
        elif focus == "left":
            x0 = 0
        else:
            x0 = (src_w - new_w) // 2
        bg = bg.crop((x0, 0, x0 + new_w, src_h))
    else:
        new_h = int(src_w / target_aspect)
        y0 = max(0, (src_h - new_h) // 3)
        bg = bg.crop((0, y0, src_w, y0 + new_h))
    return bg.resize((W, H), Image.LANCZOS)


def _apply_vignette(img: Image.Image, strength: float = 0.55) -> Image.Image:
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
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


def _darken_zone(img: Image.Image, box, alpha: float = 0.55) -> Image.Image:
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle(box, fill=(10, 6, 0, int(255 * alpha)))
    overlay = overlay.filter(ImageFilter.GaussianBlur(8))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


# ── Main renderer ────────────────────────────────────────────────────────────
def render_v16(
    bg_path: Path,
    script: dict,
    da: dict,
    out_path: Path,
    base: Path,
) -> Path:
    """Render a v16 Channel 1 composite. Returns out_path.

    script : {
      "title": ["CE QUE NOS", "GRANDS-PARENTS", "SAVAIENT DÉJÀ"],
      "title_accent_words": ["SAVAIENT"],
      "items": [
        {"head": "LA PAROLE DONNÉE VALAIT UN CONTRAT.",
         "body": "De Gaulle a tenu la sienne..."},
        ... 3 more items ...
      ],
      "name": "De Gaulle",   # for the bottom red banner "— De Gaulle"
      "focus": "right",      # optional, default right
    }
    """
    pal = da["palette"]
    fonts = da["fonts"]
    layout = da["layout"]
    margin_x = layout["margin_x"]

    # ── Background ────────────────────────────────────────────────────────
    bg = Image.open(bg_path).convert("RGB")
    bg = _fit_to_canvas(bg, focus=script.get("focus", "right"))
    bg = _apply_vignette(bg, strength=da.get("vignette_strength", 0.55))
    bg = _darken_zone(
        bg, (0, 0, int(W * da.get("text_zone_right_fraction", 0.50)), H),
        alpha=da.get("text_zone_alpha", 0.55),
    )

    img = bg.copy()
    draw = ImageDraw.Draw(img)

    title_color = PURE_WHITE                # v10: ultra white instead of cream #F4ECD7
    accent_color = _hex(pal["title_accent"])
    body_color = _hex(pal.get("body_on_dark", "#F4ECD7"))

    # ── Title (Y=65, 90px, no shadow strategy A) ──────────────────────────
    title_lines = script.get("title", [])
    accent_words = set(script.get("title_accent_words", []))
    title_font = _load_font(fonts["title"], base, size_override=TITLE_FONT_SIZE)
    y = TITLE_TOP
    space_w = _measure(title_font, " ")[0]
    title_bottom = y
    for line in title_lines:
        x = margin_x
        words = line.split()
        widths = [_measure(title_font, w)[0] for w in words]
        for i, word in enumerate(words):
            color = accent_color if word in accent_words else title_color
            draw.text((x, y), word, fill=color, font=title_font)
            x += widths[i] + space_w
        lh = _measure(title_font, "Mg")[1]
        y += lh + 8
        title_bottom = y
    # Trait blanc séparateur
    sep_y = title_bottom + 12 + TITLE_SEP_DROP + TITLE_SEP_EXTRA_DROP
    draw.line(
        [(margin_x, sep_y), (margin_x + TITLE_SEP_LENGTH, sep_y)],
        fill=title_color, width=TITLE_SEP_WIDTH,
    )
    y = sep_y + TITLE_TO_ITEMS_GAP

    # ── Items (auto-fit scale) ────────────────────────────────────────────
    items = script.get("items", [])
    max_y = NAME_BANNER_Y - 30  # leave space above banner
    available_h = max_y - y

    # Find best scale
    body_base = fonts["body"]["size_px"]
    head_base = fonts["body_emphasis"]["size_px"]
    head_first_size = head_base + FIRST_ITEM_BONUS
    body_first_size = body_base + FIRST_ITEM_BODY_BONUS
    head_other_size = head_base + OTHER_ITEM_HEAD_BONUS
    body_other_size = body_base + OTHER_ITEM_BODY_BONUS

    def measure_total(scale: float) -> int:
        """Compute total height needed for items at given scale."""
        total = 0
        hf_first = _load_font(fonts["body_emphasis"], base,
                              size_override=int(head_first_size * scale))
        hf_norm = _load_font(fonts["body_emphasis"], base,
                             size_override=int(head_other_size * scale))
        bf_first = _load_font(fonts["body"], base,
                              size_override=int(body_first_size * scale))
        bf_norm = _load_font(fonts["body"], base,
                             size_override=int(body_other_size * scale))
        for idx, item in enumerate(items):
            if idx == 0:
                head_max_w = W - TX_AFTER_BIG - margin_x
                body_max_w = W - TX_NORMAL - margin_x
                hf = hf_first
                bf = bf_first
            else:
                head_max_w = int(W * 0.60) - TX_NORMAL
                body_max_w = int(W * 0.60) - TX_NORMAL
                hf = hf_norm
                bf = bf_norm
            head = item.get("head", "").rstrip(".").rstrip()  # no trailing dot on red heads
            if fonts.get("body_emphasis", {}).get("uppercase"):
                head = head.upper()
            head_lines = _wrap(head, hf, head_max_w)
            # Item 1 head minimum 2 lines (force wrap if 1 line)
            if idx == 0 and len(head_lines) < 2 and len(head) > 0:
                # Force a split at the middle space
                words = head.split()
                if len(words) > 1:
                    mid = len(words) // 2
                    head_lines = [" ".join(words[:mid]), " ".join(words[mid:])]
            for ln in head_lines:
                total += _measure(hf, ln)[1] + 8
            total += 10 + (FIRST_ITEM_BODY_DROP if idx == 0 else 0)  # gap head/body (+drop on item 1)
            body = item.get("body", "")
            if body:
                body_lines = _wrap(body, bf, body_max_w)
                for ln in body_lines:
                    total += _measure(bf, ln)[1] + 6
            # Gap between items
            if idx == 0:
                total += layout.get("body_line_gap", 20) + FIRST_TO_SECOND_EXTRA
            else:
                total += layout.get("body_line_gap", 20) + 10
        return total

    scale = 1.0
    for _ in range(8):
        if measure_total(scale) <= available_h:
            break
        scale = max(SCALE_FLOOR, scale - 0.03)
        if scale == SCALE_FLOOR:
            break

    hf_first = _load_font(fonts["body_emphasis"], base,
                          size_override=int(head_first_size * scale))
    hf_norm = _load_font(fonts["body_emphasis"], base,
                         size_override=int(head_other_size * scale))
    bf_first = _load_font(fonts["body"], base,
                          size_override=int(body_first_size * scale))
    bf_norm = _load_font(fonts["body"], base,
                         size_override=int(body_other_size * scale))

    for idx, item in enumerate(items):
        is_first = (idx == 0)
        ms = MS_FIRST if is_first else MS_NORMAL
        head_x = TX_AFTER_BIG if is_first else TX_NORMAL
        body_x = TX_NORMAL
        head_max_w = (W - head_x - margin_x) if is_first else (int(W * 0.60) - TX_NORMAL)
        body_max_w = (W - body_x - margin_x) if is_first else (int(W * 0.60) - TX_NORMAL)
        hf = hf_first if is_first else hf_norm
        bf = bf_first if is_first else bf_norm

        # Marker square (outline + number centered)
        marker_y = y + 6
        draw.rectangle(
            [margin_x, marker_y, margin_x + ms, marker_y + ms],
            outline=title_color, width=4,
        )
        num_size = int(ms * 0.6) + (MARKER_NUM_FIRST_BONUS if is_first else MARKER_NUM_OTHER_BONUS)
        num_font = _load_font(fonts["title"], base, size_override=num_size)
        draw.text(
            (margin_x + ms / 2, marker_y + ms / 2),
            str(idx + 1),
            fill=title_color, font=num_font, anchor="mm",
        )

        # Head (red, after marker for item 1, normal column for others)
        head = item.get("head", "").rstrip(".").rstrip()  # no trailing dot on red heads (v5)
        if fonts.get("body_emphasis", {}).get("uppercase"):
            head = head.upper()
        head_lines = _wrap(head, hf, head_max_w)
        if is_first and len(head_lines) < 2 and len(head) > 0:
            words = head.split()
            if len(words) > 1:
                mid = len(words) // 2
                head_lines = [" ".join(words[:mid]), " ".join(words[mid:])]

        cur_y = y
        for ln in head_lines:
            draw.text((head_x, cur_y), ln, fill=accent_color, font=hf)
            cur_y += _measure(hf, ln)[1] + 8
        cur_y += 10 + (FIRST_ITEM_BODY_DROP if is_first else 0)

        # Body (white, normal column for both item 1 and items 2-3-4)
        body = item.get("body", "")
        if body:
            body_lines = _wrap(body, bf, body_max_w)
            for ln in body_lines:
                draw.text((body_x, cur_y), ln, fill=body_color, font=bf)
                cur_y += _measure(bf, ln)[1] + 6

        # Move y past the item — at least past the marker if smaller content
        end_y = max(cur_y, marker_y + ms + 10)
        if is_first:
            y = end_y + layout.get("body_line_gap", 20) + FIRST_TO_SECOND_EXTRA
        else:
            y = end_y + layout.get("body_line_gap", 20) + 10

    # ── Name banner (Y=1670, H=90, red bordeaux, dynamic width) ───────────
    name = script.get("name") or script.get("conclusion", "").lstrip("— ").strip()
    if name:
        banner_color = accent_color
        name_text = f"— {name}"  # v11: revert to original case
        name_font = _load_font(fonts["title"], base, size_override=NAME_FONT_SIZE)
        name_w, _ = _measure(name_font, name_text)
        tab_w = _measure(name_font, " ")[0] * NAME_BANNER_PAD_TAB  # ~1 tab

        if NAME_ALIGN == "right":
            # Name ends at (W - margin_x). Banner spans from (name_x - tab) to W.
            name_x_left = W - margin_x - name_w
            banner_x_start = max(0, name_x_left - tab_w)
            draw.rectangle(
                [banner_x_start, NAME_BANNER_Y, W, NAME_BANNER_Y + BANNER_FIXED_H],
                fill=banner_color,
            )
            draw.text(
                (W - margin_x, NAME_BANNER_Y + BANNER_FIXED_H / 2),
                name_text,
                fill=title_color, font=name_font, anchor="rm",
            )
        else:
            # Name starts at margin_x. Banner spans 0 → name_x_right + tab.
            name_x_right = margin_x + name_w
            banner_x_end = min(W, name_x_right + tab_w)
            draw.rectangle(
                [0, NAME_BANNER_Y, banner_x_end, NAME_BANNER_Y + BANNER_FIXED_H],
                fill=banner_color,
            )
            draw.text(
                (margin_x, NAME_BANNER_Y + BANNER_FIXED_H / 2),
                name_text,
                fill=title_color, font=name_font, anchor="lm",
            )

    # ── Watermark (signature_text, yellow, Y=H-80, centered) ──────────────
    watermark = da.get("signature_text", "@BellesAnnéesJadis")
    sig_size = fonts["signature"]["size_px"] + SIGNATURE_BONUS
    sig_font = _load_font(fonts["signature"], base, size_override=sig_size)
    wm_w, wm_h = _measure(sig_font, watermark)
    wm_y = H - 80
    wm_x = (W - wm_w) // 2
    # Drop shadow
    draw.text((wm_x + 2, wm_y + 2), watermark,
              fill=(40, 30, 0), font=sig_font)
    draw.text((wm_x, wm_y), watermark,
              fill=_hex(pal.get("watermark_yellow", "#FFD83A")),
              font=sig_font)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path
