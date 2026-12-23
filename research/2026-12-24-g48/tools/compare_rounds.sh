#!/usr/bin/env bash
# Build direct-playable side-by-side comparisons: left = bare H3 (same seed), right = round take.
# Usage: bash tools/compare_rounds.sh <round> [<round> ...]
# Writes review/compare-bare-vs-<round>.mp4 (original speed) and ...-slow4x.mp4 (each of 96 frames held 4x).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
for round in "$@"; do
  inputs=(); filters=""; layout=""; idx=0; row=0
  for cand in media/${round}-s[0-9]-96.mp4; do
    [ -e "$cand" ] || continue
    sfx="$(basename "$cand" | sed -E "s/^${round}-s([0-9]+)-96\.mp4$/\1/")"
    # p3-tr-shuf-bc holds seeds 9653172/9653173 under local suffixes s1/s2; map to bare s2/s3.
    bare_sfx="$sfx"; case "$round" in *shuf-bc*) bare_sfx=$((sfx+1));; esac
    bare="media/bare-s${bare_sfx}-96.mp4"
    [ -e "$bare" ] || { echo "missing bare for seed $sfx" >&2; exit 2; }
    for src in "$bare" "$cand"; do
      if [ "$idx" -gt 0 ]; then inputs+=(-i "$src"); else inputs+=(-i "$src"); fi
      filters+="[${idx}:v]scale=448:208,setpts=PTS-STARTPTS[v${idx}];"
      layout+="$(( (idx % 2) * 448 ))_$(( (idx / 2) * 208 ))|"
      idx=$((idx+1))
    done
  done
  [ "$idx" -ge 2 ] || { echo "no candidate media for $round"; continue; }
  layout="${layout%|}"
  labels=""; for ((j=0;j<idx;j++)); do labels+="[v${j}]"; done
  echo "compare $round: $((idx/2)) seeds -> review/compare-bare-vs-${round}.mp4"
  ffmpeg -v error -y "${inputs[@]}" -filter_complex "${filters}${labels}xstack=inputs=${idx}:layout=${layout}:fill=black,format=yuv420p" \
    -frames:v 96 -r 24 -an -c:v libx264 -crf 20 -preset veryfast -movflags +faststart \
    "review/compare-bare-vs-${round}.mp4"
  # slow 4x: rebuild with setpts per input
  filters=""; for ((j=0;j<idx;j++)); do filters+="[${j}:v]scale=448:208,setpts=4.0*(PTS-STARTPTS)[v${j}];"; done
  ffmpeg -v error -y "${inputs[@]}" -filter_complex "${filters}${labels}xstack=inputs=${idx}:layout=${layout}:fill=black,fps=24,format=yuv420p" \
    -t 16 -an -c:v libx264 -crf 22 -preset veryfast -movflags +faststart \
    "review/compare-bare-vs-${round}-slow4x.mp4"
done
