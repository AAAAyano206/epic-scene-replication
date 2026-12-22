#!/bin/bash
set -eu
v=.runtime/foundry12
a=$1;name=$2;clip=$3;seed=$4
bash $v/r "set -e;test ! -e logs/$name.receipt;test -s clips/$clip.npz; mkdir $name.request;nohup setsid bash worker/job.sh $a $name $clip $seed >$name.trace 2>&1 </dev/null & echo $name \$!"
