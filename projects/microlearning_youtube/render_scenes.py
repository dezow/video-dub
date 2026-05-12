#!/usr/bin/env python3
"""
Render micro-learning scenes using the SVG component library.
Generates one SVG + PNG per scene for the V02 dopamine script.

Usage:
    python render_scenes.py [--script v02_dopamine] [--png]
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from svg_library import COLORS, Arrow, Brain, CheckList, Divider, Icon, Scene, StickFigure, TextBox


def render_v02_dopamine(output_dir: Path):
    """Render all 7 scenes for V02 — dopamine episode."""
    output_dir.mkdir(parents=True, exist_ok=True)
    scenes = []

    # ── Scene 1: HOOK — slumped on couch, phone, no motivation ───────
    s1 = Scene(1280, 720)
    # Couch (simple rectangle)
    s1.add(
        TextBox(x=640, y=60, text="POURQUOI T'AS PLUS ENVIE DE RIEN", style="title", font_size=36)
    )
    # Slumped figure on "couch"
    s1.add(StickFigure(x=400, y=520, pose="slumped", emotion="sleepy", scale=1.4))
    s1.add(Icon(x=460, y=370, icon_type="phone", scale=1.3))
    # Surrounding dopamine traps
    s1.add(TextBox(x=200, y=200, text="TikTok", style="red", font_size=18))
    s1.add(TextBox(x=300, y=160, text="Netflix", style="red", font_size=18))
    s1.add(TextBox(x=170, y=270, text="🍕", style="label", font_size=24))
    # Right side: text
    s1.add(TextBox(x=900, y=300, text="TON CERVEAU", style="highlight", font_size=32))
    s1.add(TextBox(x=900, y=340, text="EST EN PANNE", style="highlight", font_size=32))
    s1.add(Arrow(x1=700, y1=400, x2=500, y2=420, color="red", label=""))
    scenes.append(("scene_01_hook", s1))

    # ── Scene 2: Brain dopamine comparison ───────────────────────────
    s2 = Scene(1280, 720)
    s2.add(
        TextBox(x=640, y=55, text="DOPAMINE FACILE vs DOPAMINE EFFORT", style="title", font_size=32)
    )
    s2.add(Divider(x=640, y1=90, y2=650, style="lightning"))

    # Left: dopamine facile (bad)
    s2.add(TextBox(x=320, y=130, text="DOPAMINE FACILE", style="red", font_size=24))
    s2.add(Brain(x=320, y=260, scale=1.2, state="stressed", label="SATURÉ"))
    s2.add(Icon(x=180, y=400, icon_type="phone", scale=1.1, color="red"))
    s2.add(TextBox(x=180, y=460, text="0.5 sec", style="label", font_size=16))
    s2.add(Icon(x=320, y=420, icon_type="coffee", scale=1.0, color="red"))
    s2.add(TextBox(x=460, y=460, text="instant", style="label", font_size=16))
    s2.add(
        StickFigure(x=320, y=600, pose="slumped", emotion="sleepy", scale=1.0, label="ZÉRO ÉNERGIE")
    )

    # Right: dopamine effort (good)
    s2.add(TextBox(x=960, y=130, text="DOPAMINE EFFORT", style="green", font_size=24))
    s2.add(Brain(x=960, y=260, scale=1.2, state="active", label="MOTIVÉ"))
    s2.add(Icon(x=880, y=420, icon_type="book", scale=1.1, color="green"))
    s2.add(TextBox(x=880, y=460, text="heures", style="label", font_size=16))
    s2.add(TextBox(x=1040, y=460, text="jours", style="label", font_size=16))
    s2.add(
        StickFigure(x=960, y=600, pose="happy", emotion="happy", scale=1.0, label="SATISFACTION")
    )
    scenes.append(("scene_02_explanation", s2))

    # ── Scene 3: Technique 1 — dopamine fast (phone in safe) ────────
    s3 = Scene(1280, 720)
    s3.add(TextBox(x=640, y=55, text="TECHNIQUE 1", style="label", font_size=20))
    s3.add(TextBox(x=640, y=100, text="JEÛNE DOPAMINE", style="highlight", font_size=38))

    # Phone being locked away
    s3.add(Icon(x=350, y=320, icon_type="phone", scale=1.8, crossed=True))
    s3.add(Arrow(x1=430, y1=320, x2=570, y2=320, color="ink", label="2 HEURES"))

    # Timer
    s3.add(Icon(x=700, y=280, icon_type="clock", scale=2.0, color="green"))
    s3.add(TextBox(x=700, y=370, text="2H", style="green", font_size=36))

    # Brain recovering
    s3.add(Brain(x=1000, y=300, scale=1.3, state="glow", label="RESET"))
    s3.add(StickFigure(x=1000, y=570, pose="standing", emotion="zen", scale=1.1))

    # Bottom note
    s3.add(
        TextBox(
            x=640,
            y=650,
            text="Ton cerveau va s'ennuyer → il va chercher de la VRAIE motivation",
            style="subtitle",
            font_size=18,
        )
    )
    scenes.append(("scene_03_technique1", s3))

    # ── Scene 4: Technique 2 — micro-victories staircase ────────────
    s4 = Scene(1280, 720)
    s4.add(TextBox(x=640, y=55, text="TECHNIQUE 2", style="label", font_size=20))
    s4.add(TextBox(x=640, y=100, text="MICRO-VICTOIRES", style="highlight", font_size=38))

    # Staircase with checkmarks
    steps = [
        (200, 550, "Range ton bureau"),
        (370, 470, "10 pompes"),
        (540, 390, "Écris 3 phrases"),
        (710, 310, "Lis 5 pages"),
        (880, 230, "Projet 30 min"),
    ]
    for i, (sx, sy, label) in enumerate(steps):
        s4.add(TextBox(x=sx + 60, y=sy + 15, text="✓", style="green", font_size=22))
        s4.add(TextBox(x=sx + 60, y=sy + 45, text=label, style="label", font_size=14))
        if i < len(steps) - 1:
            nx, ny = steps[i + 1][:2]
            s4.add(Arrow(x1=sx + 120, y1=sy, x2=nx, y2=ny + 20, color="green"))

    # Climbing figure
    s4.add(StickFigure(x=1050, y=280, pose="jumping", emotion="excited", scale=1.2))
    s4.add(TextBox(x=1050, y=170, text="BOULE DE NEIGE", style="green", font_size=20))

    # Brain with dopamine hits
    s4.add(Brain(x=1050, y=520, scale=0.9, state="active"))
    s4.add(TextBox(x=1050, y=600, text="Dopamine à chaque ✓", style="label", font_size=15))
    scenes.append(("scene_04_technique2", s4))

    # ── Scene 5: Technique 3 — just 2 minutes ───────────────────────
    s5 = Scene(1280, 720)
    s5.add(TextBox(x=640, y=55, text="TECHNIQUE 3", style="label", font_size=20))
    s5.add(TextBox(x=640, y=100, text="JUSTE 2 MINUTES", style="highlight", font_size=38))

    s5.add(Divider(x=640, y1=140, y2=620, style="dashed"))

    # Left: reluctant start
    s5.add(TextBox(x=320, y=170, text="AVANT", style="red", font_size=24))
    s5.add(StickFigure(x=320, y=420, pose="slumped", emotion="stressed", scale=1.2))
    s5.add(Icon(x=320, y=520, icon_type="clock", scale=1.2))
    s5.add(TextBox(x=320, y=570, text="2 min...", style="label", font_size=20))

    # Right: fully engaged
    s5.add(TextBox(x=960, y=170, text="APRÈS", style="green", font_size=24))
    s5.add(StickFigure(x=960, y=420, pose="happy", emotion="happy", scale=1.2))
    s5.add(TextBox(x=960, y=540, text="80% du temps", style="green", font_size=20))
    s5.add(TextBox(x=960, y=575, text="tu continues !", style="label", font_size=18))

    s5.add(Arrow(x1=500, y1=400, x2=780, y2=400, color="green", label="lancé !"))
    s5.add(
        TextBox(x=640, y=660, text="Le plus dur c'est de COMMENCER", style="subtitle", font_size=18)
    )
    scenes.append(("scene_05_technique3", s5))

    # ── Scene 6: Technique 4 — effort/reward balance ────────────────
    s6 = Scene(1280, 720)
    s6.add(TextBox(x=640, y=55, text="TECHNIQUE 4", style="label", font_size=20))
    s6.add(TextBox(x=640, y=100, text="EFFORT ↔ RÉCOMPENSE", style="highlight", font_size=38))

    # Balance visual: effort block then reward block
    blocks = [
        (150, 250, 200, 120, "TRAVAIL", "green", "45 min"),
        (400, 250, 120, 120, "PLAISIR", "orange", "15 min"),
        (570, 250, 200, 120, "TRAVAIL", "green", "45 min"),
        (820, 250, 120, 120, "PLAISIR", "orange", "15 min"),
    ]
    for bx, by, bw, bh, label, col, dur in blocks:
        color = COLORS.get(col, col)
        s6.add(
            TextBox(
                x=bx + bw // 2,
                y=by + bh // 2,
                text=label,
                style=col if col in ("green", "red") else "label",
                font_size=20,
            )
        )
        s6.add(
            TextBox(x=bx + bw // 2, y=by + bh // 2 + 30, text=dur, style="subtitle", font_size=16)
        )
        # Arrows between blocks
    s6.add(Arrow(x1=355, y1=310, x2=395, y2=310, color="ink"))
    s6.add(Arrow(x1=525, y1=310, x2=565, y2=310, color="ink"))
    s6.add(Arrow(x1=775, y1=310, x2=815, y2=310, color="ink"))

    # Brain learning
    s6.add(Brain(x=1100, y=280, scale=1.1, state="active"))
    s6.add(TextBox(x=1100, y=380, text="Cerveau apprend:", style="label", font_size=16))
    s6.add(TextBox(x=1100, y=405, text="EFFORT → PLAISIR", style="green", font_size=18))

    # Figure managing
    s6.add(StickFigure(x=640, y=580, pose="thumbs_up", emotion="happy", scale=1.2, label="TOI"))
    scenes.append(("scene_06_technique4", s6))

    # ── Scene 7: RECAP — checklist + happy brain ─────────────────────
    s7 = Scene(1280, 720)
    s7.add(TextBox(x=640, y=55, text="RÉCAP", style="title", font_size=40))

    s7.add(
        CheckList(
            x=150,
            y=170,
            items=[
                ("Jeûne dopamine 2H / jour", True),
                ("Micro-victoires (lancer la machine)", True),
                ("'Juste 2 minutes' (vaincre l'inertie)", True),
                ("Alterner effort ↔ récompense", True),
            ],
            font_size=22,
            spacing=50,
        )
    )

    # Happy brain
    s7.add(Brain(x=900, y=280, scale=1.8, state="active"))

    # Happy figure
    s7.add(StickFigure(x=900, y=580, pose="happy", emotion="excited", scale=1.4))

    # CTA
    s7.add(
        TextBox(
            x=640,
            y=680,
            text="ABONNE-TOI pour hacker ton cerveau chaque semaine !",
            style="highlight",
            font_size=22,
        )
    )
    scenes.append(("scene_07_recap", s7))

    # ── Render all ───────────────────────────────────────────────────
    for name, scene in scenes:
        svg_path = output_dir / f"{name}.svg"
        scene.save(str(svg_path))
        print(f"  SVG: {svg_path.name}")

    return [name for name, _ in scenes]


def svg_to_png(svg_dir: Path, names: list):
    """Convert SVGs to PNG using Inkscape or rsvg-convert."""
    for name in names:
        svg = svg_dir / f"{name}.svg"
        png = svg_dir / f"{name}.png"
        # Try rsvg-convert first (faster)
        try:
            subprocess.run(
                ["rsvg-convert", "-w", "1280", "-h", "720", str(svg), "-o", str(png)],
                check=True,
                capture_output=True,
            )
            print(f"  PNG: {png.name} ({png.stat().st_size // 1024}K)")
            continue
        except (FileNotFoundError, subprocess.CalledProcessError):
            pass
        # Fallback to Inkscape
        try:
            subprocess.run(
                [
                    "inkscape",
                    str(svg),
                    "--export-filename",
                    str(png),
                    "--export-width=1280",
                    "--export-height=720",
                ],
                check=True,
                capture_output=True,
            )
            print(f"  PNG: {png.name} ({png.stat().st_size // 1024}K)")
        except (FileNotFoundError, subprocess.CalledProcessError):
            print(f"  SKIP PNG (no converter): {name} — install rsvg-convert or inkscape")


def main():
    parser = argparse.ArgumentParser(description="Render micro-learning SVG scenes")
    parser.add_argument("--script", default="v02_dopamine", help="Script to render")
    parser.add_argument("--png", action="store_true", help="Also convert to PNG")
    args = parser.parse_args()

    output_dir = ROOT / "segments" / args.script

    print(f"Rendering {args.script}...")
    renderers = {
        "v02_dopamine": render_v02_dopamine,
    }
    render_fn = renderers.get(args.script)
    if not render_fn:
        print(f"No renderer for {args.script}. Available: {list(renderers.keys())}")
        return

    names = render_fn(output_dir)
    print(f"Generated {len(names)} SVGs in {output_dir}")

    if args.png:
        print("Converting to PNG...")
        svg_to_png(output_dir, names)


if __name__ == "__main__":
    main()
