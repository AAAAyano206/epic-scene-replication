set -euo pipefail
w=.runtime/foundry-rsi
round=$1;n=$2;gpu=$3
bash $w/r.sh "for i in {1..800};do if test -f logs/$n.sampled;then exit 0;fi;sleep 3;done;exit 5"
if ! bash $w/r.sh "test -f logs/$n.complete";then
 SERVER=second-s bash $w/r.sh "bash worker/export.sh $n"
fi
bash $w/collect.sh "$round" "$n" "$gpu"
