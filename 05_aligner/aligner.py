"""
05_aligner/aligner.py
──────────────────────
Brique 5 — Forced alignment + génération sous-titres.

Aligne l'audio TTS doublé sur le texte traduit (timestamps précis),
puis génère les fichiers ASS et SRT.

Entrées :
  - workspace/intermediate/<job_id>/dubbed_audio.wav  (audio TTS)
  - workspace/intermediate/<job_id>/translated_<lang>.json  (texte cible)

Sorties :
  - workspace/intermediate/<job_id>/subtitles.ass
  - workspace/intermediate/<job_id>/subtitles.srt

Usage CLI :
  python aligner.py \
    --audio workspace/intermediate/test01/dubbed_audio.wav \
    --text  workspace/intermediate/test01/translated_en.json \
    --lang  en \
    --style tiktok \
    --job-id test01

Styles de sous-titres disponibles : tiktok | youtube | minimal | hormozi

Dépendances :
  pip install -r requirements.txt
"""

import argparse
import gc
import json
import sys
import uuid
from pathlib import Path

import torch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import os

from shared.config import ASR_MODEL, COMPUTE_TYPE, HF_HOME_DIR, TORCH_HOME_DIR

os.environ.setdefault("HF_HOME", str(HF_HOME_DIR))
os.environ.setdefault("TORCH_HOME", str(TORCH_HOME_DIR))

from shared.models import AlignResult

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# ── Styles ASS ────────────────────────────────────────────────────────────────

HORMOZI_STYLE = (
    "Style: Default,Arial Black,36,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
    "1,0,0,0,100,100,0,0,1,4,1,2,30,30,300,1"
)
# Bold=1, Outline=4, Shadow=1, Alignment=2(bottom-center), MarginV=300, Fontsize=36
# MarginV=300 → baseline à y=1620, centré dans la zone basse flou (y=1264-1920) du format 9:16

HORMOZI_COLORS = ["&H0000FFFF&", "&H00FFFF00&", "&H0000FF00&", "&H00FF00FF&"]
# yellow, cyan, green, magenta — ASS AABBGGRR

