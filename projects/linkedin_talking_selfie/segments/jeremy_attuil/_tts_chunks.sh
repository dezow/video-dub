#!/usr/bin/env bash
# Jeremy v2 chunked TTS — 5 segments, temperature 1.0
# Run from repo ROOT. Uses .venv_qwen_tts.
set -euo pipefail

cd /media/adam/ssd1to/ClaudeCode_video-dub
source .venv_qwen_tts/bin/activate

DIR=projects/linkedin_talking_selfie/segments/jeremy_attuil
REF="$DIR/voice_reference.wav"

declare -a CHUNKS=(
"J'ai perdu quarante mille euros sur un virement... En trois minutes ! C'était il y a quelques années, quand je gérais des restaurants."
"Un fournisseur. Un mail. Un nouveau rib. « Merci de mettre à jour vos coordonnées. » On met à jour. On paie. L'argent part chez un fraudeur ! Le vrai fournisseur, lui, attend toujours."
"Ce qui m'a tué : personne n'avait fait d'erreur. Personne ! Pas de négligence. Pas d'inattention... Juste un process sans filet."
"En 2024, une entreprise française sur deux a subi une tentative de fraude au virement. Et le principal problème identifié par les daf : aucun contrôle automatique sur les iban."
"C'est exactement pour ça qu'on a construit la vérification iban automatique dans Libeo. Chaque iban contrôlé avant tout paiement. Automatiquement. Ce que j'aurais voulu avoir à l'époque. Vous avez déjà vécu ça ?"
)

for i in "${!CHUNKS[@]}"; do
  idx=$(printf "%02d" "$i")
  OUT="$DIR/tts_chunk_${idx}.wav"
  echo "=== Chunk $idx (${#CHUNKS[$i]} chars) ==="
  python 04_tts/tts_qwen_clone.py \
    --text "${CHUNKS[$i]}" \
    --ref-audio "$REF" \
    --language "French" \
    --output "$OUT" \
    --temperature 1.0 \
    --repetition-penalty 1.05 \
    --seed $((42 + i)) \
    --max-tokens 2048
done

echo "=== Concat ==="
cd "$DIR"
rm -f _concat.txt
for i in 00 01 02 03 04; do
  echo "file 'tts_chunk_${i}.wav'" >> _concat.txt
done
ffmpeg -y -f concat -safe 0 -i _concat.txt -c copy tts_qwen3_full.wav 2>&1 | tail -3
rm _concat.txt
ffprobe -v error -show_entries format=duration -of csv=p=0 tts_qwen3_full.wav
echo "Done: $(pwd)/tts_qwen3_full.wav"
