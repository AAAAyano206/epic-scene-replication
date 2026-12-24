#!/usr/bin/env bash
# R6 candidate runner (DSH-authored). Invoked by: p1_controller.py launch --round r6
# Private host facts come from env (never stored in this public file):
#   P1_RSH        ssh wrapper command, e.g. bash .runtime/g43/r
#   P1_REMOTE_ROOT per-round remote dir holding blender + assets/ + src/
set -euo pipefail
cd "$(dirname "$0")/../../../.."
: "${P1_RSH:=bash .runtime/g43/r}"
: "${P1_REMOTE_ROOT:?set P1_REMOTE_ROOT}"
read -r -a RSH <<< "$P1_RSH"
remote() { "${RSH[@]}" b "$1"; }
RLIB='$PWD/xlibs/root/usr/lib/x86_64-linux-gnu'

echo "[runner] formal render (bg+shadow EXR, 1920x1080, 128 samples, yaw 0, exposure 0)"
remote "cd $P1_REMOTE_ROOT && rm -rf out/r6-formal out/r6-final && LD_LIBRARY_PATH=$RLIB timeout 900 ./blender-4.5.3-linux-x64/blender -b -P src/render_stage_r6.py -- --root assets --out out/r6-formal --hdri stadium_exterior_8k.hdr --passes bg,shadow --yaw 0 --exposure 0 --samples 128 --width 1920 --height 1080 --gpu 0 --format exr --rework 1 --r6parts 1 > logs/r6-formal.log 2>&1"
echo "[runner] linear premultiplied over composite -> PNG16"
remote "cd $P1_REMOTE_ROOT && LD_LIBRARY_PATH=$RLIB timeout 600 ./blender-4.5.3-linux-x64/blender -b -P src/compose_linear.py -- --dir out/r6-formal --out out/r6-final --exposure ${P1_EXPOSURE:-0} > logs/r6-final-compose.log 2>&1"
echo "[runner] pull"
rm -rf .runtime/p1/r6-export .runtime/p1/r6-final
mkdir -p .runtime/p1/r6-export
remote "cd $P1_REMOTE_ROOT && tar cf - out/r6-final" | tar xf - -C .runtime/p1/r6-export
mv .runtime/p1/r6-export/out/r6-final .runtime/p1/r6-final
rmdir .runtime/p1/r6-export/out 2>/dev/null || true
rmdir .runtime/p1/r6-export 2>/dev/null || true
ls -la .runtime/p1/r6-final
echo "[runner] done"
