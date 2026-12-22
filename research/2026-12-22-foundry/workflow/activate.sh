set -euo pipefail
w=.runtime/foundry-rsi;f=research/2026-12-22-foundry
round=$1;n=$2
base=$f/$round/programs
bash "$w/r.sh" "test ! -e $n.request && test ! -e clips/$n.npz"
for ext in expr field.npz;do
 file=$n.$ext
 h=$(shasum -a256 "$base/$file"|cut -d' ' -f1)
 bash "$w/r.sh" "cat >clips/$file && test \$(sha256sum clips/$file|cut -d' ' -f1) = $h" < "$base/$file"
done
bash "$w/r.sh" "set -e;ln -s load.npz clips/$n.npz;ln -s held.mp4 clips/$n.mp4;ln -s held.rgb clips/$n.rgb"