# Mots-clés → emoji pour incrustations contextuelles
# Dictionnaire multidomaine ~300 entrées (anglais)
_EMOJI_MAP = {
    # ── Mort / funéraires ──────────────────────────────────────────────────────
    "funeral": "⚰️",
    "burial": "⚰️",
    "buried": "⚰️",
    "coffin": "⚰️",
    "dead": "💀",
    "death": "💀",
    "die": "💀",
    "died": "💀",
    "dying": "💀",
    "corpse": "💀",
    "cemetery": "🪦",
    "grave": "🪦",
    "tomb": "🪦",
    "skull": "💀",
    "bones": "🦴",
    "ghost": "👻",
    "spirit": "👻",
    "mourn": "😢",
    "mourning": "😢",
    "grief": "😢",
    # ── Émotions positives ────────────────────────────────────────────────────
    "happy": "😊",
    "happiness": "😊",
    "joy": "😊",
    "joyful": "😊",
    "love": "❤️",
    "heart": "❤️",
    "loved": "❤️",
    "loving": "❤️",
    "smile": "😄",
    "smiling": "😄",
    "laugh": "😂",
    "laughing": "😂",
    "funny": "😂",
    "fun": "😄",
    "excited": "🤩",
    "excitement": "🤩",
    "amazing": "🤩",
    "incredible": "😱",
    "awesome": "🔥",
    "fantastic": "🌟",
    "wonderful": "✨",
    "beautiful": "😍",
    "gorgeous": "😍",
    "celebrate": "🎉",
    "celebration": "🎉",
    "party": "🎉",
    "congratulations": "🎊",
    "birthday": "🎂",
    # ── Émotions négatives ────────────────────────────────────────────────────
    "sad": "😢",
    "cry": "😢",
    "crying": "😢",
    "tear": "😢",
    "tears": "😢",
    "angry": "😡",
    "anger": "😡",
    "rage": "😡",
    "furious": "😡",
    "fear": "😨",
    "scared": "😨",
    "terrified": "😨",
    "horror": "😱",
    "shocked": "😱",
    "shocking": "😱",
    "unbelievable": "😱",
    "disappointed": "😞",
    "disappointment": "😞",
    "pain": "😣",
    "painful": "😣",
    "suffer": "😣",
    "suffering": "😣",
    "stress": "😰",
    "stressed": "😰",
    "anxiety": "😰",
    "worried": "😰",
    # ── Corps / santé ─────────────────────────────────────────────────────────
    "heart": "❤️",
    "brain": "🧠",
    "blood": "🩸",
    "muscle": "💪",
    "eye": "👁️",
    "eyes": "👀",
    "ear": "👂",
    "nose": "👃",
    "mouth": "👄",
    "hand": "✋",
    "hands": "🙌",
    "bone": "🦴",
    "tooth": "🦷",
    "sick": "🤒",
    "illness": "🤒",
    "disease": "🤒",
    "fever": "🌡️",
    "hospital": "🏥",
    "doctor": "👨‍⚕️",
    "medicine": "💊",
    "drug": "💊",
    "vaccine": "💉",
    "injection": "💉",
    "surgery": "🔪",
    "heal": "🩹",
    "healthy": "💪",
    "health": "💪",
    "strong": "💪",
    "strength": "💪",
    "weak": "😓",
    "tired": "😴",
    "sleep": "😴",
    "rest": "😴",
    # ── Nature / environnement ────────────────────────────────────────────────
    "fire": "🔥",
    "burn": "🔥",
    "burning": "🔥",
    "flame": "🔥",
    "hot": "🔥",
    "water": "💧",
    "rain": "🌧️",
    "flood": "🌊",
    "wave": "🌊",
    "sea": "🌊",
    "ocean": "🌊",
    "river": "🏞️",
    "lake": "🏞️",
    "earth": "🌍",
    "world": "🌍",
    "planet": "🌍",
    "globe": "🌍",
    "mountain": "⛰️",
    "forest": "🌲",
    "tree": "🌳",
    "flower": "🌸",
    "sun": "☀️",
    "moon": "🌙",
    "star": "⭐",
    "sky": "🌤️",
    "wind": "💨",
    "storm": "⛈️",
    "snow": "❄️",
    "ice": "🧊",
    "cold": "🥶",
    "freeze": "🥶",
    "dark": "🌑",
    "darkness": "🌑",
    "light": "💡",
    "bright": "☀️",
    "earthquake": "💥",
    "volcano": "🌋",
    # ── Animaux ───────────────────────────────────────────────────────────────
    "animal": "🐾",
    "dog": "🐶",
    "cat": "🐱",
    "lion": "🦁",
    "tiger": "🐯",
    "bear": "🐻",
    "wolf": "🐺",
    "horse": "🐴",
    "cow": "🐮",
    "pig": "🐷",
    "bird": "🐦",
    "eagle": "🦅",
    "snake": "🐍",
    "fish": "🐟",
    "shark": "🦈",
    "whale": "🐋",
    "elephant": "🐘",
    "monkey": "🐒",
    "spider": "🕷️",
    "bee": "🐝",
    "butterfly": "🦋",
    "dragon": "🐉",
    # ── Argent / économie ─────────────────────────────────────────────────────
    "money": "💰",
    "cash": "💵",
    "rich": "💰",
    "wealthy": "💰",
    "poor": "😔",
    "poverty": "😔",
    "billion": "💰",
    "million": "💰",
    "gold": "🥇",
    "silver": "🥈",
    "treasure": "💎",
    "diamond": "💎",
    "invest": "📈",
    "investment": "📈",
    "profit": "📈",
    "loss": "📉",
    "bank": "🏦",
    "tax": "💸",
    "price": "🏷️",
    "expensive": "💸",
    "cheap": "🎯",
    "sell": "🛒",
    "buy": "🛍️",
    "market": "📊",
    "economy": "📊",
    "business": "💼",
    "company": "🏢",
    "job": "💼",
    # ── Technologie / machines ────────────────────────────────────────────────
    "machine": "⚙️",
    "engine": "⚙️",
    "robot": "🤖",
    "computer": "💻",
    "phone": "📱",
    "internet": "🌐",
    "data": "💾",
    "code": "💻",
    "technology": "⚙️",
    "tech": "⚙️",
    "factory": "🏭",
    "oil": "🛢️",
    "gas": "💨",
    "fuel": "⛽",
    "energy": "⚡",
    "electric": "⚡",
    "nuclear": "☢️",
    "chemical": "⚗️",
    "reactor": "⚗️",
    "laboratory": "🔬",
    "science": "🔬",
    "experiment": "🔬",
    "discover": "🔍",
    "invention": "💡",
    "rocket": "🚀",
    "satellite": "🛰️",
    "drone": "🚁",
    "car": "🚗",
    "train": "🚂",
    "plane": "✈️",
    "ship": "🚢",
    "submarine": "🤿",
    "explosion": "💥",
    "bomb": "💣",
    "weapon": "⚔️",
    # ── Nourriture / boisson ──────────────────────────────────────────────────
    "food": "🍽️",
    "eat": "🍽️",
    "eating": "🍽️",
    "meal": "🍽️",
    "hungry": "😋",
    "hunger": "😋",
    "cook": "👨‍🍳",
    "recipe": "👨‍🍳",
    "pizza": "🍕",
    "burger": "🍔",
    "bread": "🍞",
    "rice": "🍚",
    "fruit": "🍎",
    "vegetable": "🥦",
    "meat": "🥩",
    "fish": "🐟",
    "drink": "🥤",
    "water": "💧",
    "wine": "🍷",
    "beer": "🍺",
    "coffee": "☕",
    "tea": "🍵",
    "sugar": "🍭",
    "chocolate": "🍫",
    "cake": "🎂",
    "sweet": "🍭",
    "poison": "☠️",
    # ── Famille / relations ───────────────────────────────────────────────────
    "family": "👨‍👩‍👧‍👦",
    "mother": "👩",
    "father": "👨",
    "child": "👶",
    "baby": "👶",
    "son": "👦",
    "daughter": "👧",
    "brother": "👦",
    "sister": "👧",
    "friend": "🤝",
    "enemy": "⚔️",
    "marriage": "💍",
    "wedding": "💒",
    "divorce": "💔",
    "kiss": "💋",
    "hug": "🤗",
    "alone": "😔",
    "lonely": "😔",
    "community": "👥",
    "society": "👥",
    # ── Sport / compétition ───────────────────────────────────────────────────
    "win": "🏆",
    "winner": "🏆",
    "champion": "🏆",
    "victory": "🏆",
    "lose": "😞",
    "failure": "😞",
    "defeat": "😞",
    "sport": "⚽",
    "game": "🎮",
    "play": "🎮",
    "race": "🏎️",
    "run": "🏃",
    "running": "🏃",
    "jump": "🦘",
    "fight": "🥊",
    "ball": "⚽",
    "goal": "🥅",
    "record": "🏅",
    "medal": "🏅",
    # ── Guerre / conflits ─────────────────────────────────────────────────────
    "war": "⚔️",
    "battle": "⚔️",
    "attack": "💥",
    "destroy": "💥",
    "kill": "💀",
    "murder": "💀",
    "crime": "🚨",
    "prison": "🔒",
    "arrest": "🚨",
    "police": "👮",
    "army": "🪖",
    "soldier": "🪖",
    "gun": "🔫",
    "blood": "🩸",
    "violence": "💥",
    # ── Culture / art ─────────────────────────────────────────────────────────
    "music": "🎵",
    "song": "🎵",
    "sing": "🎤",
    "dance": "💃",
    "movie": "🎬",
    "film": "🎬",
    "book": "📚",
    "read": "📖",
    "art": "🎨",
    "paint": "🎨",
    "photo": "📷",
    "camera": "📷",
    "theater": "🎭",
    "tradition": "🏛️",
    "traditional": "🏛️",
    "history": "📜",
    "ancient": "🏛️",
    "religion": "🙏",
    "god": "🙏",
    "pray": "🙏",
    "church": "⛪",
    "temple": "🛕",
    "mosque": "🕌",
    # ── Temps / chiffres ──────────────────────────────────────────────────────
    "first": "1️⃣",
    "second": "2️⃣",
    "third": "3️⃣",
    "fourth": "4️⃣",
    "five": "5️⃣",
    "hundred": "💯",
    "thousand": "🔢",
    "million": "💰",
    "old": "👴",
    "ancient": "🏛️",
    "new": "✨",
    "young": "🧒",
    "fast": "⚡",
    "quick": "⚡",
    "slow": "🐌",
    "time": "⏰",
    "years": "📅",
    "century": "📜",
    "future": "🚀",
    "past": "⏳",
    # ── Actions marquantes ────────────────────────────────────────────────────
    "build": "🏗️",
    "create": "✨",
    "destroy": "💥",
    "break": "💥",
    "discover": "🔍",
    "find": "🔍",
    "lost": "😕",
    "search": "🔍",
    "travel": "✈️",
    "journey": "🗺️",
    "escape": "🏃",
    "trap": "🪤",
    "rescue": "🦸",
    "protect": "🛡️",
    "save": "🦸",
    "help": "🤝",
    "steal": "🤏",
    "hide": "🙈",
    "secret": "🤫",
    "lie": "🤥",
    "truth": "✅",
    "justice": "⚖️",
    "freedom": "🕊️",
    "power": "⚡",
    "control": "🎛️",
    "change": "🔄",
    "revolution": "🌀",
    "grow": "📈",
    "fall": "📉",
    "rise": "📈",
    "collapse": "💥",
    "survive": "🙌",
    # ── Divers ────────────────────────────────────────────────────────────────
    "good": "👍",
    "great": "👍",
    "bad": "👎",
    "best": "🏆",
    "worst": "👎",
    "important": "❗",
    "dangerous": "⚠️",
    "safe": "✅",
    "mystery": "🔮",
    "magic": "✨",
    "impossible": "🤯",
    "challenge": "💪",
    "difficult": "💪",
    "easy": "👌",
    "perfect": "💯",
    "success": "🎯",
    "accept": "✅",
    "refuse": "❌",
    "true": "✅",
    "false": "❌",
    "number": "🔢",
    "problem": "🚨",
    "solution": "💡",
    "question": "❓",
    "answer": "✅",
    "idea": "💡",
    "plan": "📋",
    "dream": "💭",
}


