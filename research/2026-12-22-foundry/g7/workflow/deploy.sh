set -eu
a=.runtime/foundry6;f=research/2026-12-22-foundry
g=$1;n=$2
bash $a/r "test ! -e clips/$n.npz"
for ext in py state.npz;do
 h=$(shasum -a256 "$f/$g/programs/$n.$ext"|cut -d' ' -f1)
 bash $a/r "cat >clips/$n.$ext && test \$(sha256sum clips/$n.$ext | cut -d' ' -f1) = $h" < "$f/$g/programs/$n.$ext"
done
bash $a/r "set -e;cd clips;ln -s load.npz $n.npz; ln -s held.mp4 $n.mp4;ln -s held.rgb $n.rgb"
