#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
exr=${1:?usage: run-stream.sh EXR_DIRECTORY METADATA_JSON OUTPUT_DIRECTORY [GPU_INDEX]}
metadata=${2:?metadata JSON required}
output=${3:?output directory required}
gpu=${4:-6}
python=${PYTHON:-python3}
mkdir -p "$(dirname "$output")"

pack_args=("$here/stream_pack.py" --input "$exr" --output "$output" --metadata "$metadata")
if [[ ${CONSUME_EXR:-0} == 1 ]]; then pack_args+=(--consume-source); fi
PYTHONPATH=${PYTHONPATH:-} "$python" "${pack_args[@]}" >"${output}.pack.log" 2>&1 &
pack_pid=$!
ngx_pid=
cleanup() {
  if [[ -n ${ngx_pid:-} ]]; then kill "$ngx_pid" 2>/dev/null || true; fi
  kill "$pack_pid" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

first=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["frames"][0]["stem"])' "$metadata")
while [[ ! -f "$output/frames.txt" || ! -f "$output/$first.mv" ]]; do
  kill -0 "$pack_pid" 2>/dev/null || { wait "$pack_pid"; exit $?; }
  sleep 0.25
done
STREAM_INPUT=1 CONSUME_INPUTS=${CONSUME_INPUTS:-1} \
  bash "$here/run-ngx.sh" "$output" "$gpu" >"${output}.ngx.log" 2>&1 &
ngx_pid=$!

while kill -0 "$pack_pid" 2>/dev/null && kill -0 "$ngx_pid" 2>/dev/null; do sleep 0.5; done
if kill -0 "$pack_pid" 2>/dev/null && ! kill -0 "$ngx_pid" 2>/dev/null; then
  ngx_status=0
  wait "$ngx_pid" || ngx_status=$?
  kill "$pack_pid" 2>/dev/null || true
  wait "$pack_pid" 2>/dev/null || true
  exit "$ngx_status"
fi
if ! wait "$pack_pid"; then
  kill "$ngx_pid" 2>/dev/null || true
  wait "$ngx_pid" 2>/dev/null || true
  exit 1
fi
wait "$ngx_pid"
ngx_pid=
trap - INT TERM EXIT
printf 'Streaming DLSS completed for %s\n' "$output"
