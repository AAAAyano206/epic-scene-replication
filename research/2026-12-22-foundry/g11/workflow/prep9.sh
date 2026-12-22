#!/bin/bash
set -eu
b=.runtime/foundry8; f=research/2026-12-22-foundry
cp $f/g8/programs/anchor.py $f/g9/programs/learned.py
.runtime/gl/bin/python $f/g8/bind.py g9 learned $f/g9/programs/learned.npz
bash $b/deploy g9 learned
bash $b/check2 g9 learned
