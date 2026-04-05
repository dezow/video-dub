"""
SVG Component Library for Micro-Learning YouTube illustrations.
Style: hand-drawn stick figures on beige paper, infographic doodle.

Usage:
    from svg_library.components import Scene, StickFigure, Brain, TextBox, Arrow, CheckList
    scene = Scene(1280, 720)
    scene.add(StickFigure(x=300, y=400, pose="standing", emotion="happy"))
    scene.add(Brain(x=300, y=250, state="active"))
    scene.add(TextBox(x=700, y=200, text="DOPAMINE", style="highlight"))
    svg = scene.render()
"""
import math
import random
from dataclasses import dataclass, field
from typing import Optional


# ── Hand-drawn jitter engine ─────────────────────────────────────────
# All coordinates pass through jitter() to simulate hand-drawn lines

_JITTER_SEED = 42
_JITTER_AMOUNT = 1.8  # pixels of randomness


def _jitter_rng(seed_val):
    """Deterministic pseudo-random for consistent renders."""
    return random.Random(seed_val)


def jitter(val, seed=0, amount=None):
    """Add slight hand-drawn wobble to a coordinate."""
    amt = amount if amount is not None else _JITTER_AMOUNT
    rng = _jitter_rng(int(val * 1000) + seed)
    return val + rng.uniform(-amt, amt)


def jitter_path(points, seed=0):
    """Jitter a list of (x,y) tuples for hand-drawn look."""
    return [(jitter(x, seed + i), jitter(y, seed + i + 999))
            for i, (x, y) in enumerate(points)]


def hand_drawn_line(x1, y1, x2, y2, seed=0):
    """Generate a slightly wobbly SVG path between two points."""
    # Split into 3-4 segments with slight curve
    n_segs = 3
    pts = []
    for i in range(n_segs + 1):
        t = i / n_segs
        bx = x1 + (x2 - x1) * t
        by = y1 + (y2 - y1) * t
        if 0 < i < n_segs:
            bx = jitter(bx, seed + i * 7, 2.5)
            by = jitter(by, seed + i * 13, 2.5)
        pts.append((bx, by))
    d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    for p in pts[1:]:
        d += f" L {p[0]:.1f} {p[1]:.1f}"
    return d


def hand_drawn_circle(cx, cy, r, seed=0, segments=12):
    """Generate a slightly wobbly circle path."""
    pts = []
    for i in range(segments):
        angle = 2 * math.pi * i / segments
        px = cx + (r + jitter(0, seed + i, r * 0.06)) * math.cos(angle)
        py = cy + (r + jitter(0, seed + i + 50, r * 0.06)) * math.sin(angle)
        pts.append((px, py))
    d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(1, len(pts)):
        # Quadratic bezier between points for smoothness
        mid_x = (pts[i - 1][0] + pts[i][0]) / 2
        mid_y = (pts[i - 1][1] + pts[i][1]) / 2
        d += f" Q {pts[i - 1][0]:.1f} {pts[i - 1][1]:.1f} {mid_x:.1f} {mid_y:.1f}"
    # Close
    mid_x = (pts[-1][0] + pts[0][0]) / 2
    mid_y = (pts[-1][1] + pts[0][1]) / 2
    d += f" Q {pts[-1][0]:.1f} {pts[-1][1]:.1f} {mid_x:.1f} {mid_y:.1f} Z"
    return d


def hand_drawn_rect(x, y, w, h, seed=0):
    """Hand-drawn rectangle path."""
    corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    corners = jitter_path(corners, seed)
    d = f"M {corners[0][0]:.1f} {corners[0][1]:.1f}"
    for c in corners[1:]:
        d += f" L {c[0]:.1f} {c[1]:.1f}"
    d += " Z"
    return d


# ── Color palette ────────────────────────────────────────────────────

COLORS = {
    "ink": "#2a2a2a",
    "ink_light": "#555555",
    "red": "#d94040",
    "green": "#2d9e5b",
    "yellow_bg": "#f5d060",
    "yellow_text": "#8a6d00",
    "blue": "#4a8fd4",
    "orange": "#e8843c",
    "bg": "#f5f0e3",
    "bg_dark": "#e8e0cf",
    "white": "#fefefe",
    "gray": "#aaaaaa",
    "pink": "#e85d8a",
}


# ── SVG Filters (paper texture, hand-drawn feel) ────────────────────