def _get_chunk_emoji(chunk_words: list) -> str:
    """Retourne un emoji si un mot du chunk correspond à un mot-clé, sinon ''."""
    for w in chunk_words:
        key = w.word.strip().lower().rstrip(".,!?;:'\"")
        if key in _EMOJI_MAP:
            return _EMOJI_MAP[key]
    return ""


def _collect_emoji_events(
    all_words: list,
    words_per_chunk: int = 3,
    max_count: int = 8,
    min_gap_seconds: float = 5.0,
) -> list:
    """
    Parcourt les mots par groupes de words_per_chunk et retourne une liste dosée
    d'événements emoji : [{emoji, start, end}, ...]

    Dosage :
      max_count       — nombre maximum d'emojis dans toute la vidéo
      min_gap_seconds — délai minimum entre deux emojis consécutifs

    La combinaison des deux paramètres évite le spam visuel tout en garantissant
    une présence régulière quand le dictionnaire est large.
    """
    events = []
    last_t = -min_gap_seconds  # force l'acceptation du 1er emoji éligible
    chunks = [all_words[i : i + words_per_chunk] for i in range(0, len(all_words), words_per_chunk)]

    for chunk in chunks:
        if len(events) >= max_count:
            break
        emoji = _get_chunk_emoji(chunk)
        if not emoji:
            continue
        t_start = chunk[0].start
        if t_start - last_t >= min_gap_seconds:
            events.append(
                {
                    "emoji": emoji,
                    "start": round(t_start, 3),
                    "end": round(chunk[-1].end, 3),
                }
            )
            last_t = t_start
    return events


