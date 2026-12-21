#!/bin/bash
# Run in an isolated work directory on the licensed H3 host. One finite batch per service.
set -euo pipefail
: "${H3_BASE:?provide the existing model installation}"
: "${TOOLS:?path to Crosshaul worker scripts}"
: "${PORT:?supply free service port}"
case "${1:?mode}" in
 start)
   export RESIDENT_VAE=1
   if [[ ${KIND:?image or video} == video ]];then
      export SGLANG_AUTO_NUMA_BIND=0
      exec numactl --cpunodebind="${NODES:?set after checking free memory by node}" --interleave="$NODES" bash "$TOOLS/launch.sh" video "${GPU:?}" "$PORT" "${MASTER_PORT:?}"
   fi
   exec bash "$TOOLS/launch.sh" image "${GPU:?}" "$PORT" "${MASTER_PORT:?}" ;;
 stills) bash "$TOOLS/take.sh" image "$PORT" split cutpost blast pass horizon glass lock swarm median side span swallow ;;
 first) bash "$TOOLS/take.sh" video "$PORT" weight roof ambush squeeze ;;
 main) bash "$TOOLS/take.sh" video "$PORT" forked cutpost blast yaw look span rim strain mirror rush glass barrels swallow reinforce cover under cross hook swarm flash side vanish ;;
 *) exit 2;;
esac
