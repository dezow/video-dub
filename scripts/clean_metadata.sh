#!/usr/bin/env bash
# clean_metadata.sh — supprime toute la metadata des fichiers du dossier
# où ce script est situé. Conçu pour anonymiser des fichiers avant upload
# YouTube / Insta / etc. depuis un Mac.
#
# Couches nettoyées :
#   1. EXIF / IPTC / XMP / ICC (via exiftool)             → toutes images
#   2. Container metadata MP4/MOV/MKV/WebM (via ffmpeg)   → toutes vidéos
#      sans re-encode (zéro perte qualité, ~2 sec/fichier)
#   3. macOS extended attributes : Quarantine, kMDItemWhereFroms,
#      Spotlight tags, etc. (via xattr)                   → tous fichiers
#
# Auto-installe exiftool + ffmpeg via Homebrew si absents.
# Crée un backup horodaté avant de toucher quoi que ce soit.
#
# Usage :
#   1. Place ce script dans le dossier à nettoyer
#   2. chmod +x clean_metadata.sh
#   3. ./clean_metadata.sh
#
# Sécurités :
#   - Confirmation interactive avant de toucher quoi que ce soit
#   - Backup automatique des originaux dans _originals_backup_<DATE>/
#   - Le script lui-même + les fichiers cachés (.xxx) ne sont JAMAIS touchés
#   - Si ffmpeg échoue sur une vidéo, le fichier est laissé intact

set -euo pipefail

# ── Self-locate ──────────────────────────────────────────────────────────
SCRIPT_PATH="${BASH_SOURCE[0]}"
SCRIPT_NAME="$(basename "$SCRIPT_PATH")"
SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
cd "$SCRIPT_DIR"

# ── Couleurs ─────────────────────────────────────────────────────────────
RED=$'\033[0;31m'
GREEN=$'\033[0;32m'
YELLOW=$'\033[1;33m'
BLUE=$'\033[0;34m'
DIM=$'\033[2m'
NC=$'\033[0m'

# ── Outils requis ────────────────────────────────────────────────────────
echo "${BLUE}[1/4]${NC} Vérification des outils…"

if ! command -v brew &>/dev/null; then
    echo "${RED}ERREUR${NC} : Homebrew n'est pas installé."
    echo
    echo "  Installe-le avec :"
    echo "    /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
    exit 1
fi

for tool in exiftool ffmpeg; do
    if ! command -v "$tool" &>/dev/null; then
        echo "${YELLOW}→ Installation de $tool via Homebrew…${NC}"
        brew install "$tool"
    else
        echo "  ${GREEN}✓${NC} $tool $(command -v "$tool" >/dev/null && "$tool" -version 2>&1 | head -1 | awk '{print $NF}' || echo "")"
    fi
done
echo "  ${GREEN}✓${NC} xattr (intégré macOS)"
echo

# ── Inventaire ───────────────────────────────────────────────────────────
echo "${BLUE}[2/4]${NC} Inventaire du dossier $SCRIPT_DIR"

# Extensions reconnues
IMG_EXT='jpg|jpeg|png|webp|heic|heif|tif|tiff|gif|bmp'
VID_EXT='mp4|mov|m4v|mkv|webm|avi|wmv|flv'

# Compter
n_total=0
n_images=0
n_videos=0
n_other=0

