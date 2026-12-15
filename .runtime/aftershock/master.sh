set -eu
s=skills/harbor-aftershock
export VECLIB_MAXIMUM_THREADS=1
p=.runtime/gl/bin/python
d=.runtime/aftershock
if [ "${1:-}" != resume ]; then
    "$p" "$s/stage.py" --build aftershock --modules traffic district wreck hardware weather director clearance > "$d/final-build.log" 2>&1
fi
"$p" "$s/stage.py" --scene aftershock --tag picture --width 1280 --spp 6 --frames $("$p" -c 'p=[64,35,334,211,187,147,0,29,274,350,365,97,130,153,242,310,175,55,76,381];print(*p,*(i for i in range(384) if i not in p))') > "$d/final-render.log" 2>&1
