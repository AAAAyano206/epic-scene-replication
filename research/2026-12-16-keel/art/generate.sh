#!/usr/bin/env bash
set -eo pipefail
export H3_IMAGE_PORT="${2:?port}"
bash launch.sh image "$1" "$2" "$3" &
worker=$!
trap 'if kill -0 "$worker" 2>/dev/null; then kill -TERM "$worker";fi;wait "$worker" || :' EXIT
bash stills.sh stills.list >stills.events 2>&1
