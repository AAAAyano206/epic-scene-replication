#!/bin/bash
set -eu
a=.runtime/foundry12
bash "$a/await" "$1" "$2" 2 >"$a/$2.post" 2>&1 & p=$!
bash "$a/await" "$1" "$3" 3 >"$a/$3.post" 2>&1 & q=$!
wait "$p"
wait "$q"
bash "$a/finish" "$@"
