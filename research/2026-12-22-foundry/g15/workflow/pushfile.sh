#!/bin/bash
set -eu
b=.runtime/foundry12
src=$1;dst=$2
h=$(shasum -a256 "$src"|cut -d' ' -f1)
bash $b/r "set -e;cat >'$dst';test \$(sha256sum '$dst'|cut -d' ' -f1) = $h" <"$src"
