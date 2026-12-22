#!/bin/bash
# Recover the original silent video stream if the API fails after pixel generation.
set -euo pipefail
key=${1:?take slug required}
[[ "$key" =~ ^[a-z0-9-]+$ ]]
id=$(grep -oE '[0-9a-f-]{36}' "logs/$key.receipt" | head -1)
[[ "$id" =~ ^[0-9a-f-]{36}$ ]]
test "$(cat "logs/$id.bytes")" = 331333632
test "$(stat -c%s "$(cat ramdir)/$id.raw")" = 331333632
test "$(grep -c '"event": "guide"' "logs/$key.jsonl")" = 14
test -s "logs/$id.video.mp4"
if ! test -s "takes/$key.mp4";then
    cp "logs/$id.video.mp4" "takes/$key.mp4"
fi
sha256sum "takes/$key.mp4"