PAPER_FILTER = """
<filter id="paper" x="-5%" y="-5%" width="110%" height="110%">
  <feTurbulence type="fractalNoise" baseFrequency="0.65" numOctaves="3" result="noise" seed="2"/>
  <feColorMatrix in="noise" type="saturate" values="0" result="grayNoise"/>
  <feBlend in="SourceGraphic" in2="grayNoise" mode="multiply" result="textured"/>
  <feComponentTransfer in="textured">
    <feFuncA type="linear" slope="1" intercept="0"/>
  </feComponentTransfer>
</filter>
<filter id="rough" x="-2%" y="-2%" width="104%" height="104%">
  <feTurbulence type="turbulence" baseFrequency="0.03" numOctaves="2" result="turbulence" seed="5"/>
  <feDisplacementMap in="SourceGraphic" in2="turbulence" scale="1.5" xChannelSelector="R" yChannelSelector="G"/>
</filter>
"""

FONT_STYLE = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Caveat:wght@400;700&amp;family=Patrick+Hand&amp;display=swap');
  .hand { font-family: 'Patrick Hand', 'Caveat', cursive, sans-serif; }
  .hand-bold { font-family: 'Caveat', 'Patrick Hand', cursive, sans-serif; font-weight: 700; }
</style>
"""


# ── Scene container ──────────────────────────────────────────────────

class Scene:
    def __init__(self, width=1280, height=720):
        self.width = width
        self.height = height
        self.elements = []
        self.bg_color = COLORS["bg"]
        self._seed_counter = 0

    def _next_seed(self):
        self._seed_counter += 1
        return self._seed_counter * 31

    def add(self, element):
        element._seed = self._next_seed()
        self.elements.append(element)
        return self

    def render(self) -> str:
        inner = "\n".join(e.render() for e in self.elements)
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}"
     width="{self.width}" height="{self.height}">
<defs>
{PAPER_FILTER}
{FONT_STYLE}
</defs>
<!-- Paper background -->
<rect width="{self.width}" height="{self.height}" fill="{self.bg_color}" filter="url(#paper)"/>
<!-- Subtle grid dots -->
<pattern id="dots" x="0" y="0" width="40" height="40" patternUnits="userSpaceOnUse">
  <circle cx="20" cy="20" r="0.5" fill="{COLORS['bg_dark']}" opacity="0.5"/>
</pattern>
<rect width="{self.width}" height="{self.height}" fill="url(#dots)" opacity="0.3"/>
<!-- Content -->
<g filter="url(#rough)">
{inner}
</g>
</svg>"""

    def save(self, path: str):
        from pathlib import Path
        Path(path).write_text(self.render(), encoding="utf-8")


# ── Stick Figure ─────────────────────────────────────────────────────

POSES = {
    "standing": {"body_angle": 0, "left_arm": -40, "right_arm": 40,
                 "left_leg": -12, "right_leg": 12},
    "happy": {"body_angle": 0, "left_arm": -120, "right_arm": -60,
              "left_leg": -12, "right_leg": 12},
    "thumbs_up": {"body_angle": 0, "left_arm": -30, "right_arm": -130,
                  "left_leg": -10, "right_leg": 10},
    "confused": {"body_angle": 5, "left_arm": -50, "right_arm": 60,
                 "left_leg": -15, "right_leg": 10},
    "slumped": {"body_angle": 15, "left_arm": 20, "right_arm": 30,
                "left_leg": -10, "right_leg": 15},
    "sitting": {"body_angle": 0, "left_arm": -30, "right_arm": 30,
                "left_leg": 70, "right_leg": 80},
    "sitting_cross": {"body_angle": 0, "left_arm": -20, "right_arm": 20,
                      "left_leg": 60, "right_leg": -60},
    "lying": {"body_angle": 80, "left_arm": 30, "right_arm": -30,
              "left_leg": 5, "right_leg": -5},
    "running": {"body_angle": -15, "left_arm": -100, "right_arm": 60,
                "left_leg": -50, "right_leg": 40},
    "jumping": {"body_angle": 0, "left_arm": -140, "right_arm": -40,
                "left_leg": -30, "right_leg": 30},
}

