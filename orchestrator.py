"""
orchestrator.py
────────────────
Pipeline de doublage vidéo — exécution bout-en-bout (mode local, sans Docker).

Tous les paramètres de montage sont dans config.yaml (à la racine du projet).
Seules les options de contrôle d'exécution restent en CLI :

Usage :
  python orchestrator.py                        # utilise config.yaml par défaut
  python orchestrator.py --config mon_profil.yaml

  # Reprendre depuis l'étape 4 (TTS) avec le même job_id
  python orchestrator.py --job-id <id_existant> --start-from 4

  # Tester rapidement sur les 10 premières secondes
  python orchestrator.py --demo-seconds 10 --no-pause

Options CLI (contrôle d'exécution uniquement) :
  --config        chemin vers le fichier de config YAML  (défaut: config.yaml)
  --start-from N  reprendre depuis l'étape N (1-8)       (défaut: 1)
  --end-at N      s'arrêter après l'étape N (1-8)        (défaut: 8)
  --job-id ID     réutiliser un job_id existant
  --no-pause      ne pas attendre après la traduction
  --demo-seconds N  tronquer à N secondes (itération rapide)
"""
import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

import soundfile as sf
import yaml

ROOT       = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "workspace" / "output"
sys.path.insert(0, str(ROOT))

import importlib.util


# ── Chargement de la configuration YAML ───────────────────────────────────────

def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _g(cfg: dict, *keys, default=None):
    """Accès sécurisé à une valeur imbriquée : _g(cfg, 'tts', 'exaggeration')"""
    v = cfg
    for k in keys:
        if not isinstance(v, dict) or k not in v:
            return default
        v = v[k]
    return v


# ── Chargement dynamique des briques ──────────────────────────────────────────

