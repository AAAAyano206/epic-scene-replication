#!/usr/bin/env bash
set -eu
p=$(cd "$(dirname "$0")" && pwd)
m=$("${PYTHON:-python3}" -c 'import mujoco; print(mujoco.__path__[0])')
lib=$(find "$m" -maxdepth 1 \( -name 'libmujoco.*.dylib' -o -name 'libmujoco.so.*' \) |head -1)
"${CXX:-c++}" -std=c++17 -O3 -shared -fPIC -I"$m/include" "$p/world.cpp" "$lib" "-Wl,-rpath,$m" -o "${1:?output library}"