EMOTIONS = {
    "neutral": {"eyes": "dots", "mouth": "line", "extras": []},
    "happy": {"eyes": "arcs_up", "mouth": "smile", "extras": []},
    "sad": {"eyes": "dots", "mouth": "frown", "extras": ["tear"]},
    "stressed": {"eyes": "wide", "mouth": "zigzag", "extras": ["sweat"]},
    "angry": {"eyes": "slant_down", "mouth": "frown_tight", "extras": []},
    "confused": {"eyes": "uneven", "mouth": "squiggle", "extras": ["question"]},
    "sleepy": {"eyes": "half", "mouth": "small_o", "extras": ["zzz"]},
    "excited": {"eyes": "stars", "mouth": "open_smile", "extras": ["sparkle"]},
    "zen": {"eyes": "closed", "mouth": "gentle_smile", "extras": []},
    "terrified": {"eyes": "wide", "mouth": "open_o", "extras": ["sweat", "sweat"]},
}


@dataclass
class StickFigure:
    x: float = 400
    y: float = 450  # foot position
    scale: float = 1.0
    pose: str = "standing"
    emotion: str = "neutral"
    color: str = "ink"
    line_width: float = 3.0
    _seed: int = 0
    label: str = ""

    def render(self) -> str:
        s = self.scale
        c = COLORS.get(self.color, self.color)
        lw = self.line_width
        pose = POSES.get(self.pose, POSES["standing"])
        emo = EMOTIONS.get(self.emotion, EMOTIONS["neutral"])
        seed = self._seed

        # Body proportions (from foot up)
        head_r = 22 * s
        body_len = 65 * s
        limb_len = 45 * s
        arm_len = 40 * s

        # Positions
        body_angle_rad = math.radians(pose["body_angle"])
        foot_y = self.y
        hip_x = self.x + math.sin(body_angle_rad) * body_len * 0.1
        hip_y = foot_y - limb_len
        shoulder_x = hip_x + math.sin(body_angle_rad) * body_len
        shoulder_y = hip_y - body_len
        head_x = shoulder_x + math.sin(body_angle_rad) * head_r * 0.5
        head_y = shoulder_y - head_r - 5 * s

        parts = [f'<g id="stickfig-{seed}">']

        # Legs
        for leg_angle, side in [(pose["left_leg"], -1), (pose["right_leg"], 1)]:
            rad = math.radians(leg_angle)
            foot_x = hip_x + math.sin(rad) * limb_len
            fy = hip_y + math.cos(rad) * limb_len
            d = hand_drawn_line(hip_x, hip_y, foot_x, fy, seed + side * 100)
            parts.append(f'  <path d="{d}" stroke="{c}" stroke-width="{lw}" fill="none" stroke-linecap="round"/>')

        # Body
        d = hand_drawn_line(hip_x, hip_y, shoulder_x, shoulder_y, seed + 200)
        parts.append(f'  <path d="{d}" stroke="{c}" stroke-width="{lw}" fill="none" stroke-linecap="round"/>')

        # Arms
        for arm_angle, side in [(pose["left_arm"], -1), (pose["right_arm"], 1)]:
            rad = math.radians(arm_angle)
            hand_x = shoulder_x + math.sin(rad) * arm_len * side
            hand_y = shoulder_y - math.cos(rad) * arm_len
            d = hand_drawn_line(shoulder_x, shoulder_y, hand_x, hand_y, seed + side * 300)
            parts.append(f'  <path d="{d}" stroke="{c}" stroke-width="{lw}" fill="none" stroke-linecap="round"/>')

            # Thumbs up indicator
            if self.pose == "thumbs_up" and side == 1:
                parts.append(f'  <path d="{hand_drawn_line(hand_x, hand_y, hand_x, hand_y - 12*s, seed+400)}" stroke="{c}" stroke-width="{lw+1}" fill="none" stroke-linecap="round"/>')

        # Head
        head_path = hand_drawn_circle(head_x, head_y, head_r, seed + 500)
        parts.append(f'  <path d="{head_path}" stroke="{c}" stroke-width="{lw}" fill="{COLORS["bg"]}"/>')

        # Face
        parts.append(self._render_face(head_x, head_y, head_r, s, emo, seed))

        # Emotion extras
        for extra in emo["extras"]:
            parts.append(self._render_extra(extra, head_x, head_y, head_r, s, seed))

        # Label below feet
        if self.label:
            parts.append(f'  <text x="{self.x}" y="{foot_y + 20*s}" text-anchor="middle" '
                         f'class="hand" font-size="{14*s}" fill="{c}">{self.label}</text>')

        parts.append('</g>')
        return "\n".join(parts)

    def _render_face(self, cx, cy, r, s, emo, seed):
        parts = []
        eye_y = cy - r * 0.15
        eye_spread = r * 0.35
        mouth_y = cy + r * 0.35

        # Eyes
        eye_type = emo["eyes"]
        for side in [-1, 1]:
            ex = cx + eye_spread * side
            if eye_type == "dots":
                parts.append(f'<circle cx="{jitter(ex, seed)}" cy="{jitter(eye_y, seed+1)}" r="{2.5*s}" fill="{COLORS["ink"]}"/>')
            elif eye_type == "arcs_up":
                parts.append(f'<path d="M {ex-4*s} {eye_y} Q {ex} {eye_y-6*s} {ex+4*s} {eye_y}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="none"/>')
            elif eye_type == "wide":
                parts.append(f'<circle cx="{ex}" cy="{eye_y}" r="{4*s}" stroke="{COLORS["ink"]}" stroke-width="{1.5*s}" fill="{COLORS["white"]}"/>')
                parts.append(f'<circle cx="{ex}" cy="{eye_y}" r="{2*s}" fill="{COLORS["ink"]}"/>')
            elif eye_type == "half":
                parts.append(f'<path d="M {ex-4*s} {eye_y} L {ex+4*s} {eye_y}" stroke="{COLORS["ink"]}" stroke-width="{2*s}"/>')
            elif eye_type == "closed":
                parts.append(f'<path d="M {ex-4*s} {eye_y+1*s} Q {ex} {eye_y-3*s} {ex+4*s} {eye_y+1*s}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="none"/>')
            elif eye_type == "stars":
                parts.append(f'<text x="{ex}" y="{eye_y+3*s}" text-anchor="middle" font-size="{10*s}" fill="{COLORS["yellow_bg"]}">★</text>')
            elif eye_type == "slant_down":
                parts.append(f'<path d="M {ex-4*s} {eye_y-2*s*side} L {ex+4*s} {eye_y+2*s*side}" stroke="{COLORS["ink"]}" stroke-width="{2.5*s}"/>')
                parts.append(f'<circle cx="{ex}" cy="{eye_y+2*s}" r="{2*s}" fill="{COLORS["ink"]}"/>')
            elif eye_type == "uneven":
                if side == -1:
                    parts.append(f'<circle cx="{ex}" cy="{eye_y}" r="{2.5*s}" fill="{COLORS["ink"]}"/>')
                else:
                    parts.append(f'<circle cx="{ex}" cy="{eye_y-2*s}" r="{3.5*s}" stroke="{COLORS["ink"]}" stroke-width="{1.5*s}" fill="{COLORS["white"]}"/>')
                    parts.append(f'<circle cx="{ex+1*s}" cy="{eye_y-2*s}" r="{1.5*s}" fill="{COLORS["ink"]}"/>')

        # Mouth
        mouth_type = emo["mouth"]
        mx = cx
        if mouth_type == "line":
            parts.append(f'<path d="{hand_drawn_line(mx-5*s, mouth_y, mx+5*s, mouth_y, seed+700)}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="none"/>')
        elif mouth_type == "smile":
            parts.append(f'<path d="M {mx-7*s} {mouth_y-2*s} Q {mx} {mouth_y+8*s} {mx+7*s} {mouth_y-2*s}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="none"/>')
        elif mouth_type == "open_smile":
            parts.append(f'<path d="M {mx-8*s} {mouth_y-2*s} Q {mx} {mouth_y+12*s} {mx+8*s} {mouth_y-2*s}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="{COLORS["ink"]}"/>')
        elif mouth_type == "frown":
            parts.append(f'<path d="M {mx-6*s} {mouth_y+3*s} Q {mx} {mouth_y-5*s} {mx+6*s} {mouth_y+3*s}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="none"/>')
        elif mouth_type == "frown_tight":
            parts.append(f'<path d="M {mx-5*s} {mouth_y+2*s} Q {mx} {mouth_y-3*s} {mx+5*s} {mouth_y+2*s}" stroke="{COLORS["ink"]}" stroke-width="{2.5*s}" fill="none"/>')
        elif mouth_type == "zigzag":
            parts.append(f'<path d="M {mx-6*s} {mouth_y} L {mx-2*s} {mouth_y+3*s} L {mx+2*s} {mouth_y-2*s} L {mx+6*s} {mouth_y+2*s}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="none"/>')
        elif mouth_type == "small_o":
            parts.append(f'<ellipse cx="{mx}" cy="{mouth_y+1*s}" rx="{3*s}" ry="{4*s}" stroke="{COLORS["ink"]}" stroke-width="{1.5*s}" fill="{COLORS["bg"]}"/>')
        elif mouth_type == "open_o":
            parts.append(f'<ellipse cx="{mx}" cy="{mouth_y+2*s}" rx="{5*s}" ry="{7*s}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="{COLORS["ink"]}"/>')
        elif mouth_type == "squiggle":
            parts.append(f'<path d="M {mx-5*s} {mouth_y} Q {mx-2*s} {mouth_y-3*s} {mx} {mouth_y+1*s} Q {mx+2*s} {mouth_y+4*s} {mx+5*s} {mouth_y}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="none"/>')
        elif mouth_type == "gentle_smile":
            parts.append(f'<path d="M {mx-5*s} {mouth_y} Q {mx} {mouth_y+5*s} {mx+5*s} {mouth_y}" stroke="{COLORS["ink"]}" stroke-width="{2*s}" fill="none"/>')

        return "\n".join(parts)

    def _render_extra(self, extra, cx, cy, r, s, seed):
        if extra == "sweat":
            sx = cx + r + 5 * s
            sy = cy - r * 0.3
            return f'<path d="M {sx} {sy} Q {sx+3*s} {sy+8*s} {sx} {sy+12*s}" stroke="{COLORS["blue"]}" stroke-width="{1.5*s}" fill="none"/>'
        elif extra == "tear":
            tx = cx - r * 0.35
            ty = cy + r * 0.1
            return f'<path d="M {tx} {ty} L {tx-2*s} {ty+8*s} Q {tx} {ty+12*s} {tx+2*s} {ty+8*s} Z" fill="{COLORS["blue"]}" opacity="0.7"/>'
        elif extra == "question":
            return f'<text x="{cx+r+10*s}" y="{cy-r}" class="hand-bold" font-size="{20*s}" fill="{COLORS["orange"]}">?</text>'
        elif extra == "zzz":
            zx = cx + r + 5 * s
            zy = cy - r
            return (f'<text x="{zx}" y="{zy}" class="hand" font-size="{10*s}" fill="{COLORS["gray"]}">z</text>'
                    f'<text x="{zx+8*s}" y="{zy-10*s}" class="hand" font-size="{13*s}" fill="{COLORS["gray"]}">z</text>'
                    f'<text x="{zx+18*s}" y="{zy-22*s}" class="hand" font-size="{16*s}" fill="{COLORS["gray"]}">Z</text>')
        elif extra == "sparkle":
            sx = cx + r + 8 * s
            sy = cy - r - 5 * s
            return (f'<text x="{sx}" y="{sy}" font-size="{14*s}" fill="{COLORS["yellow_bg"]}">✦</text>'
                    f'<text x="{sx-r*2}" y="{sy+5*s}" font-size="{10*s}" fill="{COLORS["yellow_bg"]}">✦</text>')
        return ""


