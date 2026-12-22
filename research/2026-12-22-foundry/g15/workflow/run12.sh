#!/bin/bash
set -eu
b=.runtime/foundry12
bash $b/deploy-panel g12 seams
bash $b/submit 6 seams seams 9652242
bash $b/pair g12 base12 seams