def _load_module(rel_path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_modules(start: int, end: int, has_vw: bool = False, has_avatar: bool = False, has_echomimic: bool = False, has_hallo3: bool = False, has_xnemo: bool = False, has_longcat: bool = False, has_hunyuan: bool = False):
    mods = {}
    if start <= 1 <= end:
        mods["sep"] = _load_module("01_separator/separator.py", "separator")
    if start <= 2 <= end:
        mods["asr"] = _load_module("02_asr/asr.py",              "asr")
    if start <= 3 <= end:
        mods["trl"] = _load_module("03_translator/translator.py", "translator")
    if start <= 4 <= end:
        mods["tts"] = _load_module("04_tts/tts.py",              "tts")
    if start <= 5 <= end:
        mods["aln"] = _load_module("05_aligner/aligner.py",      "aligner")
    if start <= 6 <= end:
        mods["rnd"] = _load_module("06_renderer/renderer.py",    "renderer")
    if has_vw and start <= 7 <= end:
        mods["vw"] = _load_module("07_videowizard/videowizard.py", "videowizard")
    if has_avatar and start <= 8 <= end:
        mods["avt"] = _load_module("08_avatar/avatar.py", "avatar")
    if has_echomimic and start <= 9 <= end:
        mods["emi"] = _load_module("09_echomimic/echomimic.py", "echomimic")
    if has_hallo3 and start <= 10 <= end:
        mods["h3"] = _load_module("10_hallo3/hallo3.py", "hallo3")
    if has_xnemo and start <= 11 <= end:
        mods["xn"] = _load_module("11_xnemo/xnemo.py", "xnemo")
    if has_longcat and start <= 12 <= end:
        mods["lc"] = _load_module("12_longcat/longcat.py", "longcat")
    if has_hunyuan and start <= 13 <= end:
        mods["hy"] = _load_module("13_hunyuan/hunyuan.py", "hunyuan")
    return mods


# ── Persistence de l'état ─────────────────────────────────────────────────────

def save_state(job_id: str, state: dict):
    state_path = ROOT / "workspace" / "intermediate" / job_id / "state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with open(state_path, "w") as f:
        json.dump(state, f, indent=2)


def load_state(job_id: str) -> dict:
    state_path = ROOT / "workspace" / "intermediate" / job_id / "state.json"
    if state_path.exists():
        with open(state_path) as f:
            return json.load(f)
    return {}


# ── Validation sous-titres ────────────────────────────────────────────────────

def _validate_subtitles(ass_path: str, translated_path: str, vw_segments_path: str):
    """
    Vérifie la cohérence entre ASS, VW segments et traduction.
    Émet des avertissements (jamais d'erreur fatale) si des artefacts sont détectés.
    """
    import re as _re

    # --- Mots attendus (depuis la traduction) ---
    with open(translated_path, encoding="utf-8") as f:
        trans_segs = json.load(f)
    expected_words = set()
    for seg in trans_segs:
        for w in seg.get("text", "").upper().split():
            expected_words.add(_re.sub(r"[^A-Z0-9']", "", w))
    expected_words.discard("")

    # --- Mots affichés dans l'ASS ---
    with open(ass_path, encoding="utf-8") as f:
        ass_content = f.read()
    ass_displayed = set()
    for line in ass_content.splitlines():
        if not line.startswith("Dialogue:"):
            continue
        text = line.split(",,")[-1]
        clean = _re.sub(r"\{[^}]*\}", "", text).strip().upper()
        for w in clean.split():
            stripped = _re.sub(r"[^A-Z0-9']", "", w)
            if stripped:
                ass_displayed.add(stripped)

    # --- VW segments : vérifier cohérence text ↔ words ---
    vw_ok = True
    with open(vw_segments_path, encoding="utf-8") as f:
        vw_segs = json.load(f)
    for seg in vw_segs:
        joined = " ".join(w["word"] for w in seg.get("words", []))
        if seg["text"].strip() != joined.strip():
            print(f"   ⚠  VW seg {seg['id']}: text≠words\n"
                  f"        text : {seg['text'][:80]}\n"
                  f"        words: {joined[:80]}")
            vw_ok = False

    # --- Mots ASS inconnus (probables artefacts Whisper) ---
    unknown = ass_displayed - expected_words
    # Filtre: ignore les mots très courts (1-2 lettres) et ponctuations seules
    unknown = {w for w in unknown if len(w) > 2}
    if unknown:
        print(f"   ⚠  ASS contient des mots absents de la traduction : {sorted(unknown)}")
    elif vw_ok:
        print(f"   ✅  Validation sous-titres : ASS + VW segments cohérents, aucun artefact détecté")
    else:
        print(f"   ⚠  Validation : ASS ok mais incohérences dans VW segments (voir ci-dessus)")


# ── Pipeline (une vidéo) ───────────────────────────────────────────────────────

def run_pipeline(video_path: str, cfg: dict, args):
    job_id = args.job_id or str(uuid.uuid4())[:8]

    # ── Variables issues du config ────────────────────────────────────────────
    src_lang     = _g(cfg, "input", "src_lang",     default="fr")
    tgt_lang     = _g(cfg, "input", "tgt_lang",     default="en")
    voice_ref    = _g(cfg, "input", "voice_reference")
    sep_model    = _g(cfg, "models", "separator_model",   default="htdemucs_ft")
    asr_model    = _g(cfg, "models", "asr_model",         default="large-v3")
    asr_compute  = _g(cfg, "models", "asr_compute_type",  default="float16")
    tr_backend   = _g(cfg, "models", "translator_backend",default="nllb")
    nllb_model   = _g(cfg, "models", "nllb_model",        default="facebook/nllb-200-3.3B")
    ollama_model = _g(cfg, "models", "ollama_model",      default="llama3.1:8b")
    ollama_host  = _g(cfg, "models", "ollama_host",       default="http://localhost:11434")

    tts_backend  = _g(cfg, "tts", "backend",               default="chatterbox")
    tts_exag     = _g(cfg, "tts", "exaggeration",         default=0.5)
    tts_cfg      = _g(cfg, "tts", "cfg_weight",           default=0.5)
    tts_chars    = _g(cfg, "tts", "max_chars_per_chunk",  default=120)
    tts_prompt_s = _g(cfg, "tts", "max_prompt_seconds",   default=15)
    tts_f5_model = _g(cfg, "tts", "f5_model",             default="F5TTS_v1_Base")
    tts_f5_steps = _g(cfg, "tts", "f5_steps",             default=32)
    tts_f5_speed = _g(cfg, "tts", "f5_speed",             default=1.0)
    tts_f5_ref   = _g(cfg, "tts", "f5_ref_text",          default="")

    sub_style    = _g(cfg, "subtitles", "style",                 default="hormozi")
    sub_font     = _g(cfg, "subtitles", "font",                  default="Arial Black")
    sub_size     = _g(cfg, "subtitles", "font_size",             default=36)
    sub_margin_v = _g(cfg, "subtitles", "margin_v",              default=300)
    sub_margin_lr= _g(cfg, "subtitles", "margin_lr",             default=30)
    sub_outline  = _g(cfg, "subtitles", "outline_thickness",     default=4)
    sub_box      = _g(cfg, "subtitles", "box_outline_thickness", default=22)
    sub_wpc      = _g(cfg, "subtitles", "words_per_chunk",       default=3)
    sub_pop      = _g(cfg, "subtitles", "pop_scale_pct",         default=112)
    sub_fade     = _g(cfg, "subtitles", "fade_in_ms",            default=80)
    sub_colors   = _g(cfg, "subtitles", "colors",
                      default=["&H0000FFFF&","&H00FFFF00&","&H0000FF00&","&H00FF00FF&"])

    emj_enabled  = _g(cfg, "emojis", "enabled",          default=True)
    emj_size     = _g(cfg, "emojis", "size",              default=180)
    emj_y        = _g(cfg, "emojis", "y_position",        default=1700)
    emj_max      = _g(cfg, "emojis", "max_count",         default=8)
    emj_min_gap  = _g(cfg, "emojis", "min_gap_seconds",   default=5.0)

    vl_width     = _g(cfg, "video_layout", "width",            default=1080)
    vl_height    = _g(cfg, "video_layout", "height",           default=1920)
    vl_blur_h    = _g(cfg, "video_layout", "blur_zone_height", default=656)
    vl_blur_s    = _g(cfg, "video_layout", "blur_sigma",       default=30)

    bgm_vol      = _g(cfg, "audio", "bgm_volume",   default=0.07)
    voice_vol    = _g(cfg, "audio", "voice_volume",  default=1.15)

    out_codec    = _g(cfg, "output", "video_codec",   default="libx264")
    out_crf      = _g(cfg, "output", "crf",           default=18)
    out_preset   = _g(cfg, "output", "preset",        default="fast")
    out_acodec   = _g(cfg, "output", "audio_codec",   default="aac")
    out_abitrate = _g(cfg, "output", "audio_bitrate", default="192k")

    # ── Config avatar ─────────────────────────────────────────────────────────
    avatar_enabled      = _g(cfg, "avatar", "enabled",             default=False)
    avatar_ref_image    = _g(cfg, "avatar", "reference_image",     default="workspace/input/avatar/reference.jpg")
    avatar_x            = _g(cfg, "avatar", "x_position",          default=380)
    avatar_y            = _g(cfg, "avatar", "y_position",          default=1380)
    avatar_w            = _g(cfg, "avatar", "width",                default=320)
    avatar_h            = _g(cfg, "avatar", "height",               default=320)
    avatar_bg           = _g(cfg, "avatar", "background",           default=True)
    avatar_bg_color     = _g(cfg, "avatar", "bg_color",             default="#1a1a2e")
    avatar_bg_opacity   = _g(cfg, "avatar", "bg_opacity",           default=0.80)
    avatar_bbox         = _g(cfg, "avatar", "bbox_shift",           default=0)
    avatar_fps          = _g(cfg, "avatar", "fps",                  default=25)
    avatar_batch        = _g(cfg, "avatar", "batch_size",           default=16)
    avatar_parsing_mode = _g(cfg, "avatar", "parsing_mode",         default="jaw")
    avatar_extra_margin = _g(cfg, "avatar", "extra_margin",         default=15)
    avatar_pad_left     = _g(cfg, "avatar", "audio_padding_left",   default=2)
    avatar_pad_right    = _g(cfg, "avatar", "audio_padding_right",  default=2)
    avatar_cheek_l      = _g(cfg, "avatar", "left_cheek_width",     default=90)
    avatar_cheek_r      = _g(cfg, "avatar", "right_cheek_width",    default=90)

    # Résoudre le chemin relatif de l'image de référence avatar
    if avatar_ref_image and not Path(avatar_ref_image).is_absolute():
        avatar_ref_image = str(ROOT / avatar_ref_image)

    # ── Config EchoMimic V2 ───────────────────────────────────────────────────
    emi_enabled     = _g(cfg, "echomimic", "enabled",              default=False)
    emi_ref_image   = _g(cfg, "echomimic", "reference_image",      default="workspace/input/avatar/reference_echomimic.jpg")
    emi_pose_source = _g(cfg, "echomimic", "pose_source",          default="demo")
    emi_pose_video  = _g(cfg, "echomimic", "pose_reference_video", default="")
    emi_x           = _g(cfg, "echomimic", "x_position",           default=676)
    emi_y           = _g(cfg, "echomimic", "y_position",           default=1516)
    emi_scale_pct   = _g(cfg, "echomimic", "scale_pct",            default=0.5)
    emi_bg          = _g(cfg, "echomimic", "background",           default=True)
    emi_bg_color    = _g(cfg, "echomimic", "bg_color",             default="#1a1a2e")
    emi_bg_opacity  = _g(cfg, "echomimic", "bg_opacity",           default=0.80)
    emi_cfg         = _g(cfg, "echomimic", "cfg_scale",            default=2.5)
    emi_fps         = _g(cfg, "echomimic", "fps",                  default=25)
    emi_steps       = _g(cfg, "echomimic", "infer_steps",          default=20)
    emi_max_secs    = _g(cfg, "echomimic", "max_seconds",          default=0)
    emi_accelerated = _g(cfg, "echomimic", "accelerated",          default=True)
    emi_model_w     = _g(cfg, "echomimic", "model_width",          default=768)
    emi_model_h     = _g(cfg, "echomimic", "model_height",         default=768)

    if emi_ref_image and not Path(emi_ref_image).is_absolute():
        emi_ref_image = str(ROOT / emi_ref_image)
    # Auto-detect image format (jpg/png/webp) if configured path doesn't exist
    if emi_ref_image and not Path(emi_ref_image).exists():
        _stem = Path(emi_ref_image).stem
        _img_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
        _candidates = [c for c in Path(emi_ref_image).parent.glob(f"{_stem}.*")
                       if c.suffix.lower() in _img_exts]
        if _candidates:
            emi_ref_image = str(_candidates[0])

    # ── Config Hallo3 ────────────────────────────────────────────────────────
    h3_enabled      = _g(cfg, "hallo3", "enabled",          default=False)
    h3_ref_image    = _g(cfg, "hallo3", "reference_image",  default="workspace/input/avatar/reference_hallo3.png")
    h3_prompt       = _g(cfg, "hallo3", "prompt",           default="A person talking")
    h3_x            = _g(cfg, "hallo3", "x_position",       default=676)
    h3_y            = _g(cfg, "hallo3", "y_position",       default=1100)
    h3_display_w    = _g(cfg, "hallo3", "display_w",        default=384)
    h3_display_h    = _g(cfg, "hallo3", "display_h",        default=576)
    h3_bg           = _g(cfg, "hallo3", "background",       default=True)
    h3_bg_color     = _g(cfg, "hallo3", "bg_color",         default="#1a1a2e")
    h3_bg_opacity   = _g(cfg, "hallo3", "bg_opacity",       default=0.80)
    h3_transparent  = _g(cfg, "hallo3", "transparent",      default=False)
    h3_fps          = _g(cfg, "hallo3", "fps",              default=25)
    h3_seed         = _g(cfg, "hallo3", "seed",             default=0)
    h3_max_secs     = _g(cfg, "hallo3", "max_seconds",      default=0)

    if h3_ref_image and not Path(h3_ref_image).is_absolute():
        h3_ref_image = str(ROOT / h3_ref_image)
    if h3_ref_image and not Path(h3_ref_image).exists():
        _stem = Path(h3_ref_image).stem
        _img_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
        _candidates = [c for c in Path(h3_ref_image).parent.glob(f"{_stem}.*")
                       if c.suffix.lower() in _img_exts]
        if _candidates:
            h3_ref_image = str(_candidates[0])

    # ── Config X-NeMo ────────────────────────────────────────────────────────
    xn_enabled      = _g(cfg, "xnemo", "enabled",          default=False)
    xn_ref_image    = _g(cfg, "xnemo", "reference_image",  default="workspace/input/avatar/reference_xnemo.png")
    xn_x            = _g(cfg, "xnemo", "x_position",       default=676)
    xn_y            = _g(cfg, "xnemo", "y_position",       default=1100)
    xn_display_size = _g(cfg, "xnemo", "display_size",     default=384)
    xn_bg           = _g(cfg, "xnemo", "background",       default=True)
    xn_bg_color     = _g(cfg, "xnemo", "bg_color",         default="#1a1a2e")
    xn_bg_opacity   = _g(cfg, "xnemo", "bg_opacity",       default=0.80)
    xn_transparent  = _g(cfg, "xnemo", "transparent",      default=False)
    xn_resolution   = _g(cfg, "xnemo", "resolution",       default=512)
    xn_seed         = _g(cfg, "xnemo", "seed",             default=42)
    xn_max_secs     = _g(cfg, "xnemo", "max_seconds",      default=0)

    if xn_ref_image and not Path(xn_ref_image).is_absolute():
        xn_ref_image = str(ROOT / xn_ref_image)
    if xn_ref_image and not Path(xn_ref_image).exists():
        _stem = Path(xn_ref_image).stem
        _img_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
        _candidates = [c for c in Path(xn_ref_image).parent.glob(f"{_stem}.*")
                       if c.suffix.lower() in _img_exts]
        if _candidates:
            xn_ref_image = str(_candidates[0])

    # ── Config LongCat ────────────────────────────────────────────────────────
    lc_enabled      = _g(cfg, "longcat", "enabled",          default=False)
    lc_ref_image    = _g(cfg, "longcat", "reference_image",  default="workspace/input/avatar/reference_echomimic.png")
    lc_prompt       = _g(cfg, "longcat", "prompt",           default="A person talking, speaking clearly")
    lc_mode         = _g(cfg, "longcat", "mode",             default="ai2v")
    lc_x            = _g(cfg, "longcat", "x_position",       default=676)
    lc_y            = _g(cfg, "longcat", "y_position",       default=1100)
    lc_display_w    = _g(cfg, "longcat", "display_w",        default=384)
    lc_display_h    = _g(cfg, "longcat", "display_h",        default=576)
    lc_bg           = _g(cfg, "longcat", "background",       default=True)
    lc_bg_color     = _g(cfg, "longcat", "bg_color",         default="#1a1a2e")
    lc_bg_opacity   = _g(cfg, "longcat", "bg_opacity",       default=0.80)
    lc_transparent  = _g(cfg, "longcat", "transparent",      default=False)
    lc_resolution   = _g(cfg, "longcat", "resolution",       default=720)
    lc_audio_cfg    = _g(cfg, "longcat", "audio_cfg",        default=4.0)
    lc_num_segments = _g(cfg, "longcat", "num_segments",     default=0)
    lc_num_gpus     = _g(cfg, "longcat", "num_gpus",         default=1)
    lc_max_secs     = _g(cfg, "longcat", "max_seconds",      default=0)

    if lc_ref_image and not Path(lc_ref_image).is_absolute():
        lc_ref_image = str(ROOT / lc_ref_image)
    if lc_ref_image and not Path(lc_ref_image).exists():
        _stem = Path(lc_ref_image).stem
        _img_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
        _candidates = [c for c in Path(lc_ref_image).parent.glob(f"{_stem}.*")
                       if c.suffix.lower() in _img_exts]
        if _candidates:
            lc_ref_image = str(_candidates[0])

    # ── Config HunyuanVideo-Avatar ──────────────────────────────────────────────
    hy_enabled      = _g(cfg, "hunyuan", "enabled",          default=False)
    hy_ref_image    = _g(cfg, "hunyuan", "reference_image",  default="workspace/input/avatar/reference_echomimic.png")
    hy_prompt       = _g(cfg, "hunyuan", "prompt",           default="A person talking naturally")
    hy_x            = _g(cfg, "hunyuan", "x_position",       default=676)
    hy_y            = _g(cfg, "hunyuan", "y_position",       default=1100)
    hy_display_w    = _g(cfg, "hunyuan", "display_w",        default=384)
    hy_display_h    = _g(cfg, "hunyuan", "display_h",        default=576)
    hy_bg           = _g(cfg, "hunyuan", "background",       default=True)
    hy_bg_color     = _g(cfg, "hunyuan", "bg_color",         default="#1a1a2e")
    hy_bg_opacity   = _g(cfg, "hunyuan", "bg_opacity",       default=0.80)
    hy_transparent  = _g(cfg, "hunyuan", "transparent",      default=False)
    hy_use_fp8      = _g(cfg, "hunyuan", "use_fp8",          default=True)
    hy_cpu_offload  = _g(cfg, "hunyuan", "cpu_offload",      default=False)
    hy_num_frames   = _g(cfg, "hunyuan", "num_frames",       default=129)
    hy_infer_steps  = _g(cfg, "hunyuan", "infer_steps",      default=50)
    hy_cfg_scale    = _g(cfg, "hunyuan", "cfg_scale",        default=7.5)
    hy_seed         = _g(cfg, "hunyuan", "seed",             default=42)
    hy_max_secs     = _g(cfg, "hunyuan", "max_seconds",      default=0)

    if hy_ref_image and not Path(hy_ref_image).is_absolute():
        hy_ref_image = str(ROOT / hy_ref_image)
    if hy_ref_image and not Path(hy_ref_image).exists():
        _stem = Path(hy_ref_image).stem
        _img_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
        _candidates = [c for c in Path(hy_ref_image).parent.glob(f"{_stem}.*")
                       if c.suffix.lower() in _img_exts]
        if _candidates:
            hy_ref_image = str(_candidates[0])

    # ── Moteurs de sous-titres ────────────────────────────────────────────────
    engines = _g(cfg, "subtitles", "engines", default=["native"])
    if isinstance(engines, str):
        engines = [engines]
    vw_templates  = [e for e in engines if e != "native"]
    has_native    = "native" in engines
    multi_engine  = len(engines) > 1

    # ── Config video-wizard ────────────────────────────────────────────────────
    vw_server_dir = _g(cfg, "videowizard", "server_dir",
                       default="video_wizard_test/video-wizard/apps/remotion-server")
    vw_port       = _g(cfg, "videowizard", "server_port",     default=3001)
    vw_http_port  = _g(cfg, "videowizard", "http_port",       default=8766)
    vw_ratio      = _g(cfg, "videowizard", "aspect_ratio",    default="9:16")
    vw_timeout    = _g(cfg, "videowizard", "startup_timeout", default=300)
    # Résoudre le chemin relatif par rapport à la racine du projet
    if not Path(vw_server_dir).is_absolute():
        vw_server_dir = str(ROOT / vw_server_dir)

    # ── Propagation des modèles via env vars (lus par shared/config.py au chargement) ──
    os.environ["ASR_MODEL"]            = asr_model
    os.environ["COMPUTE_TYPE"]         = asr_compute
    os.environ["TRANSLATOR_BACKEND"]   = tr_backend
    os.environ["NLLB_MODEL"]           = nllb_model
    os.environ["OLLAMA_MODEL"]         = ollama_model
    os.environ["OLLAMA_HOST"]          = ollama_host
    os.environ["TTS_BACKEND"]             = tts_backend
    os.environ["TTS_MAX_CHARS_PER_CHUNK"] = str(tts_chars)
    os.environ["TTS_MAX_PROMPT_SECONDS"]  = str(tts_prompt_s)

    mods = _load_modules(
        args.start_from, args.end_at,
        has_vw=bool(vw_templates),
        has_avatar=avatar_enabled,
        has_echomimic=emi_enabled,
        has_hallo3=h3_enabled,
        has_xnemo=xn_enabled,
        has_longcat=lc_enabled,
        has_hunyuan=hy_enabled,
    )

    print(f"\n{'='*62}")
    print(f"  🎬  VIDEO DUB PIPELINE  —  Job: {job_id}")
    print(f"{'='*62}")
    auto_voice = voice_ref in ("auto", "", None)
    print(f"  Input     : {video_path}")
    print(f"  Voice ref : {'auto (vocals.wav)' if auto_voice else voice_ref}")
    print(f"  Langues   : {src_lang} → {tgt_lang}")
    print(f"  Séparateur: {sep_model}")
    print(f"  ASR       : {asr_model} ({asr_compute})")
    print(f"  Traducteur: {tr_backend}")
    print(f"  TTS       : {tts_backend} (exaggeration={tts_exag}, cfg={tts_cfg})")
    print(f"  Style     : {sub_style}")
    print(f"  Engines   : {', '.join(engines)}")
    if avatar_enabled:
        print(f"  Avatar    : MuseTalk v1.5  ({Path(avatar_ref_image).name})")
    if emi_enabled:
        print(f"  EchoMimic : V2  ({Path(emi_ref_image).name}, poses={emi_pose_source})")
    if h3_enabled:
        h3_mode = "transparent" if h3_transparent else "overlay"
        print(f"  Hallo3    : V1  ({Path(h3_ref_image).name}, {h3_mode})")
    if xn_enabled:
        print(f"  X-NeMo    : V1  ({Path(xn_ref_image).name}, {xn_resolution}x{xn_resolution})")
    if lc_enabled:
        print(f"  LongCat   : Avatar ({Path(lc_ref_image).name}, {lc_resolution}p, {lc_mode})")
    if hy_enabled:
        print(f"  Hunyuan   : Avatar ({Path(hy_ref_image).name}, fp8={hy_use_fp8})")
    print(f"  Depuis    : étape {args.start_from}")
    if args.demo_seconds:
        print(f"  Demo      : {args.demo_seconds}s (troncature rapide)")
    print(f"{'='*62}\n")

    state = load_state(job_id)
    t_start = time.time()

    # Résolution de la voix de référence : "auto" → vocals.wav du séparateur
    if auto_voice and "sep" in state:
        voice_ref = state["sep"]["vocals_path"]
        print(f"[orchestrator] Voice ref auto → {voice_ref}")

    # ── Étape 1 — Séparation ─────────────────────────────────────────────────
    if args.start_from <= 1 <= args.end_at:
        print("\n📦  Étape 1/6 — Séparation audio (Demucs)")
        r = mods["sep"].separate(video_path, job_id, model=sep_model)
        state["sep"] = {
            "vocals_path":      r.vocals_path,
            "background_path":  r.background_path,
            "duration_seconds": r.duration_seconds,
        }
        save_state(job_id, state)
        print(f"   ✅  durée={r.duration_seconds:.1f}s")
        # Résolution tardive de la voix auto (vocals dispo après step 1)
        if auto_voice:
            voice_ref = r.vocals_path
            print(f"   🎙️   Voice ref auto → {Path(voice_ref).name}")

    # ── Demo trim (après séparation) ─────────────────────────────────────────
    if args.demo_seconds and args.start_from <= 1 <= args.end_at:
        n = args.demo_seconds
        print(f"\n✂️   Demo mode — troncature à {n}s (vocals + background)")
        for key in ("vocals_path", "background_path"):
            wav_path = state["sep"][key]
            data, sr_rate = sf.read(wav_path)
            max_samples = int(n * sr_rate)
            if len(data) > max_samples:
                data = data[:max_samples]
                sf.write(wav_path, data, sr_rate)
        state["sep"]["duration_seconds"] = float(n)
        save_state(job_id, state)
        print(f"   ✅  Fichiers audio tronqués à {n}s")

    # ── Étape 2 — ASR ────────────────────────────────────────────────────────
    if args.start_from <= 2 <= args.end_at:
        print(f"\n🎙️   Étape 2/6 — Transcription ASR (Whisper {asr_model})")
        r = mods["asr"].transcribe(state["sep"]["vocals_path"], job_id, src_lang)
        state["asr"] = {
            "transcript_path":   r.transcript_path,
            "detected_language": r.detected_language,
            "segment_count":     len(r.segments),
        }
        save_state(job_id, state)
        print(f"   ✅  {len(r.segments)} segments | langue={r.detected_language}")

    # ── Demo trim (après ASR) ─────────────────────────────────────────────────
    if args.demo_seconds and args.start_from <= 2 <= args.end_at:
        n = args.demo_seconds
        transcript_path = state["asr"]["transcript_path"]
        with open(transcript_path, "r", encoding="utf-8") as f:
            segs = json.load(f)
        segs = [s for s in segs if float(s.get("start", 0)) < n]
        with open(transcript_path, "w", encoding="utf-8") as f:
            json.dump(segs, f, ensure_ascii=False, indent=2)
        state["asr"]["segment_count"] = len(segs)
        save_state(job_id, state)
        print(f"   ✂️   Transcription filtrée à {len(segs)} segments (< {n}s)")

    # ── Étape 3 — Traduction ─────────────────────────────────────────────────
    if args.start_from <= 3 <= args.end_at:
        print(f"\n🌐  Étape 3/6 — Traduction ({src_lang}→{tgt_lang}, {tr_backend})")
        r = mods["trl"].translate(
            state["asr"]["transcript_path"],
            job_id,
            src_lang,
            tgt_lang,
        )
        state["trl"] = {"translated_path": r.translated_path}
        save_state(job_id, state)
        print(f"   ✅  {r.segment_count} segments traduits")

        if not args.no_pause:
            print(f"\n   ⏸️   PAUSE — Éditez la traduction si besoin :")
            print(f"        {r.translated_path}")
            input("   ENTRÉE pour continuer (Ctrl+C pour annuler)…")

    # ── Étape 4 — TTS ────────────────────────────────────────────────────────
    if args.start_from <= 4 <= args.end_at:
        print(f"\n🎤  Étape 4/6 — Synthèse vocale ({tts_backend})")
        r = mods["tts"].synthesize(
            state["trl"]["translated_path"],
            job_id,
            voice_ref,
            tgt_lang,
            backend=tts_backend,
            exaggeration=tts_exag,
            cfg_weight=tts_cfg,
            f5_model=tts_f5_model,
            f5_steps=tts_f5_steps,
            f5_speed=tts_f5_speed,
            f5_ref_text=tts_f5_ref,
        )
        state["tts"] = {
            "audio_path":       r.audio_path,
            "duration_seconds": r.duration_seconds,
            "backend_used":     r.backend_used,
        }
        save_state(job_id, state)
        print(f"   ✅  {r.duration_seconds:.1f}s | backend={r.backend_used}")

    # ── Étape 5 — Alignement ─────────────────────────────────────────────────
    if args.start_from <= 5 <= args.end_at:
        print(f"\n🔗  Étape 5/6 — Alignement + sous-titres ({sub_style})")
        r = mods["aln"].align(
            state["tts"]["audio_path"],
            state["trl"]["translated_path"],
            job_id,
            tgt_lang,
            sub_style,
            model_name=asr_model,
            font=sub_font,
            font_size=sub_size,
            margin_v=sub_margin_v,
            margin_lr=sub_margin_lr,
            outline_thickness=sub_outline,
            box_outline_thickness=sub_box,
            words_per_chunk=sub_wpc,
            pop_scale_pct=sub_pop,
            fade_in_ms=sub_fade,
            colors=sub_colors,
            emoji_enabled=emj_enabled,
            emoji_max_count=emj_max,
            emoji_min_gap=emj_min_gap,
        )
        state["aln"] = {
            "ass_path":        r.ass_path,
            "srt_path":        r.srt_path,
            "emojis_path":     r.emojis_json_path,
            "vw_segments_path": r.videowizard_segments_path,
        }
        save_state(job_id, state)

        # ── Validation sous-titres ─────────────────────────────────────────
        _validate_subtitles(
            r.ass_path,
            state["trl"]["translated_path"],
            r.videowizard_segments_path,
        )

    # ── Étape 6 — Rendu final ─────────────────────────────────────────────────
    clean_path = None
    if args.start_from <= 6 <= args.end_at:
        # 6a — Rendu propre (sans sous-titres) pour les templates video-wizard
        if vw_templates:
            print(f"\n🎬  Étape 6a — Rendu propre (sans sous-titres, pour video-wizard)")
            r_clean = mods["rnd"].render(
                video_path,
                state["tts"]["audio_path"],
                state["sep"]["background_path"],
                state["aln"]["ass_path"],
                job_id,
                bgm_volume=bgm_vol,
                voice_volume=voice_vol,
                video_width=vl_width,
                video_height=vl_height,
                blur_zone_height=vl_blur_h,
                blur_sigma=vl_blur_s,
                video_codec=out_codec,
                crf=out_crf,
                preset=out_preset,
                audio_codec=out_acodec,
                audio_bitrate=out_abitrate,
                burn_subtitles=False,
            )
            clean_path = r_clean.output_path
            state["rnd_clean"] = {"output_path": clean_path}
            save_state(job_id, state)
            print(f"   ✅  {clean_path}")

        # 6b — Rendu natif FFmpeg/ASS
        if has_native:
            suffix   = "_native" if multi_engine else ""
            out_name = f"{job_id}{suffix}_dubbed"
            print(f"\n🎬  Étape 6{'b' if vw_templates else ''} — Rendu natif FFmpeg/ASS")
            r = mods["rnd"].render(
                video_path,
                state["tts"]["audio_path"],
                state["sep"]["background_path"],
                state["aln"]["ass_path"],
                job_id,
                bgm_volume=bgm_vol,
                voice_volume=voice_vol,
                emojis_json_path=state["aln"].get("emojis_path", ""),
                video_width=vl_width,
                video_height=vl_height,
                blur_zone_height=vl_blur_h,
                blur_sigma=vl_blur_s,
                emoji_enabled=emj_enabled,
                emoji_size=emj_size,
                emoji_y=emj_y,
                video_codec=out_codec,
                crf=out_crf,
                preset=out_preset,
                audio_codec=out_acodec,
                audio_bitrate=out_abitrate,
                burn_subtitles=True,
                output_name=out_name,
            )
            state["rnd"] = {"output_path": r.output_path, "file_size_mb": r.file_size_mb}
            save_state(job_id, state)

    # ── Étape 7 — Rendu video-wizard (templates Remotion) ─────────────────────
    if vw_templates and args.start_from <= 7 <= args.end_at:
        clean_path = clean_path or state.get("rnd_clean", {}).get("output_path")
        vw_segs    = state["aln"].get("vw_segments_path", "")
        state["vw"] = []  # réinitialise à chaque re-run du step 7

        print(f"\n🎨  Étape 7 — Rendu video-wizard ({len(vw_templates)} template(s))")
        for tmpl in vw_templates:
            print(f"     → template : {tmpl}")
            r = mods["vw"].render(
                clean_video_path=clean_path,
                segments_json_path=vw_segs,
                job_id=job_id,
                template=tmpl,
                server_dir=vw_server_dir,
                server_port=vw_port,
                http_port=vw_http_port,
                language=tgt_lang,
                aspect_ratio=vw_ratio,
                startup_timeout=vw_timeout,
                output_name=f"{job_id}_{tmpl}_dubbed",
            )
            state["vw"].append({"template": tmpl, "output_path": r.output_path})
            save_state(job_id, state)
            print(f"        ✅  {r.output_path}")

        mods["vw"].stop_servers()

    # ── Étape 8 — Avatar IA parlant (MuseTalk v1.5) ───────────────────────────
    if avatar_enabled and args.start_from <= 8 <= args.end_at:
        # Collect all rendered videos (native + video-wizard) to overlay avatar onto
        rendered_videos: list[tuple[str, str]] = []   # [(label, path), ...]
        if "rnd" in state:
            rendered_videos.append(("native", state["rnd"]["output_path"]))
        for vw_r in state.get("vw", []):
            rendered_videos.append((vw_r["template"], vw_r["output_path"]))

        if not rendered_videos:
            print("   ⚠  Étape 8 ignorée : aucune vidéo rendue (sous-titres) trouvée.")
            print("      Relancez depuis l'étape 6 pour générer les vidéos avec sous-titres.")
        elif not Path(avatar_ref_image).exists():
            print(f"   ⚠  Étape 8 ignorée : image de référence introuvable : {avatar_ref_image}")
        else:
            print(f"\n🧑  Étape 8 — Avatar IA parlant (MuseTalk v1.5)")
            # Use the first rendered video as base for MuseTalk inference (inference runs once)
            first_label, first_video = rendered_videos[0]
            r = mods["avt"].compose(
                video_path=first_video,
                audio_path=state["tts"]["audio_path"],
                job_id=job_id,
                reference_image=avatar_ref_image,
                x_position=avatar_x,
                y_position=avatar_y,
                width=avatar_w,
                height=avatar_h,
                background=avatar_bg,
                bg_color=avatar_bg_color,
                bg_opacity=avatar_bg_opacity,
                bbox_shift=avatar_bbox,
                fps=avatar_fps,
                batch_size=avatar_batch,
                parsing_mode=avatar_parsing_mode,
                extra_margin=avatar_extra_margin,
                audio_padding_left=avatar_pad_left,
                audio_padding_right=avatar_pad_right,
                left_cheek_width=avatar_cheek_l,
                right_cheek_width=avatar_cheek_r,
                crf=out_crf,
                preset=out_preset,
                output_name=f"{job_id}_{first_label}_avatar_dubbed",
            )
            avt_results = [{"label": first_label, "output_path": r.output_path}]
            print(f"   ✅  [{first_label}] {r.output_path}")

            # Composite the same avatar onto each additional rendered video (cheap, no re-inference)
            for label, base_video in rendered_videos[1:]:
                out = str(OUTPUT_DIR / f"{job_id}_{label}_avatar_dubbed.mp4")
                mods["avt"].apply_overlay(
                    base_video=base_video,
                    avatar_video=r.avatar_video_path,
                    output_path=out,
                    x=avatar_x, y=avatar_y,
                    width=avatar_w, height=avatar_h,
                    background=avatar_bg,
                    bg_color=avatar_bg_color,
                    bg_opacity=avatar_bg_opacity,
                    crf=out_crf, preset=out_preset,
                )
                avt_results.append({"label": label, "output_path": out})
                print(f"   ✅  [{label}] {out}")

            state["avt"] = {
                "results":          avt_results,
                "avatar_video_path": r.avatar_video_path,
                "duration_seconds": r.duration_seconds,
            }
            save_state(job_id, state)

    # ── Étape 9 — EchoMimic V2 (semi-body avatar) ────────────────────────────
    if emi_enabled and args.start_from <= 9 <= args.end_at:
        rendered_videos_emi: list[tuple[str, str]] = []
        if "rnd" in state:
            rendered_videos_emi.append(("native", state["rnd"]["output_path"]))
        for vw_r in state.get("vw", []):
            rendered_videos_emi.append((vw_r["template"], vw_r["output_path"]))

        if not rendered_videos_emi:
            print("   ⚠  Étape 9 ignorée : aucune vidéo rendue (sous-titres) trouvée.")
        elif not Path(emi_ref_image).exists():
            print(f"   ⚠  Étape 9 ignorée : image de référence introuvable : {emi_ref_image}")
        else:
            print(f"\n🤖  Étape 9 — EchoMimic V2 (semi-body avatar)")
            first_label, first_video = rendered_videos_emi[0]
            r = mods["emi"].compose(
                video_path=first_video,
                audio_path=state["tts"]["audio_path"],
                job_id=job_id,
                reference_image=emi_ref_image,
                pose_source=emi_pose_source,
                pose_reference_video=emi_pose_video,
                original_video=str(input_path),
                x_position=emi_x,
                y_position=emi_y,
                scale_pct=emi_scale_pct,
                background=emi_bg,
                bg_color=emi_bg_color,
                bg_opacity=emi_bg_opacity,
                cfg_scale=emi_cfg,
                fps=emi_fps,
                infer_steps=emi_steps,
                max_seconds=emi_max_secs,
                accelerated=emi_accelerated,
                model_width=emi_model_w,
                model_height=emi_model_h,
                crf=out_crf,
                preset=out_preset,
                output_name=f"{job_id}_{first_label}_echomimic_dubbed",
            )
            emi_results = [{"label": first_label, "output_path": r.output_path}]
            print(f"   ✅  [{first_label}] {r.output_path}")

            for label, base_video in rendered_videos_emi[1:]:
                out = str(OUTPUT_DIR / f"{job_id}_{label}_echomimic_dubbed.mp4")
                mods["emi"].apply_overlay(
                    base_video=base_video,
                    avatar_video=r.avatar_video_path,
                    output_path=out,
                    x=emi_x, y=emi_y,
                    scale_pct=emi_scale_pct,
                    model_size=emi_model_w,
                    background=emi_bg,
                    bg_color=emi_bg_color,
                    bg_opacity=emi_bg_opacity,
                    crf=out_crf, preset=out_preset,
                )
                emi_results.append({"label": label, "output_path": out})
                print(f"   ✅  [{label}] {out}")

            state["emi"] = {
                "results":             emi_results,
                "echomimic_video_path": r.avatar_video_path,
                "duration_seconds":     r.duration_seconds,
            }
            save_state(job_id, state)

    # ── Étape 10 — Hallo3 (portrait avatar) ────────────────────────────────
    if h3_enabled and args.start_from <= 10 <= args.end_at:
        rendered_videos_h3: list[tuple[str, str]] = []
        if "rnd" in state:
            rendered_videos_h3.append(("native", state["rnd"]["output_path"]))
        for vw_r in state.get("vw", []):
            rendered_videos_h3.append((vw_r["template"], vw_r["output_path"]))

        if not rendered_videos_h3:
            print("   ⚠  Étape 10 ignorée : aucune vidéo rendue (sous-titres) trouvée.")
        elif not Path(h3_ref_image).exists():
            print(f"   ⚠  Étape 10 ignorée : image de référence introuvable : {h3_ref_image}")
        else:
            print(f"\n🎭  Étape 10 — Hallo3 (portrait avatar)")
            first_label, first_video = rendered_videos_h3[0]
            r = mods["h3"].compose(
                video_path=first_video,
                audio_path=state["tts"]["audio_path"],
                job_id=job_id,
                reference_image=h3_ref_image,
                prompt=h3_prompt,
                x_position=h3_x,
                y_position=h3_y,
                display_w=h3_display_w,
                display_h=h3_display_h,
                background=h3_bg,
                bg_color=h3_bg_color,
                bg_opacity=h3_bg_opacity,
                transparent=h3_transparent,
                fps=h3_fps,
                seed=h3_seed,
                max_seconds=h3_max_secs,
                crf=out_crf,
                preset=out_preset,
                output_name=f"{job_id}_{first_label}_hallo3_dubbed",
            )
            h3_results = [{"label": first_label, "output_path": r.output_path}]
            print(f"   ✅  [{first_label}] {r.output_path}")

            for label, base_video in rendered_videos_h3[1:]:
                out = str(OUTPUT_DIR / f"{job_id}_{label}_hallo3_dubbed.mp4")
                mods["h3"].apply_overlay(
                    base_video=base_video,
                    avatar_video=r.avatar_video_path,
                    output_path=out,
                    x=h3_x, y=h3_y,
                    display_w=h3_display_w,
                    display_h=h3_display_h,
                    background=h3_bg,
                    bg_color=h3_bg_color,
                    bg_opacity=h3_bg_opacity,
                    transparent=h3_transparent,
                    crf=out_crf, preset=out_preset,
                )
                h3_results.append({"label": label, "output_path": out})
                print(f"   ✅  [{label}] {out}")

            state["h3"] = {
                "results":          h3_results,
                "hallo3_video_path": r.avatar_video_path,
                "duration_seconds":  r.duration_seconds,
            }
            save_state(job_id, state)

    # ── Étape 11 — X-NeMo (motion reenactment avatar) ─────────────────────
    if xn_enabled and args.start_from <= 11 <= args.end_at:
        rendered_videos_xn: list[tuple[str, str]] = []
        if "rnd" in state:
            rendered_videos_xn.append(("native", state["rnd"]["output_path"]))
        for vw_r in state.get("vw", []):
            rendered_videos_xn.append((vw_r["template"], vw_r["output_path"]))

        if not rendered_videos_xn:
            print("   ⚠  Étape 11 ignorée : aucune vidéo rendue trouvée.")
        elif not Path(xn_ref_image).exists():
            print(f"   ⚠  Étape 11 ignorée : image de référence introuvable : {xn_ref_image}")
        else:
            print(f"\n🎭  Étape 11 — X-NeMo (motion reenactment)")
            first_label, first_video = rendered_videos_xn[0]
            r = mods["xn"].compose(
                video_path=first_video,
                driving_video=str(input_path),
                job_id=job_id,
                reference_image=xn_ref_image,
                audio_path=state["tts"]["audio_path"],
                x_position=xn_x,
                y_position=xn_y,
                display_size=xn_display_size,
                background=xn_bg,
                bg_color=xn_bg_color,
                bg_opacity=xn_bg_opacity,
                transparent=xn_transparent,
                resolution=xn_resolution,
                seed=xn_seed,
                max_seconds=xn_max_secs,
                crf=out_crf,
                preset=out_preset,
                output_name=f"{job_id}_{first_label}_xnemo_dubbed",
            )
            xn_results = [{"label": first_label, "output_path": r.output_path}]
            print(f"   ✅  [{first_label}] {r.output_path}")

            for label, base_video in rendered_videos_xn[1:]:
                out = str(OUTPUT_DIR / f"{job_id}_{label}_xnemo_dubbed.mp4")
                mods["xn"].apply_overlay(
                    base_video=base_video,
                    avatar_video=r.avatar_video_path,
                    output_path=out,
                    x=xn_x, y=xn_y,
                    display_size=xn_display_size,
                    background=xn_bg,
                    bg_color=xn_bg_color,
                    bg_opacity=xn_bg_opacity,
                    transparent=xn_transparent,
                    crf=out_crf, preset=out_preset,
                )
                xn_results.append({"label": label, "output_path": out})
                print(f"   ✅  [{label}] {out}")

            state["xn"] = {
                "results":          xn_results,
                "xnemo_video_path": r.avatar_video_path,
                "duration_seconds":  r.duration_seconds,
            }
            save_state(job_id, state)

    # ── Étape 12 — LongCat (audio-driven avatar) ──────────────────────────
    if lc_enabled and args.start_from <= 12 <= args.end_at:
        rendered_videos_lc: list[tuple[str, str]] = []
        if "rnd" in state:
            rendered_videos_lc.append(("native", state["rnd"]["output_path"]))
        for vw_r in state.get("vw", []):
            rendered_videos_lc.append((vw_r["template"], vw_r["output_path"]))

        if not rendered_videos_lc:
            print("   ⚠  Étape 12 ignorée : aucune vidéo rendue trouvée.")
        elif not Path(lc_ref_image).exists():
            print(f"   ⚠  Étape 12 ignorée : image de référence introuvable : {lc_ref_image}")
        else:
            print(f"\n🐱  Étape 12 — LongCat-Video-Avatar")
            first_label, first_video = rendered_videos_lc[0]
            r = mods["lc"].compose(
                video_path=first_video,
                audio_path=state["tts"]["audio_path"],
                job_id=job_id,
                reference_image=lc_ref_image,
                prompt=lc_prompt,
                mode=lc_mode,
                x_position=lc_x,
                y_position=lc_y,
                display_w=lc_display_w,
                display_h=lc_display_h,
                background=lc_bg,
                bg_color=lc_bg_color,
                bg_opacity=lc_bg_opacity,
                transparent=lc_transparent,
                resolution=lc_resolution,
                audio_cfg=lc_audio_cfg,
                num_segments=lc_num_segments,
                num_gpus=lc_num_gpus,
                max_seconds=lc_max_secs,
                crf=out_crf,
                preset=out_preset,
                output_name=f"{job_id}_{first_label}_longcat_dubbed",
            )
            lc_results = [{"label": first_label, "output_path": r.output_path}]
            print(f"   ✅  [{first_label}] {r.output_path}")

            for label, base_video in rendered_videos_lc[1:]:
                out = str(OUTPUT_DIR / f"{job_id}_{label}_longcat_dubbed.mp4")
                mods["lc"].apply_overlay(
                    base_video=base_video,
                    avatar_video=r.avatar_video_path,
                    output_path=out,
                    x=lc_x, y=lc_y,
                    display_w=lc_display_w,
                    display_h=lc_display_h,
                    background=lc_bg,
                    bg_color=lc_bg_color,
                    bg_opacity=lc_bg_opacity,
                    transparent=lc_transparent,
                    crf=out_crf, preset=out_preset,
                )
                lc_results.append({"label": label, "output_path": out})
                print(f"   ✅  [{label}] {out}")

            state["lc"] = {
                "results":            lc_results,
                "longcat_video_path": r.avatar_video_path,
                "duration_seconds":   r.duration_seconds,
            }
            save_state(job_id, state)

    # ── ÉTAPE 13 — HunyuanVideo-Avatar ──────────────────────────────────────────
    if hy_enabled and args.start_from <= 13 <= args.end_at:
        rendered_videos_hy: list[tuple[str, str]] = []
        if "rnd" in state:
            rendered_videos_hy.append(("native", state["rnd"]["output_path"]))
        for vw_r in state.get("vw", []):
            rendered_videos_hy.append((vw_r["template"], vw_r["output_path"]))

        if not rendered_videos_hy:
            print("   ⚠  Étape 13 ignorée : aucune vidéo rendue trouvée.")
        elif not Path(hy_ref_image).exists():
            print(f"   ⚠  Étape 13 ignorée : image de référence introuvable : {hy_ref_image}")
        else:
            print(f"\n🎥  Étape 13 — HunyuanVideo-Avatar")
            first_label, first_video = rendered_videos_hy[0]
            r = mods["hy"].compose(
                video_path=first_video,
                audio_path=state["tts"]["audio_path"],
                job_id=job_id,
                reference_image=hy_ref_image,
                prompt=hy_prompt,
                x_position=hy_x,
                y_position=hy_y,
                display_w=hy_display_w,
                display_h=hy_display_h,
                background=hy_bg,
                bg_color=hy_bg_color,
                bg_opacity=hy_bg_opacity,
                transparent=hy_transparent,
                use_fp8=hy_use_fp8,
                cpu_offload=hy_cpu_offload,
                num_frames=hy_num_frames,
                infer_steps=hy_infer_steps,
                cfg_scale=hy_cfg_scale,
                seed=hy_seed,
                max_seconds=hy_max_secs,
                crf=out_crf,
                preset=out_preset,
                output_name=f"{job_id}_{first_label}_hunyuan_dubbed",
            )
            hy_results = [{"label": first_label, "output_path": r.output_path}]
            print(f"   ✅  [{first_label}] {r.output_path}")

            for label, base_video in rendered_videos_hy[1:]:
                out = str(OUTPUT_DIR / f"{job_id}_{label}_hunyuan_dubbed.mp4")
                mods["hy"].apply_overlay(
                    base_video=base_video,
                    avatar_video=r.avatar_video_path,
                    output_path=out,
                    x=hy_x, y=hy_y,
                    display_w=hy_display_w,
                    display_h=hy_display_h,
                    background=hy_bg,
                    bg_color=hy_bg_color,
                    bg_opacity=hy_bg_opacity,
                    transparent=hy_transparent,
                    crf=out_crf, preset=out_preset,
                )
                hy_results.append({"label": label, "output_path": out})
                print(f"   ✅  [{label}] {out}")

            state["hy"] = {
                "results":             hy_results,
                "hunyuan_video_path":  r.avatar_video_path,
                "duration_seconds":    r.duration_seconds,
            }
            save_state(job_id, state)

    elapsed   = time.time() - t_start
    last_step = min(args.end_at, 13)

    print(f"\n{'='*62}")
    print(f"  ✅  PIPELINE TERMINÉ (étapes {args.start_from}-{last_step}) en {elapsed:.1f}s")
    if "rnd" in state:
        print(f"  📁  Native : {state['rnd']['output_path']}")
    for vw_r in state.get("vw", []):
        print(f"  🎨  [{vw_r['template']}] : {vw_r['output_path']}")
    for avt_r in state.get("avt", {}).get("results", []):
        print(f"  🧑  [{avt_r['label']}] Avatar : {avt_r['output_path']}")
    for emi_r in state.get("emi", {}).get("results", []):
        print(f"  🤖  [{emi_r['label']}] EchoMimic : {emi_r['output_path']}")
    for h3_r in state.get("h3", {}).get("results", []):
        print(f"  🎭  [{h3_r['label']}] Hallo3 : {h3_r['output_path']}")
    for xn_r in state.get("xn", {}).get("results", []):
        print(f"  🎬  [{xn_r['label']}] X-NeMo : {xn_r['output_path']}")
    for lc_r in state.get("lc", {}).get("results", []):
        print(f"  🐱  [{lc_r['label']}] LongCat : {lc_r['output_path']}")
    for hy_r in state.get("hy", {}).get("results", []):
        print(f"  🎥  [{hy_r['label']}] Hunyuan : {hy_r['output_path']}")
    if "rnd" not in state and not state.get("vw"):
        if "tts" in state:
            print(f"  🎤  Audio doublé : {state['tts']['audio_path']}")
        elif "trl" in state:
            print(f"  🌐  Traduction   : {state['trl']['translated_path']}")
        elif "asr" in state:
            print(f"  🎙️   Transcription : {state['asr']['transcript_path']}")
    print(f"  🔑  Job ID : {job_id}   (--start-from pour reprendre)")
    print(f"{'='*62}\n")


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Pipeline de doublage vidéo — tous les paramètres dans config.yaml"
    )
    parser.add_argument(
        "--config", default="config.yaml",
        help="Chemin vers le fichier de configuration YAML (défaut: config.yaml)"
    )
    parser.add_argument(
        "--start-from", type=int, default=1,
        help="Reprendre depuis l'étape N (1-12, défaut: 1)"
    )
    parser.add_argument(
        "--end-at", type=int, default=13,
        help="Arrêter après l'étape N (1-13, défaut: 13)"
    )
    parser.add_argument(
        "--job-id", default=None,
        help="Réutiliser un job_id existant (pour --start-from)"
    )
    parser.add_argument(
        "--no-pause", action="store_true",
        help="Ne pas attendre après la traduction (vérification manuelle)"
    )
    parser.add_argument(
        "--demo-seconds", type=int, default=None,
        help="Tronquer à N secondes après séparation (itération rapide)"
    )
    args = parser.parse_args()

    config_path = ROOT / args.config
    if not config_path.exists():
        print(f"❌  Fichier de configuration introuvable : {config_path}")
        print(f"   Créez config.yaml à la racine du projet ou utilisez --config <chemin>")
        sys.exit(1)

    cfg = load_config(config_path)
    print(f"✅  Config chargée : {config_path}")

    # ── Support dossier : boucle sur tous les .mp4 ────────────────────────────
    input_path = Path(_g(cfg, "input", "video_path", default=""))
    if not input_path.is_absolute():
        input_path = ROOT / input_path

    if input_path.is_dir():
        videos = sorted(input_path.glob("*.mp4"))
        if not videos:
            print(f"❌  Aucune vidéo .mp4 trouvée dans : {input_path}")
            sys.exit(1)
        print(f"📂  Dossier détecté — {len(videos)} vidéo(s) à traiter :")
        for v in videos:
            print(f"     • {v.name}")
        for video in videos:
            print(f"\n{'#'*62}")
            print(f"  Traitement : {video.name}")
            print(f"{'#'*62}")
            # Nouveau job_id par vidéo sauf si --job-id spécifié (cas reprise)
            job_id_override = args.job_id if len(videos) == 1 else None
            run_pipeline(str(video), cfg, argparse.Namespace(
                **{**vars(args), "job_id": job_id_override}
            ))
    elif input_path.is_file():
        run_pipeline(str(input_path), cfg, args)
    else:
        print(f"❌  Chemin introuvable : {input_path}")
        print(f"   Vérifiez 'input.video_path' dans {config_path}")
        sys.exit(1)
