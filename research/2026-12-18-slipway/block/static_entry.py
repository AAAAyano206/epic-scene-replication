"""Run ROOTPACK capture as a vehicle-free static RGBD survey."""
from __future__ import annotations

import os
from pathlib import Path
import sys


rootpack = Path(os.environ["ROOTPACK"])
slipway = Path(os.environ["SLIP"])
sys.path.insert(0, str(slipway / "block"))
sys.path.insert(0, str(rootpack / "stage"))
capture = rootpack / "stage/capture.py"
source = capture.read_text(encoding="utf-8")
source = source.replace(
    "    at(frames,state,objects,cars,cam,impacts,useproof)",
    "    at(frames,state,objects,cars,cam,impacts,useproof)\n"
    "    import static_patch\n"
    "    static_patch.install(cam,frames,track,cars,vault,rigs)",
)
source = source.replace(
    "    from stage import traffic\n    traffic.install(track,frames,step)",
    "    os.environ['TRAFFIC']='0'\n    from stage import traffic\n    traffic.install(track,frames,step)",
)
source = source.replace(
    "    from impact import stage as debris\n    debris.build(track,frames,step)",
    "    print('STATIC RGBD debris disabled',flush=True)",
)
source = source.replace(
    "    from crush import install as apply_travel\n    apply_travel(cars,data[\"names\"],frames,hz,track,ROOT)",
    "    print('STATIC RGBD suspension adapter disabled',flush=True)",
)
source = source.replace(
    "    from stage import powder\n    powder.install(s,cam,os.environ.get(\"POWDER\",ROOT/\"powder\"),frames,hz)",
    "    print('STATIC RGBD powder disabled',flush=True)",
)
source = source.replace("    fx=Wake(state,events)", "    fx=None")
source = source.replace(
    "        for j,car in cars.items():\n            fleet.pose(car,*a[j,6:8],fr/hz,0,0)",
    "        pass  # static RGBD: vehicle poses disabled",
)
source = source.replace(
    "        if body:body.apply(index)\n        else:crush.set_crush(dents,fr/hz)",
    "        pass  # static RGBD: structural animation disabled",
)
source = source.replace("        chassis.apply(cars,lights,a,index)", "        pass  # static RGBD: vehicle lights disabled")
source = source.replace("        rigs.update(a,tension[index])", "        pass  # static RGBD: cable animation disabled")
source = source.replace("        if fx:fx.update(index)", "        pass  # static RGBD: effects disabled")
scope = {"__file__": str(capture), "__name__": "__main__"}
exec(compile(source, str(capture), "exec"), scope)