ASS_STYLES = {
    "tiktok": (
        "Style: Default,Arial Black,22,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
        "0,0,0,0,100,100,0,0,1,3,1,2,10,10,20,1"
    ),
    "youtube": (
        "Style: Default,Arial,18,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
        "0,0,0,0,100,100,0,0,1,2,1,2,10,10,15,1"
    ),
    "minimal": (
        "Style: Default,Arial,16,&H00FFFFFF,&H000000FF,&H00000000,&HFF000000,"
        "0,0,0,0,100,100,0,0,1,1,0,2,10,10,10,1"
    ),
    "hormozi": HORMOZI_STYLE,
}

_model = None


def get_model(model_name: str = ASR_MODEL):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        cache = str(REPO_ROOT / "workspace" / ".cache" / "whisper")
        print(f"[aligner] Chargement faster-whisper {model_name} sur {DEVICE}…")
        _model = WhisperModel(
            model_name,
            device=DEVICE,
            compute_type=COMPUTE_TYPE,
            download_root=cache,
        )
        print("[aligner] Modèle chargé.")
    return _model


def _ts_to_ass(seconds: float) -> str:
    """Convertit un nombre de secondes en timestamp ASS H:MM:SS.cc"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int((seconds % 1) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ts_to_srt(seconds: float) -> str:
    """Convertit un nombre de secondes en timestamp SRT HH:MM:SS,mmm"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _segments_to_ass(segments: list, style: str = "tiktok") -> str:
    """Génère le contenu d'un fichier ASS depuis des segments horodatés."""
    style_line = ASS_STYLES.get(style, ASS_STYLES["tiktok"])
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "Collisions: Normal",
        "PlayDepth: 0",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "",
        "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
        style_line,
        "",
        "[Events]",
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text",
    ]
    for seg in segments:
        start = _ts_to_ass(seg["start"])
        end = _ts_to_ass(seg["end"])
        text = seg["text"].replace("\n", "\\N")
        lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}")
    return "\n".join(lines)


