set -e
variant=$1
shift
s=skills/harbor-aftershock
p=.runtime/gl/bin/python
export VECLIB_MAXIMUM_THREADS=1
"$p" "$s/stage.py" --build "$variant" --modules traffic district wreck hardware weather director > ".runtime/aftershock/$variant-build.log" 2>&1
"$p" "$s/stage.py" --scene "$variant" --tag "$variant" --width 1024 --spp 5 --frames "$@" > ".runtime/aftershock/$variant-render.log" 2>&1