# ── Brain ────────────────────────────────────────────────────────────

@dataclass
class Brain:
    x: float = 400
    y: float = 200
    scale: float = 1.0
    state: str = "neutral"  # neutral, active, stressed, off, glow
    label: str = ""
    _seed: int = 0

    def render(self) -> str:
        s = self.scale
        cx, cy = self.x, self.y
        seed = self._seed
        c = COLORS["ink"]

        state_colors = {
            "neutral": (COLORS["bg_dark"], COLORS["ink"]),
            "active": ("#d4edda", COLORS["green"]),
            "stressed": ("#fdd", COLORS["red"]),
            "off": ("#ddd", COLORS["gray"]),
            "glow": ("#fff8dc", COLORS["yellow_bg"]),
        }
        fill_c, accent = state_colors.get(self.state, state_colors["neutral"])

        # Brain shape (two hemispheres with folds)
        w = 40 * s
        h = 35 * s
        parts = [f'<g id="brain-{seed}">']

        # Outer brain shape
        brain_d = (f"M {cx} {cy-h} "
                   f"C {cx+w*0.6} {cy-h*1.1} {cx+w} {cy-h*0.3} {cx+w*0.85} {cy+h*0.3} "
                   f"C {cx+w*0.7} {cy+h*0.9} {cx+w*0.2} {cy+h} {cx} {cy+h*0.8} "
                   f"C {cx-w*0.2} {cy+h} {cx-w*0.7} {cy+h*0.9} {cx-w*0.85} {cy+h*0.3} "
                   f"C {cx-w} {cy-h*0.3} {cx-w*0.6} {cy-h*1.1} {cx} {cy-h} Z")
        parts.append(f'  <path d="{brain_d}" stroke="{c}" stroke-width="{2.5*s}" fill="{fill_c}"/>')

        # Central fold
        fold_d = f"M {cx} {cy-h*0.8} C {cx+3*s} {cy-h*0.2} {cx-3*s} {cy+h*0.2} {cx} {cy+h*0.7}"
        parts.append(f'  <path d="{fold_d}" stroke="{c}" stroke-width="{1.5*s}" fill="none"/>')

        # Left folds
        for i, yoff in enumerate([-0.3, 0.15]):
            fx = cx - w * 0.45
            fy = cy + h * yoff
            fold = f"M {fx+15*s} {fy-5*s} Q {fx-5*s} {fy} {fx+15*s} {fy+8*s}"
            parts.append(f'  <path d="{fold}" stroke="{c}" stroke-width="{1.2*s}" fill="none"/>')

        # Right folds
        for i, yoff in enumerate([-0.25, 0.2]):
            fx = cx + w * 0.45
            fy = cy + h * yoff
            fold = f"M {fx-15*s} {fy-5*s} Q {fx+5*s} {fy} {fx-15*s} {fy+8*s}"
            parts.append(f'  <path d="{fold}" stroke="{c}" stroke-width="{1.2*s}" fill="none"/>')

        # State-specific decorations
        if self.state == "active":
            for i in range(5):
                angle = math.radians(i * 72 - 90)
                sx = cx + (w + 12 * s) * math.cos(angle)
                sy = cy + (h + 10 * s) * math.sin(angle)
                ex = cx + (w + 22 * s) * math.cos(angle)
                ey = cy + (h + 18 * s) * math.sin(angle)
                parts.append(f'  <line x1="{sx}" y1="{sy}" x2="{ex}" y2="{ey}" '
                             f'stroke="{COLORS["yellow_bg"]}" stroke-width="{2*s}" stroke-linecap="round"/>')
        elif self.state == "stressed":
            parts.append(f'  <text x="{cx+w+5*s}" y="{cy-h}" class="hand-bold" font-size="{18*s}" fill="{COLORS["red"]}">!</text>')
            parts.append(f'  <text x="{cx-w-15*s}" y="{cy-h+5*s}" class="hand-bold" font-size="{14*s}" fill="{COLORS["red"]}">!</text>')
        elif self.state == "glow":
            parts.append(f'  <ellipse cx="{cx}" cy="{cy}" rx="{w+15*s}" ry="{h+12*s}" '
                         f'fill="{COLORS["yellow_bg"]}" opacity="0.25"/>')

        if self.label:
            parts.append(f'  <text x="{cx}" y="{cy+h+20*s}" text-anchor="middle" '
                         f'class="hand-bold" font-size="{15*s}" fill="{accent}">{self.label}</text>')

        parts.append('</g>')
        return "\n".join(parts)