def _segments_to_srt(segments: list) -> str:
    """Génère le contenu d'un fichier SRT."""
    blocks = []
    for i, seg in enumerate(segments, 1):
        start = _ts_to_srt(seg["start"])
        end = _ts_to_srt(seg["end"])
        blocks.append(f"{i}\n{start} --> {end}\n{seg['text']}\n")
    return "\n".join(blocks)


def _words_to_hormozi_ass(
    all_words: list,
    font: str = "Arial Black",
    font_size: int = 36,
    margin_v: int = 300,
    margin_lr: int = 30,
    outline_thickness: int = 4,
    box_outline_thickness: int = 22,
    words_per_chunk: int = 3,
    pop_scale_pct: int = 112,
    fade_in_ms: int = 80,
    colors: list = None,
    play_res_x: int = 1080,
    play_res_y: int = 1920,
) -> str:
    """
    Génère un fichier ASS style Hormozi/CapCut dynamique :

    - UN ÉVÉNEMENT PAR MOT : la couleur se déplace avec la voix au même rythme
    - Animation \\t zoom "pop" (pop_scale_pct→100%) sur chaque mot prononcé
    - Tous les 3 groupes : background box simulé (texte noir + contour épais coloré)
    - Fade-in à chaque nouveau groupe pour une transition douce
    """
    if colors is None:
        colors = HORMOZI_COLORS

    style_line = (
        f"Style: Default,{font},{font_size},"
        f"&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
        f"1,0,0,0,100,100,0,0,1,{outline_thickness},1,2,"
        f"{margin_lr},{margin_lr},{margin_v},1"
    )

    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "Collisions: Normal",
        "PlayDepth: 0",
        f"PlayResX: {play_res_x}",
        f"PlayResY: {play_res_y}",
        "",
        "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
        style_line,
        "",
        "[Events]",
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text",
    ]
    events = []

    chunks = [all_words[i : i + words_per_chunk] for i in range(0, len(all_words), words_per_chunk)]

    for chunk_idx, chunk in enumerate(chunks):
        color = colors[chunk_idx % len(colors)]
        # Every 3rd chunk uses "box" style: black text + thick colored outline
        use_box = chunk_idx % 3 == 2

        for word_pos, word in enumerate(chunk):
            t_start = word.start

            # Extend seamlessly to next word's start within the chunk
            if word_pos + 1 < len(chunk):
                t_end = chunk[word_pos + 1].start
            else:
                t_end = word.end
                # Fill short gaps between chunks (< 500 ms) for a seamless look
                if chunk_idx + 1 < len(chunks):
                    gap = chunks[chunk_idx + 1][0].start - t_end
                    if 0 < gap < 0.5:
                        t_end = chunks[chunk_idx + 1][0].start

            # Build inline ASS text: all words of chunk, current one highlighted
            parts = []
            for j, w in enumerate(chunk):
                clean = w.word.strip().upper()
                if j == word_pos:
                    if use_box:
                        # Simulate colored background: black text + thick colored outline
                        parts.append(
                            f"{{\\c&H00000000&\\3c{color}\\bord{box_outline_thickness}"
                            f"\\fscx{pop_scale_pct}\\fscy{pop_scale_pct}"
                            f"\\t(0,200,\\fscx100\\fscy100)}}"
                            f"{clean}{{\\r}}"
                        )
                    else:
                        # Standard Hormozi: colored text + zoom pop
                        parts.append(
                            f"{{\\c{color}\\fscx{pop_scale_pct}\\fscy{pop_scale_pct}"
                            f"\\t(0,200,\\fscx100\\fscy100)}}"
                            f"{clean}{{\\r}}"
                        )
                else:
                    parts.append(clean)

            # Fade-in only on the FIRST word of each new chunk (smooth chunk intro)
            prefix = f"{{\\fad({fade_in_ms},0)}}" if word_pos == 0 else ""
            line = prefix + " ".join(parts)
            # (emoji rendus séparément via emojis.json + overlay FFmpeg/Twemoji SVG)

            events.append(
                f"Dialogue: 0,{_ts_to_ass(t_start)},{_ts_to_ass(t_end)},Default,,0,0,0,,{line}"
            )

    return "\n".join(header + events)


