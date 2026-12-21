#!/bin/bash
# Reproduce in a separate working directory using the Crosshaul worker with licensed weights.
set -euo pipefail
: "${H3_BASE:?}" "${PORT:?}"
case "$1" in
 image|video)
  export RESIDENT_VAE=1 SGLANG_AUTO_NUMA_BIND=0
  if test "$1" = video;then
   exec numactl --cpunodebind="${NODES:?}" --interleave="$NODES" bash worker/launch.sh video "${GPU:?}" "$PORT" "${MASTER_PORT:?}"
  fi
  exec bash worker/launch.sh image "${GPU:?}" "$PORT" "${MASTER_PORT:?}";;
 stills) bash worker/take.sh image "$PORT" halt pass empty cash bridge release visor exit inside unhook;;
 action) bash worker/take.sh video "$PORT" halt pass bridge empty inside exit cash visor unhook release;;
 pickups) bash worker/take.sh video "$PORT" clear secure haul river;;
 *) exit 2;;
esac