# ── Text elements ────────────────────────────────────────────────────

@dataclass
class TextBox:
    x: float = 500
    y: float = 300
    text: str = "TEXTE"
    style: str = "highlight"  # highlight, label, title, subtitle, red, green
    font_size: float = 28
    rotation: float = 0
    _seed: int = 0

    def render(self) -> str:
        seed = self._seed
        styles = {
            "highlight": (COLORS["yellow_bg"], COLORS["ink"], True),
            "label": ("none", COLORS["ink"], False),
            "title": ("none", COLORS["ink"], False),
            "subtitle": ("none", COLORS["ink_light"], False),
            "red": ("#f5c5c5", COLORS["red"], True),
            "green": ("#c5e8d0", COLORS["green"], True),
        }
        bg, fg, has_box = styles.get(self.style, styles["label"])

        parts = []
        rot = f' transform="rotate({self.rotation} {self.x} {self.y})"' if self.rotation else ""

        if has_box:
            # Estimate text width — use 0.62 per char for system sans-serif (wider than cursive)
            tw = len(self.text) * self.font_size * 0.62
            th = self.font_size * 1.4
            rx = self.x - tw / 2 - 12
            ry = self.y - th + 2
            box_d = hand_drawn_rect(rx, ry, tw + 24, th + 10, seed)
            parts.append(f'<path d="{box_d}" fill="{bg}" stroke="{fg}" stroke-width="2"{rot}/>')

        font_class = "hand-bold" if self.style in ("highlight", "title", "red", "green") else "hand"
        parts.append(f'<text x="{self.x}" y="{self.y}" text-anchor="middle" '
                     f'class="{font_class}" font-size="{self.font_size}" fill="{fg}"{rot}>{self.text}</text>')

        return "\n".join(parts)


