"""Generate 10 thumbnail variants for v03_anxiete (5 positive + 5 negative).

Pattern matches v02 strategy (UPLOAD_v02_dopamine.md A-J table) — same 3-line
shape, middle line highlighted in accent rectangle, scene image on right half.
Uses the existing `render()` from generate_youtube_thumbnails.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, "/media/adam/ssd1to/ClaudeCode_video-dub")
from scripts.generators.generate_youtube_thumbnails import render, FONTS_DIR

EP = "v03_anxiete"
FONT = FONTS_DIR / "Poppins-Bold.ttf"

from shared.da_canon import da_accent_hex
DA = da_accent_hex()  # always #FF6A00 (PLAYBOOK §DA — no alarm variant)

# (suffix, image_shot, [line1, LINE2_HIGHLIGHT, line3], accent, bias)
# Accent : ALWAYS the canon DA. The negative tone is carried by the TEXT, not by color.
VARIANTS = [
    # ── 5 POSITIVE (identity flatter + reframe + neuroscience flex) ────────
    # All 10 use v02_dopamine shot 90 Klein F (stick figure smiling + finger pointing
    # = confident "I know" identity flatter). Copied into v03 segments as
    # `_thumb_right_v02_shot90.png` so render() finds it via SEGMENTS/ep/scene_shot.
    ("a_pos_idflatter",   "_thumb_right_v02_shot90.png", ["Tu penses trop",       "C'EST PAS TOI",       "ton cerveau te piège"],     "#FF6A00", "counter-intuitive identity"),
    ("b_pos_curiosity",   "_thumb_right_v02_shot90.png", ["3h du matin",          "T'ARRÊTES PAS",       "voilà pourquoi"],            "#FF6A00", "curiosity gap"),
    ("c_pos_authority",   "_thumb_right_v02_shot90.png", ["5 techniques neuro",   "VALIDÉES STANFORD",   "pour stopper l'overthinking"],"#FF6A00", "autorité + listicle"),
    ("d_pos_transformation","_thumb_right_v02_shot90.png", ["90 secondes",        "MENTAL CALME",        "méthode Navy SEALs"],        "#FF6A00", "transformation rapide + autorité"),
    ("e_pos_identity",    "_thumb_right_v02_shot90.png", ["T'es pas anxieux",     "T'ES HYPERVIGILANT",  "(c'est un don)"],            "#FF6A00", "identity flatter ultra"),

    # ── 5 NEGATIVE (alarm + brutal honesty + listicle warning) ─────────────
    ("f_neg_brutal",      "_thumb_right_v02_shot90.png", ["5 signes brutaux",     "QUE TU PANIQUES",     "(et tu l'ignores)"],         "#FF6A00", "brutal-honesty listicle"),
    ("g_neg_loss",        "_thumb_right_v02_shot90.png", ["Tu perds 3h",          "DE SOMMEIL/NUIT",     "à cause de ça"],             "#FF6A00", "loss aversion + stat"),
    ("h_neg_threat",      "_thumb_right_v02_shot90.png", ["Ton amygdale",         "40% PLUS RÉACTIVE",   "(et tu le sens)"],            "#FF6A00", "neuro-threat stat"),
    ("i_neg_warning",     "_thumb_right_v02_shot90.png", ["Ce que tu fais",       "AGGRAVE TON ANXIÉTÉ", "(et tu le savais pas)"],     "#FF6A00", "reveal + warning"),
    ("j_neg_binary",      "_thumb_right_v02_shot90.png", ["Y'a 2 cerveaux",       "LE TIEN FAIT QUOI ?", "(test brutal)"],              "#FF6A00", "identité binaire + brutal"),
]

print(f"[v03-thumbs] generating {len(VARIANTS)} variants for {EP}\n")
out_dir = Path("/media/adam/ssd1to/ClaudeCode_video-dub/projects/microlearning_youtube/output") / EP / "thumbnails_v3final"
out_dir.mkdir(parents=True, exist_ok=True)

n = 0
for suffix, scene_shot, lines, accent, bias in VARIANTS:
    try:
        p = render(EP, scene_shot, lines, FONT,
                   accent_hex=accent,
                   variant="v3_multi",  # arbitrary subdir name
                   out_name=f"{EP}_{suffix}")
        # render() writes to PREVIEW/variants/v3_multi/assets/thumbnails/<out_name>.png
        # Move/copy to output/<ep>/thumbnails_v3final/ for clean UPLOAD pack
        import shutil
        dst = out_dir / p.name
        shutil.copy2(p, dst)
        print(f"  ✓ {suffix:<22} [{bias}] → {dst.name}")
        n += 1
    except FileNotFoundError as e:
        print(f"  ✗ {suffix}: {e}")
    except Exception as e:
        print(f"  ✗ {suffix}: {type(e).__name__}: {e}")

print(f"\n[v03-thumbs] {n}/{len(VARIANTS)} generated → {out_dir}")