def align(
    audio_path: str,
    text_path: str,
    job_id: str,
    language: str = "en",
    subtitle_style: str = "hormozi",
    model_name: str = ASR_MODEL,
    # Paramètres de style sous-titres (hormozi uniquement)
    font: str = "Arial Black",
    font_size: int = 36,
    margin_v: int = 300,
    margin_lr: int = 30,
    outline_thickness: int = 4,
    box_outline_thickness: int = 22,
    words_per_chunk: int = 3,
    pop_scale_pct: int = 112,
    fade_in_ms: int = 80,
    colors: list = None,
    # Emojis
    emoji_enabled: bool = True,
    emoji_max_count: int = 8,
    emoji_min_gap: float = 5.0,
) -> AlignResult:
    """
    Aligne l'audio TTS sur le texte traduit et produit les sous-titres.

    Parameters
    ----------
    audio_path            : WAV de l'audio doublé (dubbed_audio.wav)
    text_path             : JSON du texte traduit (translated_<lang>.json)
    job_id                : identifiant du job
    language              : code ISO 639-1 de la langue cible
    subtitle_style        : hormozi | tiktok | youtube | minimal
    model_name            : modèle Whisper pour l'alignement
    font                  : police ASS (style hormozi)
    font_size             : taille en points
    margin_v              : distance du bas (PlayResY=1920)
    margin_lr             : marges gauche/droite
    outline_thickness     : épaisseur contour normal
    box_outline_thickness : épaisseur contour box
    words_per_chunk       : mots par chunk
    pop_scale_pct         : zoom pop en %
    fade_in_ms            : fade-in par chunk en ms
    colors                : liste de couleurs ASS cycliques

    Returns
    -------
    AlignResult avec chemins ASS, SRT et emojis.json
    """
    audio_path = Path(audio_path).resolve()
    text_path = Path(text_path).resolve()

    for p in [audio_path, text_path]:
        if not p.exists():
            raise FileNotFoundError(f"Fichier introuvable : {p}")

    with open(text_path, encoding="utf-8") as f:
        source_segments = json.load(f)

    # Texte complet pour l'alignement forcé
    full_text = " ".join(seg["text"] for seg in source_segments if seg.get("text", "").strip())

    job_dir = REPO_ROOT / "workspace" / "intermediate" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    model = get_model(model_name)
    print(f"[aligner] Transcription avec word_timestamps ({language}) sur {audio_path.name}…")

    segments_iter, _ = model.transcribe(
        str(audio_path),
        language=language,
        word_timestamps=True,
        beam_size=5,
    )

    aligned_segments = []
    all_words = []
    for seg in segments_iter:
        aligned_segments.append(
            {
                "text": seg.text.strip(),
                "start": seg.start,
                "end": seg.end,
            }
        )
        if seg.words:
            all_words.extend(seg.words)

    print(f"[aligner] {len(aligned_segments)} segments alignés, {len(all_words)} mots")

    # ── Correction Whisper → texte traduction + timing Whisper ───────────────
    # Whisper re-transcrit dubbed_audio.wav et peut halluciner des mots
    # différents du texte traduit original. On remplace le texte Whisper par
    # les mots exacts de source_segments, en distribuant proportionnellement
    # les N mots traduits sur les M timings Whisper (N ≠ M après TTS).
    from types import SimpleNamespace as _W  # struct léger avec .word/.start/.end

    corrected_words = []  # liste plate → ASS + emojis (même interface que all_words)
    vw_seg_words = []  # liste de listes → videowizard_segments.json

    n_segs = min(len(source_segments), len(aligned_segments))
    for i in range(n_segs):
        src = source_segments[i]
        aln = aligned_segments[i]
        ws_words = [
            w for w in all_words if w.start >= aln["start"] - 0.05 and w.end <= aln["end"] + 0.05
        ]
        trans_words = src["text"].split()

        if not trans_words:
            vw_seg_words.append([])
            continue

        seg_corr = []
        if ws_words:
            m = len(ws_words)
            for j, tw in enumerate(trans_words):
                w0 = max(0, min(int(j / len(trans_words) * m), m - 1))
                w1 = max(w0, min(int((j + 1) / len(trans_words) * m) - 1, m - 1))
                seg_corr.append(_W(word=tw, start=ws_words[w0].start, end=ws_words[w1].end))
        else:
            dur = aln["end"] - aln["start"]
            n = len(trans_words)
            seg_corr = [
                _W(word=tw, start=aln["start"] + j / n * dur, end=aln["start"] + (j + 1) / n * dur)
                for j, tw in enumerate(trans_words)
            ]

        corrected_words.extend(seg_corr)
        vw_seg_words.append(seg_corr)

    ass_path = job_dir / "subtitles.ass"
    srt_path = job_dir / "subtitles.srt"

    if subtitle_style == "hormozi" and corrected_words:
        ass_content = _words_to_hormozi_ass(
            corrected_words,
            font=font,
            font_size=font_size,
            margin_v=margin_v,
            margin_lr=margin_lr,
            outline_thickness=outline_thickness,
            box_outline_thickness=box_outline_thickness,
            words_per_chunk=words_per_chunk,
            pop_scale_pct=pop_scale_pct,
            fade_in_ms=fade_in_ms,
            colors=colors,
        )
    else:
        ass_content = _segments_to_ass(aligned_segments, subtitle_style)

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_content)

    # SRT : utilise le texte de la TRADUCTION (pas la re-transcription Whisper)
    # Limité à n_segs pour ignorer les segments Whisper sans correspondance traduite
    srt_segments = []
    for i in range(n_segs):
        srt_segments.append(
            {
                "text": source_segments[i]["text"],
                "start": aligned_segments[i]["start"],
                "end": aligned_segments[i]["end"],
            }
        )
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(_segments_to_srt(srt_segments))

    # Emoji events séparés (rendus via Twemoji SVG dans le renderer)
    emojis_path = job_dir / "emojis.json"
    emoji_events = (
        _collect_emoji_events(
            corrected_words,
            words_per_chunk,
            max_count=emoji_max_count,
            min_gap_seconds=emoji_min_gap,
        )
        if (emoji_enabled and subtitle_style == "hormozi")
        else []
    )
    with open(emojis_path, "w", encoding="utf-8") as f:
        json.dump(emoji_events, f, ensure_ascii=False, indent=2)

    # Export video-wizard — réutilise vw_seg_words déjà calculé ci-dessus.
    vw_segments = []
    for i in range(n_segs):
        src = source_segments[i]
        aln = aligned_segments[i]
        seg_words = [
            {"word": w.word, "start": round(w.start, 3), "end": round(w.end, 3)}
            for w in vw_seg_words[i]
        ]
        vw_segments.append(
            {
                "id": i + 1,
                "start": round(aln["start"], 3),
                "end": round(aln["end"], 3),
                "text": src["text"],
                "words": seg_words,
            }
        )

    vw_path = job_dir / "videowizard_segments.json"
    with open(vw_path, "w", encoding="utf-8") as f:
        json.dump(vw_segments, f, indent=2, ensure_ascii=False)

    print(f"[aligner] ✅  ASS → {ass_path}")
    print(f"[aligner] ✅  SRT → {srt_path}")
    print(f"[aligner] ✅  emojis.json → {len(emoji_events)} événement(s)")
    print(f"[aligner] ✅  videowizard_segments.json → {len(vw_segments)} segments")

    gc.collect()
    torch.cuda.empty_cache()

    return AlignResult(
        ass_path=str(ass_path),
        srt_path=str(srt_path),
        emojis_json_path=str(emojis_path),
        videowizard_segments_path=str(vw_path),
    )


# ── CLI ───────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="Brique 5 — Alignement + sous-titres")
    parser.add_argument("--audio", required=True)
    parser.add_argument("--text", required=True, help="JSON traduction")
    parser.add_argument("--lang", default="en", help="Langue cible ISO 639-1")
    parser.add_argument(
        "--style", default="hormozi", choices=["tiktok", "youtube", "minimal", "hormozi"]
    )
    parser.add_argument("--model", default=ASR_MODEL)
    parser.add_argument("--job-id", default=None)
    args = parser.parse_args()

    job_id = args.job_id or str(uuid.uuid4())[:8]
    print(f"[aligner] Job ID : {job_id}")

    result = align(args.audio, args.text, job_id, args.lang, args.style, args.model)

    print("\n─── Résultat ───────────────────────────────────")
    print(f"  ASS : {result.ass_path}")
    print(f"  SRT : {result.srt_path}")
    print(f"  job_id : {job_id}")
    print("────────────────────────────────────────────────")


if __name__ == "__main__":
    main()
