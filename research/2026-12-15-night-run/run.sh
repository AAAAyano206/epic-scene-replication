#!/bin/bash
# Run at the repository root on the Apple Silicon workstation.
set -eu
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
p=research/2026-12-15-night-run
b=.runtime/night-run
py=.runtime/splats/env/bin/python
bp=.runtime/gl/bin/python
o="$p/outputs"
mkdir -p "$o/frames" "$b/assets" "$p/logs" "$p/shots"
for i in .runtime/aftershock/{asphalt_02_diff.jpg,asphalt_02_disp.jpg,dark_brick_wall_diff.jpg,dark_brick_wall_disp.jpg,large_sandstone_blocks_diff.jpg,factory_brick_diff.jpg,modern_evening_street.hdr} .runtime/harbor-assets/pavement_02_diff_2k.jpg .runtime/impact/motors-{family-sedan,suv}-import-full.glb; do
  test -r "$i"
  if [ ! -e "$b/assets/${i##*/}" ]; then ln -s "$PWD/$i" "$b/assets/${i##*/}"; fi
done
clang -O3 -fobjc-arc -framework Metal -framework Foundation "$p/trace.m" -o "$b/trace"
for f in surface grain; do
  dst=grain
  if [ "$f" = surface ]; then dst=skin; fi
  clang++ -std=c++17 -O3 -dynamiclib "$p/$f.cpp" -o "$b/$dst.dylib"
done
"$py" "$p/test-motion.py" > "$p/logs/motion.json"
"$py" "$p/test-finish.py"
"$py" "$p/score.py" > "$b/sound.log"
"$py" "$p/textures.py"
"$bp" "$p/stage.py" > "$b/stage.log"
"$py" "$p/contacts.py"
for section in turn film; do
  spp=16
  if [ "$section" = film ]; then spp=12; fi
  "$py" "$p/take.py" "$b/$section.anim" "$spp" "$section"
  FORCE=1 /usr/bin/time -l "$b/trace" "$p/light.metal" "$o/night.bin" "$o/surface.bin" "$b/$section.anim" "$o/frames" 1920 > "$b/$section.log" 2> "$b/$section-mem.log"
done
"$py" "$p/finish.py" build
"$py" "$p/check-delivery.py"
"$py" "$p/hub-check.py"
"$py" "$p/review.py"
"$py" "$p/evidence.py" turn film