# ── Arrow ────────────────────────────────────────────────────────────

@dataclass
class Arrow:
    x1: float = 300
    y1: float = 300
    x2: float = 500
    y2: float = 300
    color: str = "ink"
    width: float = 2.5
    label: str = ""
    _seed: int = 0

    def render(self) -> str:
        c = COLORS.get(self.color, self.color)
        d = hand_drawn_line(self.x1, self.y1, self.x2, self.y2, self._seed)

        # Arrowhead
        angle = math.atan2(self.y2 - self.y1, self.x2 - self.x1)
        a_len = 12
        a1_x = self.x2 - a_len * math.cos(angle - 0.4)
        a1_y = self.y2 - a_len * math.sin(angle - 0.4)
        a2_x = self.x2 - a_len * math.cos(angle + 0.4)
        a2_y = self.y2 - a_len * math.sin(angle + 0.4)

        parts = [
            f'<path d="{d}" stroke="{c}" stroke-width="{self.width}" fill="none" stroke-linecap="round"/>',
            f'<polygon points="{self.x2},{self.y2} {a1_x:.1f},{a1_y:.1f} {a2_x:.1f},{a2_y:.1f}" fill="{c}"/>',
        ]
        if self.label:
            mx = (self.x1 + self.x2) / 2
            my = (self.y1 + self.y2) / 2 - 12
            parts.append(f'<text x="{mx}" y="{my}" text-anchor="middle" class="hand" '
                         f'font-size="14" fill="{c}">{self.label}</text>')
        return "\n".join(parts)


