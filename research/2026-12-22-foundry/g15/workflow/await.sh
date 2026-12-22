#!/bin/bash
set -euo pipefail
w=.runtime/foundry12
round=$1;n=$2;gpu=$3
bash $w/r "for i in {1..800};do if test -f logs/$n.sampled;then exit 0;fi;sleep 3;done;exit 5"
if ! bash $w/r "test -f logs/$n.complete";then
 SERVER=second-s bash $w/r "bash worker/export.sh $n"
fi
bash $w/collect "$round" "$n" "$gpu"
