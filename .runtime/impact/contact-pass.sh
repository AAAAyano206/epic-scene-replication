set -e
p=.runtime/gl/bin/python
s=skills/harbor-impact
export VECLIB_MAXIMUM_THREADS=1
"$p" "$s/pickups.py" > .runtime/impact/pickups.log 2>&1
"$p" "$s/panel_check.py" > .runtime/impact/panel-check.log 2>&1
tail -2 .runtime/impact/panel-check.log |cut -b1-170
"$p" "$s/contact_check.py" final > .runtime/impact/contact-last.log 2>&1
"$p" "$s/traffic_check.py" > .runtime/impact/traffic-last.log 2>&1
tail -2 .runtime/impact/traffic-last.log
"$p" "$s/longitudinal.py" > .runtime/impact/last-fit.log 2>&1
PYTHONPATH="$s" "$p" -c 'from verify import check_geometry; print(check_geometry())'
