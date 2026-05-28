"""Generate 50 composites (10 figures × 5 red-text strategies) + A/B viewer page."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont, ImageFilter
from shared.shorts.composite_card_renderer import (
    _fit_to_canvas, _apply_vignette, _darken_zone,
    _text_with_shadow, _load_font, _measure, _wrap,
)

PROJECT = ROOT / "projects/dure_realite"
STRAT = PROJECT / "_strategies/B_flux2"
OUT = PROJECT / "demos/ab_test"
OUT.mkdir(parents=True, exist_ok=True)

CONFIG = json.loads((PROJECT / "config.json").read_text())
DA = CONFIG["da"]
W, H = 1080, 1920

FIGURES = [
    {
        "id": "de_gaulle", "bg": "bg_v52_de_gaulle_v2.png",
        "title": ["CE QUE NOS", "GRANDS-PARENTS", "SAVAIENT DÉJÀ"],
        "accent": ["SAVAIENT"],
        "items": [
            ("TA PAROLE, C'EST TON HONNEUR.", "Pas besoin de contrat. Un homme qui tient sa parole vaut plus qu'un papier signé."),
            ("LE TRAVAIL NE MENT JAMAIS.", "Pas de raccourci. La sueur est le seul investissement sans risque."),
            ("TOUT LE MONDE N'EST PAS TON AMI.", "Ceux qui sourient devant toi et parlent dans ton dos, ils ont toujours existé."),
            ("ON JUGE UN HOMME À SES ACTES.", "Pas à ses promesses. Pas à ses excuses."),
        ],
        "conclusion": "— De Gaulle",
    },
    {
        "id": "platon", "bg": "bg_v13_platon.png",
        "title": ["LES ANCIENS", "AVAIENT TOUT", "COMPRIS"],
        "accent": ["COMPRIS"],
        "items": [
            ("LES APPARENCES TROMPENT TOUJOURS.", "Ceux qui brillent en public sont souvent vides en privé."),
            ("UN VRAI LEADER PENSE AVANT D'AGIR.", "Aujourd'hui tout le monde parle, personne ne réfléchit."),
            ("LA FOULE A TOUJOURS TORT.", "Si tout le monde est d'accord, méfie-toi."),
            ("LE SAVOIR REND LIBRE, PAS RICHE.", "On a oublié ça. Nos anciens le savaient."),
        ],
        "conclusion": "— Platon",
    },
    {
        "id": "marc_aurele", "bg": "bg_v5_marc_aurele.png",
        "title": ["5 VÉRITÉS", "QU'ON REFUSE", "D'ENTENDRE"],
        "accent": ["REFUSE"],
        "items": [
            ("PERSONNE NE VIENDRA TE SAUVER.", "C'est à toi d'agir. Le secours qu'on attend n'arrive jamais."),
            ("LE SILENCE ENSEIGNE PLUS QUE LES MOTS.", "Observe. Tu apprendras ce que personne ne dira jamais."),
            ("L'HONNÊTETÉ COÛTE DES AMIS.", "Les bons resteront. Les autres n'ont jamais compté."),
            ("LE RESPECT NE SE DEMANDE PAS.", "Il s'inspire par ce que tu es, pas par ce que tu réclames."),
        ],
        "conclusion": "— Marc Aurèle",
    },
    {
        "id": "nietzsche", "bg": "bg_v6_nietzsche.png",
        "title": ["CE QUI NE", "TE TUE PAS", "TE FORGE"],
        "accent": ["FORGE"],
        "items": [
            ("LA DOULEUR EST UN PROFESSEUR.", "Elle enseigne ce que le confort ne montrera jamais."),
            ("LES FAIBLES SUIVENT, LES FORTS CRÉENT.", "Arrête d'attendre la permission de vivre ta vie."),
            ("LE CHAOS EST NÉCESSAIRE.", "Il faut porter du chaos en soi pour enfanter une étoile."),
            ("TA SOLITUDE EST TA FORCE.", "Ceux qui marchent seuls avancent plus loin."),
        ],
        "conclusion": "— Nietzsche",
    },
    {
        "id": "freud", "bg": "bg_v7_freud.png",
        "title": ["TON ESPRIT", "TE MENT", "CHAQUE JOUR"],
        "accent": ["MENT"],
        "items": [
            ("TU TE MENS À TOI-MÊME.", "Tes excuses sont des mécanismes de défense, pas des raisons."),
            ("TES PEURS PARLENT PLUS QUE TES RÊVES.", "Ce que tu évites révèle ce que tu désires vraiment."),
            ("LE PASSÉ TE CONTRÔLE EN SILENCE.", "Ce que tu n'affrontes pas te gouverne."),
            ("LA VÉRITÉ LIBÈRE, LE DÉNI ENCHAÎNE.", "Accepter qui tu es, c'est le premier pas."),
        ],
        "conclusion": "— Freud",
    },
    {
        "id": "voltaire", "bg": "bg_v46_voltaire_v5.png",
        "title": ["ON N'A JAMAIS", "AUTANT PARLÉ", "POUR RIEN DIRE"],
        "accent": ["RIEN"],
        "items": [
            ("L'OPINION N'EST PAS LA VÉRITÉ.", "Ce que tout le monde répète n'est pas forcément vrai."),
            ("LE DOUTE EST LE DÉBUT DE LA SAGESSE.", "Celui qui ne doute de rien ne comprend rien."),
            ("LES LÂCHES CRITIQUENT, LES BRAVES AGISSENT.", "Il est facile de juger depuis son canapé."),
            ("LA LIBERTÉ S'ARRÊTE OÙ L'IGNORANCE COMMENCE.", "Un peuple qui ne lit pas est un peuple qu'on manipule."),
        ],
        "conclusion": "— Voltaire",
    },
    {
        "id": "seneque", "bg": "bg_v48_seneque_v5.png",
        "title": ["TU PERDS", "TON TEMPS", "SANS LE SAVOIR"],
        "accent": ["TEMPS"],
        "items": [
            ("LE TEMPS FILE ET TU SCROLLES.", "Tu échanges ta vie contre du divertissement gratuit."),
            ("L'OCCUPATION N'EST PAS LA PRODUCTIVITÉ.", "Être occupé ne veut pas dire avancer."),
            ("DEMAIN N'EXISTE PAS.", "Seul aujourd'hui compte. Le reste est une promesse vide."),
            ("LA MORT NE PRÉVIENT PAS.", "Vis comme si chaque jour était le dernier. Un jour, ce sera vrai."),
        ],
        "conclusion": "— Sénèque",
    },
    {
        "id": "aristote", "bg": "bg_v24_aristote_v2.png",
        "title": ["LES HABITUDES", "FONT L'HOMME", "PAS LES MOTS"],
        "accent": ["L'HOMME"],
        "items": [
            ("TU ES CE QUE TU FAIS CHAQUE JOUR.", "Pas ce que tu dis vouloir faire. L'habitude sculpte le caractère."),
            ("L'EXCELLENCE N'EST PAS UN ACTE.", "C'est une habitude. Ce que tu répètes, tu le deviens."),
            ("L'AMITIÉ VRAIE EST RARE.", "La plupart des gens ne sont que des connaissances qui durent."),
            ("L'ÉDUCATION EST L'ARME LA PLUS PUISSANTE.", "Les racines sont amères, mais les fruits sont doux."),
        ],
        "conclusion": "— Aristote",
    },
    {
        "id": "pascal", "bg": "bg_v49_pascal_v3.png",
        "title": ["TOUT LE MALHEUR", "VIENT D'UNE", "SEULE CHOSE"],
        "accent": ["SEULE"],
        "items": [
            ("TU NE SAIS PAS RESTER SEUL.", "Le bruit te rassure. Le silence te fait peur."),
            ("LE DIVERTISSEMENT EST UN PIÈGE.", "Il t'empêche de penser. Et c'est exactement le but."),
            ("LE CŒUR A SES RAISONS.", "Que la raison ne connaît point. Écoute-le plus souvent."),
            ("L'HOMME EST UN ROSEAU PENSANT.", "Fragile, mais capable de tout comprendre."),
        ],
        "conclusion": "— Pascal",
    },
    {
        "id": "pasteur", "bg": "bg_v63_pasteur_v7.png",
        "title": ["LA CHANCE", "NE SOURIT", "QU'AUX PRÉPARÉS"],
        "accent": ["PRÉPARÉS"],
        "items": [
            ("LE HASARD NE FAVORISE QUE L'ESPRIT PRÉPARÉ.", "Les opportunités passent. Seuls ceux qui sont prêts les saisissent."),
            ("LA SCIENCE NE MENT PAS.", "Contrairement aux opinions, les faits ne changent pas selon l'humeur."),
            ("LE TRAVAIL ACHARNÉ PAIE TOUJOURS.", "Pas tout de suite. Pas toujours comme prévu. Mais il paie."),
            ("L'IMPOSSIBLE N'EST QU'UN MOT.", "Ceux qui disent que c'est impossible regardent ceux qui le font."),
        ],
        "conclusion": "— Pasteur",
    },
]

STRATEGIES = {
    "A": ("Sans ombre rouge", lambda d, xy, t, f, c, **kw:
          d.text(xy, t, fill=c, font=f) if kw.get("is_accent") else
          _text_with_shadow(d, xy, t, f, c)),
    "B": ("Fond crème derrière rouge", None),
    "C": ("Outline blanc + rouge vif", None),
    "D": ("Voile léger + sans ombre", None),
    "E": ("Ombre crème sur rouge", None),
}


def render_with_strategy(bg_path, figure, strategy_key, out_path):
    pal = DA["palette"]
    layout = DA["layout"]
    fonts = DA["fonts"]

    bg = Image.open(bg_path).convert("RGB")
    bg = _fit_to_canvas(bg, W, H, focus="right")
    bg = _apply_vignette(bg, strength=DA.get("vignette_strength", 0.45))

    text_zone_frac = DA.get("text_zone_right_fraction", 0.50)
    darken_alpha = 0.25 if strategy_key == "D" else 0.40
    if darken_alpha > 0:
        bg = _darken_zone(bg, (0, 0, int(W * text_zone_frac), H), alpha=darken_alpha)

    img = bg
    draw = ImageDraw.Draw(img)

    def shadow_accent(draw, xy, text, font, color, is_accent=False):
        x, y_ = xy
        if not is_accent:
            _text_with_shadow(draw, xy, text, font, color)
            return
        if strategy_key == "A" or strategy_key == "D":
            draw.text(xy, text, fill=("#E83030" if strategy_key == "D" else color), font=font)
        elif strategy_key == "B":
            tw, th = _measure(font, text)
            draw.rectangle([x - 4, y_ - 3, x + tw + 4, y_ + th + 3], fill=(244, 236, 215, 60))
            draw.text(xy, text, fill=color, font=font)
        elif strategy_key == "C":
            bright = "#E83030"
            for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
                draw.text((x + dx, y_ + dy), text, fill="#FFFFFF", font=font)
            draw.text(xy, text, fill=bright, font=font)
        elif strategy_key == "E":
            draw.text((x + 2, y_ + 2), text, fill=(244, 236, 215), font=font)
            draw.text(xy, text, fill=color, font=font)

    title_font = _load_font(fonts["title"], PROJECT)
    accent_words = set(w.upper() for w in figure["accent"])
    y = layout["margin_top"]
    for line in figure["title"]:
        lu = line.upper()
        words = lu.split()
        x = layout["margin_x"]
        h_line = _measure(title_font, "Mg")[1]
        for word in words:
            is_acc = word in accent_words
            color = pal["title_accent"] if is_acc else pal["title_primary"]
            shadow_accent(draw, (x, y), word, title_font, color, is_accent=is_acc)
            x += _measure(title_font, word)[0] + _measure(title_font, " ")[0]
        y += h_line + 12
    y += layout.get("title_to_body_gap", 40)

    head_font = _load_font(fonts["body_emphasis"], PROJECT)
    body_font = _load_font(fonts["body"], PROJECT)
    marker_size = 38
    marker_indent = marker_size + 18
    overflow_frac = 0.20
    body_max_w = int(W * (text_zone_frac + overflow_frac * (1 - text_zone_frac))) - 2 * layout["margin_x"] - marker_indent

    # Auto-fit
    max_y = H - layout.get("margin_bottom", 140)
    available_h = max_y - y
    scale = 1.0
    for _ in range(5):
        test_y = 0
        t_head = _load_font(fonts["body_emphasis"], PROJECT, size_override=int(fonts["body_emphasis"]["size_px"] * scale))
        t_body = _load_font(fonts["body"], PROJECT, size_override=int(fonts["body"]["size_px"] * scale))
        for head_t, body_t in figure["items"]:
            for ln in _wrap(head_t, t_head, body_max_w):
                test_y += _measure(t_head, ln)[1] + 8
            test_y += 6
            for ln in _wrap(body_t, t_body, body_max_w):
                test_y += _measure(t_body, ln)[1] + 6
            test_y += layout.get("body_line_gap", 18) + 10
        test_y += 80
        if test_y <= available_h:
            break
        scale *= 0.9

    if scale < 1.0:
        head_font = _load_font(fonts["body_emphasis"], PROJECT, size_override=int(fonts["body_emphasis"]["size_px"] * scale))
        body_font = _load_font(fonts["body"], PROJECT, size_override=int(fonts["body"]["size_px"] * scale))

    for idx, (head_t, body_t) in enumerate(figure["items"]):
        mx = layout["margin_x"]
        my = y + 10
        s = int(marker_size * 0.5)
        draw.rectangle([mx, my, mx + s * 2, my + s * 2], outline="#F4ECD7", width=3)
        num_font = _load_font(fonts["title"], PROJECT, size_override=int(s * 1.4))
        draw.text((mx + s, my + s), str(idx + 1), fill="#F4ECD7", font=num_font, anchor="mm")

        text_x = mx + marker_indent
        for ln in _wrap(head_t, head_font, body_max_w):
            shadow_accent(draw, (text_x, y), ln, head_font, pal["title_accent"], is_accent=True)
            y += _measure(head_font, ln)[1] + 8
        y += 6
        for ln in _wrap(body_t, body_font, body_max_w):
            _text_with_shadow(draw, (text_x, y), ln, body_font, pal.get("body_on_dark", "#F4ECD7"))
            y += _measure(body_font, ln)[1] + 6
        y += layout.get("body_line_gap", 18) + 10

    y += 40
    concl_font = _load_font(fonts["body_emphasis"], PROJECT, size_override=fonts["body_emphasis"]["size_px"] + 8)
    conclusion = figure["conclusion"]
    for ln in _wrap(conclusion, concl_font, body_max_w + 70):
        tw, th = _measure(concl_font, ln)
        cx = layout["margin_x"]
        shadow_accent(draw, (cx, y), ln, concl_font, pal["title_accent"], is_accent=True)
        y += th + 8
    line_x = cx + 15
    draw.line([(line_x, y + 24), (line_x + min(tw + 20, body_max_w), y + 24)], fill="#F4ECD7", width=8)

    sig_font = _load_font(fonts["signature"], PROJECT)
    wm = DA.get("signature_text", "@DureRéalité")
    wm_w, wm_h = _measure(sig_font, wm)
    _text_with_shadow(draw, ((W - wm_w) // 2, H - wm_h - 50), wm, sig_font,
                      pal.get("watermark_yellow", "#FFD83A"), shadow_color=(40, 30, 0))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")


def build_viewer_html(figures, strategies, out_dir):
    html = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<title>Dure Réalité — A/B Test Stratégies Rouge</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background: #1a1a1a; color: #eee; font-family: system-ui, sans-serif; padding: 20px; }
h1 { text-align: center; margin-bottom: 10px; color: #FFD83A; }
.legend { text-align: center; margin-bottom: 30px; font-size: 14px; color: #aaa; }
.figure-section { margin-bottom: 50px; border-top: 2px solid #333; padding-top: 20px; }
.figure-title { font-size: 22px; font-weight: bold; margin-bottom: 15px; color: #C03030; }
.grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
.card { text-align: center; }
.card img { width: 100%; border-radius: 6px; cursor: pointer; transition: transform 0.2s; }
.card img:hover { transform: scale(1.03); }
.card .label { margin-top: 6px; font-size: 13px; color: #ccc; }
.card .strat-name { font-weight: bold; color: #FFD83A; }
.modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%;
  background: rgba(0,0,0,0.95); z-index: 1000; justify-content: center; align-items: center; }
.modal.active { display: flex; }
.modal img { max-height: 95vh; max-width: 95vw; }
</style></head><body>
<h1>Dure Réalité — A/B Test</h1>
<div class="legend">5 stratégies pour le texte rouge × 10 figures. Cliquez pour agrandir.</div>
"""
    strat_labels = {
        "A": "A: Sans ombre rouge",
        "B": "B: Fond crème derrière",
        "C": "C: Outline blanc + vif",
        "D": "D: Voile léger",
        "E": "E: Ombre crème",
    }
    for fig in figures:
        html += f'<div class="figure-section">\n'
        html += f'<div class="figure-title">{fig["conclusion"][2:]} — « {fig["title"][0]} {fig["title"][1]} »</div>\n'
        html += '<div class="grid">\n'
        for sk in ["A", "B", "C", "D", "E"]:
            fname = f'{fig["id"]}_{sk}.png'
            html += f'<div class="card">'
            html += f'<img src="{fname}" onclick="openModal(this.src)" />'
            html += f'<div class="label"><span class="strat-name">{strat_labels[sk]}</span></div>'
            html += f'</div>\n'
        html += '</div></div>\n'

    html += """
<div class="modal" id="modal" onclick="this.classList.remove('active')">
  <img id="modal-img" />
</div>
<script>
function openModal(src) {
  document.getElementById('modal-img').src = src;
  document.getElementById('modal').classList.add('active');
}
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') document.getElementById('modal').classList.remove('active');
});
</script>
</body></html>"""
    (out_dir / "index.html").write_text(html)


def main():
    total = len(FIGURES) * 5
    done = 0
    for fig in FIGURES:
        bg = STRAT / fig["bg"]
        for sk in ["A", "B", "C", "D", "E"]:
            out = OUT / f'{fig["id"]}_{sk}.png'
            render_with_strategy(bg, fig, sk, out)
            done += 1
            print(f"  [{done}/{total}] {fig['id']}_{sk}")

    build_viewer_html(FIGURES, STRATEGIES, OUT)
    print(f"\nDone — {total} composites + viewer at {OUT / 'index.html'}")


if __name__ == "__main__":
    main()