# ── CheckList ────────────────────────────────────────────────────────

@dataclass
class CheckList:
    x: float = 600
    y: float = 200
    items: list = field(default_factory=list)  # list of (text, checked: bool)
    font_size: float = 20
    spacing: float = 36
    _seed: int = 0

    def render(self) -> str:
        parts = []
        for i, (text, checked) in enumerate(self.items):
            iy = self.y + i * self.spacing
            # Check or X
            if checked:
                mark_c = COLORS["green"]
                mark = "✓"
            else:
                mark_c = COLORS["red"]
                mark = "✗"
            parts.append(f'<text x="{self.x}" y="{iy}" class="hand-bold" font-size="{self.font_size+4}" '
                         f'fill="{mark_c}">{mark}</text>')
            parts.append(f'<text x="{self.x + 30}" y="{iy}" class="hand" font-size="{self.font_size}" '
                         f'fill="{COLORS["ink"]}">{text}</text>')
        return "\n".join(parts)


# ── Icon elements ────────────────────────────────────────────────────

@dataclass
class Icon:
    x: float = 400
    y: float = 400
    icon_type: str = "phone"  # phone, clock, bed, sun, cloud, lightning, checkmark, xmark, coffee, book
    scale: float = 1.0
    color: str = "ink"
    crossed: bool = False
    _seed: int = 0

    def render(self) -> str:
        s = self.scale
        c = COLORS.get(self.color, self.color)
        cx, cy = self.x, self.y
        parts = []

        if self.icon_type == "phone":
            rd = hand_drawn_rect(cx - 10 * s, cy - 18 * s, 20 * s, 36 * s, self._seed)
            parts.append(f'<path d="{rd}" stroke="{c}" stroke-width="{2*s}" fill="{COLORS["bg_dark"]}"/>')
            parts.append(f'<circle cx="{cx}" cy="{cy+12*s}" r="{2.5*s}" stroke="{c}" stroke-width="{1.5*s}" fill="none"/>')
        elif self.icon_type == "clock":
            cp = hand_drawn_circle(cx, cy, 18 * s, self._seed)
            parts.append(f'<path d="{cp}" stroke="{c}" stroke-width="{2*s}" fill="{COLORS["white"]}"/>')
            parts.append(f'<line x1="{cx}" y1="{cy}" x2="{cx}" y2="{cy-12*s}" stroke="{c}" stroke-width="{2*s}" stroke-linecap="round"/>')
            parts.append(f'<line x1="{cx}" y1="{cy}" x2="{cx+9*s}" y2="{cy+3*s}" stroke="{c}" stroke-width="{2*s}" stroke-linecap="round"/>')
        elif self.icon_type == "sun":
            cp = hand_drawn_circle(cx, cy, 12 * s, self._seed)
            parts.append(f'<path d="{cp}" stroke="{COLORS["yellow_bg"]}" stroke-width="{2*s}" fill="{COLORS["yellow_bg"]}"/>')
            for i in range(8):
                angle = math.radians(i * 45)
                sx = cx + 16 * s * math.cos(angle)
                sy = cy + 16 * s * math.sin(angle)
                ex = cx + 24 * s * math.cos(angle)
                ey = cy + 24 * s * math.sin(angle)
                parts.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{COLORS["yellow_bg"]}" stroke-width="{2*s}" stroke-linecap="round"/>')
        elif self.icon_type == "cloud":
            parts.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{22*s}" ry="{14*s}" fill="{COLORS["gray"]}" stroke="{c}" stroke-width="{1.5*s}"/>')
            parts.append(f'<ellipse cx="{cx-12*s}" cy="{cy+2*s}" rx="{14*s}" ry="{10*s}" fill="{COLORS["gray"]}" stroke="{c}" stroke-width="{1.5*s}"/>')
            parts.append(f'<ellipse cx="{cx+10*s}" cy="{cy+3*s}" rx="{16*s}" ry="{11*s}" fill="{COLORS["gray"]}" stroke="{c}" stroke-width="{1.5*s}"/>')
        elif self.icon_type == "coffee":
            rd = hand_drawn_rect(cx - 10 * s, cy - 12 * s, 20 * s, 24 * s, self._seed)
            parts.append(f'<path d="{rd}" stroke="{c}" stroke-width="{2*s}" fill="{COLORS["bg_dark"]}"/>')
            # Steam
            for i in range(3):
                sx = cx - 6 * s + i * 6 * s
                parts.append(f'<path d="M {sx} {cy-14*s} Q {sx+3*s} {cy-22*s} {sx} {cy-28*s}" stroke="{COLORS["gray"]}" stroke-width="{1.5*s}" fill="none"/>')
        elif self.icon_type == "book":
            parts.append(f'<path d="M {cx-15*s} {cy-12*s} L {cx} {cy-8*s} L {cx+15*s} {cy-12*s} L {cx+15*s} {cy+12*s} L {cx} {cy+16*s} L {cx-15*s} {cy+12*s} Z" stroke="{c}" stroke-width="{2*s}" fill="{COLORS["bg_dark"]}"/>')
            parts.append(f'<line x1="{cx}" y1="{cy-8*s}" x2="{cx}" y2="{cy+16*s}" stroke="{c}" stroke-width="{1.5*s}"/>')

        # Red cross-out
        if self.crossed:
            d1 = hand_drawn_line(cx - 20 * s, cy - 20 * s, cx + 20 * s, cy + 20 * s, self._seed + 900)
            d2 = hand_drawn_line(cx + 20 * s, cy - 20 * s, cx - 20 * s, cy + 20 * s, self._seed + 901)
            parts.append(f'<path d="{d1}" stroke="{COLORS["red"]}" stroke-width="{3*s}" fill="none"/>')
            parts.append(f'<path d="{d2}" stroke="{COLORS["red"]}" stroke-width="{3*s}" fill="none"/>')

        return "\n".join(parts)


# ── Divider / separator ──────────────────────────────────────────────

@dataclass
class Divider:
    """Vertical or horizontal divider line, optionally with a lightning bolt."""
    x: float = 640
    y1: float = 50
    y2: float = 670
    style: str = "line"  # line, lightning, dashed
    color: str = "ink_light"
    _seed: int = 0

    def render(self) -> str:
        c = COLORS.get(self.color, self.color)
        if self.style == "lightning":
            mid = (self.y1 + self.y2) / 2
            d = (f"M {self.x} {self.y1} L {self.x+8} {mid-20} L {self.x-8} {mid+10} "
                 f"L {self.x+5} {mid+30} L {self.x} {self.y2}")
            return f'<path d="{d}" stroke="{COLORS["yellow_bg"]}" stroke-width="3" fill="none"/>'
        elif self.style == "dashed":
            return f'<line x1="{self.x}" y1="{self.y1}" x2="{self.x}" y2="{self.y2}" stroke="{c}" stroke-width="1.5" stroke-dasharray="8 6"/>'
        else:
            d = hand_drawn_line(self.x, self.y1, self.x, self.y2, self._seed)
            return f'<path d="{d}" stroke="{c}" stroke-width="1.5" fill="none"/>'