shopt -s nullglob
for f in "$SCRIPT_DIR"/*; do
    [[ -d "$f" ]] && continue
    base="$(basename "$f")"
    [[ "$base" == "$SCRIPT_NAME" ]] && continue
    [[ "$base" == .* ]] && continue
    n_total=$((n_total + 1))
    lc_base="$(echo "$base" | tr '[:upper:]' '[:lower:]')"
    if [[ "$lc_base" =~ \.($IMG_EXT)$ ]]; then
        n_images=$((n_images + 1))
    elif [[ "$lc_base" =~ \.($VID_EXT)$ ]]; then
        n_videos=$((n_videos + 1))
    else
        n_other=$((n_other + 1))
    fi
done

if [[ $n_total -eq 0 ]]; then
    echo "  ${YELLOW}Aucun fichier à nettoyer.${NC}"
    exit 0
fi

echo "  📷 images  : $n_images"
echo "  🎬 vidéos  : $n_videos"
echo "  📄 autres  : $n_other"
echo "  ${DIM}─────────${NC}"
echo "  TOTAL     : $n_total"
echo

# ── Confirmation utilisateur ─────────────────────────────────────────────
echo "${YELLOW}⚠️  Ce script va modifier IN-PLACE les $n_total fichiers ci-dessus.${NC}"
echo "    Un backup sera créé avant toute modification."
echo
read -r -p "Continuer ? [y/N] " confirm
if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
    echo "Annulé."
    exit 0
fi

# ── Backup ───────────────────────────────────────────────────────────────
BACKUP_DIR="$SCRIPT_DIR/_originals_backup_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"
echo
echo "${BLUE}[3/4]${NC} Backup → $(basename "$BACKUP_DIR")/"

# ── Boucle principale ────────────────────────────────────────────────────
done_images=0
done_videos=0
done_other=0
n_failed=0

for f in "$SCRIPT_DIR"/*; do
    [[ -d "$f" ]] && continue
    base="$(basename "$f")"
    [[ "$base" == "$SCRIPT_NAME" ]] && continue
    [[ "$base" == .* ]] && continue

    lc_base="$(echo "$base" | tr '[:upper:]' '[:lower:]')"

    # Backup
    cp -p "$f" "$BACKUP_DIR/"

    if [[ "$lc_base" =~ \.($IMG_EXT)$ ]]; then
        printf "  📷 %-50s " "$base"
        if exiftool -all= -overwrite_original "$f" >/dev/null 2>&1; then
            xattr -c "$f" 2>/dev/null || true
            echo "${GREEN}✓${NC}"
            done_images=$((done_images + 1))
        else
            echo "${RED}✗ exiftool failed${NC}"
            n_failed=$((n_failed + 1))
        fi

    elif [[ "$lc_base" =~ \.($VID_EXT)$ ]]; then
        printf "  🎬 %-50s " "$base"
        tmp="$SCRIPT_DIR/.cleaning_$base"
        if ffmpeg -hide_banner -loglevel error -y -i "$f" \
                  -map_metadata -1 -map_chapters -1 \
                  -c:v copy -c:a copy -movflags +faststart \
                  "$tmp" </dev/null 2>/dev/null; then
            mv "$tmp" "$f"
            exiftool -all= -overwrite_original "$f" >/dev/null 2>&1 || true
            xattr -c "$f" 2>/dev/null || true
            echo "${GREEN}✓${NC}"
            done_videos=$((done_videos + 1))
        else
            echo "${RED}✗ ffmpeg failed${NC}"
            rm -f "$tmp"
            n_failed=$((n_failed + 1))
        fi

    else
        # Tout le reste : tente exiftool (couvre PDF, MP3, DOCX EXIF, etc.)
        printf "  📄 %-50s " "$base"
        if exiftool -all= -overwrite_original "$f" >/dev/null 2>&1; then
            xattr -c "$f" 2>/dev/null || true
            echo "${GREEN}✓${NC}"
            done_other=$((done_other + 1))
        else
            xattr -c "$f" 2>/dev/null || true
            echo "${YELLOW}~ xattr only${NC}"
            done_other=$((done_other + 1))
        fi
    fi
done

# ── Résumé ───────────────────────────────────────────────────────────────
echo
echo "${BLUE}[4/4]${NC} Résumé"
echo "  📷 images  : $done_images / $n_images"
echo "  🎬 vidéos  : $done_videos / $n_videos"
echo "  📄 autres  : $done_other / $n_other"
[[ $n_failed -gt 0 ]] && echo "  ${RED}⚠ échecs${NC}  : $n_failed"

# ── Vérification sur 1 sample ────────────────────────────────────────────
echo
echo "${DIM}Vérification (sample, doit montrer uniquement infos techniques) :${NC}"
for f in "$SCRIPT_DIR"/*; do
    [[ -d "$f" ]] && continue
    base="$(basename "$f")"
    [[ "$base" == "$SCRIPT_NAME" ]] && continue
    [[ "$base" == .* ]] && continue
    sample="$f"
    break
done

if [[ -n "${sample:-}" ]]; then
    echo "${DIM}── $(basename "$sample") ──${NC}"
    leaks=$(exiftool "$sample" 2>/dev/null \
            | grep -iE "creator|author|software|maker|gps|comment|copyright|encoder|user|host|owner|artist" \
            | grep -viE "writing library|encoder.*lib|^Compression" \
            || true)
    if [[ -n "$leaks" ]]; then
        echo "${RED}  ⚠ Champs sensibles encore présents :${NC}"
        echo "$leaks" | sed 's/^/    /'
    else
        echo "  ${GREEN}✓${NC} Aucun champ sensible trouvé"
    fi
    xattrs=$(xattr -l "$sample" 2>/dev/null || true)
    if [[ -n "$xattrs" ]]; then
        echo "${RED}  ⚠ xattrs résiduels :${NC}"
        echo "$xattrs" | sed 's/^/    /'
    else
        echo "  ${GREEN}✓${NC} Aucun xattr macOS"
    fi
fi

echo
echo "${GREEN}✓ Terminé.${NC}"
echo "${DIM}Backup conservé : $BACKUP_DIR${NC}"
echo "${DIM}Supprime-le quand tu auras validé les fichiers nettoyés.${NC}"
