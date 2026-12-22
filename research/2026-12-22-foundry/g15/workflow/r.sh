#!/bin/bash
# Private deployment settings are always supplied at runtime.
set -euo pipefail
host=${H3_HOST:?SSH alias required}
[[ "${SERVER:-s}" = second-s ]] && host=${ENCODE_HOST:?SSH alias required}
where=${H3_WORKDIR:?dedicated shared path required}
if [[ "${NODEFILE:-path}" = path15 ]];then where=${H3_SECOND_WORKDIR:?second dedicated path required};fi
[[ "$where" =~ ^/[A-Za-z0-9._/-]+$ && "$where" != *..* ]]
[[ "$host" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]
ssh -o BatchMode=yes "$host" "cd '$where' && $*"
