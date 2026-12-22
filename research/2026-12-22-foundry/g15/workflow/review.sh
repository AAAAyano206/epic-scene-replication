#!/bin/bash
set -e
v=.runtime/foundry12;d=research/2026-12-22-foundry;py=.runtime/gl/bin/python
r=$1;id=$2;shift 2
arr=()
for n in "$@";do arr+=("$d/$r/outputs/$n.mp4");done
"$py" "$v/blind.py" "$id" "${arr[@]}"
