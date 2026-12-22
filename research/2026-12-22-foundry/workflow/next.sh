set -euo pipefail
w=.runtime/foundry-rsi;f=research/2026-12-22-foundry;py=.runtime/gl/bin/python
for i in {1..500};do test -e "$w/base.collected" && test -e "$w/geo.collected" && break;sleep 4;done
export OPENBLAS_NUM_THREADS=1
"$py" "$f/evolve/next.py" "$w/test/geo-flow.npz"
bash "$w/send.sh" worker/transport.py
bash "$w/activate.sh" g5 revise
SERVER=second-s bash "$w/r.sh" 'source ../minimax-h3/env.sh;CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -n 10 python worker/check.py clips/geo.npz clips/revise.npz'
bash "$w/submit.sh" 5 revise revise 9652242
bash "$w/submit.sh" 6 control geo 9652242
bash "$w/await.sh" g5 revise 3 > "$w/revise.log" 2>&1 & x=$!
bash "$w/await.sh" g5 control 2 > "$w/control.log" 2>&1 & y=$!
wait "$x";wait "$y"
bash "$w/finish.sh" g5 control revise
