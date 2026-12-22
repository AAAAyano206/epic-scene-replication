set -eu
w=.runtime/foundry-rsi
f=research/2026-12-22-foundry
COPYFILE_DISABLE=1 tar -C "$f" -cf - "$@"|bash $w/r.sh 'tar xf -'
