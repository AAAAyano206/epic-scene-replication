"""Link the independent 24 Hz ID renderer to the same converged police-car states."""
from pathlib import Path
import importlib.util,json,os
seated=os.getenv("BEARING_SEAT")=="1"
import numpy as np
refit=os.getenv("BEARING_REFIT")=="1"
d=Path(__file__).resolve().parents[1]
def configure_scene(scene):
    motion=d.parents[1]/('.runtime/bearing-refit' if refit else '.runtime/bearing-seat' if seated else '.runtime/bearing-motion')
    scene.CACHE_PATH=motion/'buckle-feedback.npz'
    scene.STRUCTURE_PATH=motion/'structure-feedback.npz'
    feedback=np.loadtxt(d/('refit' if refit else 'seat' if seated else 'dynamics')/'response-feedback.tsv',skiprows=1)
    scene.EVENT_START=int(json.loads((d/('refit' if refit else 'seat' if seated else 'dynamics')/'solve.json').read_text())['secondary_glass_event_frame_for_render'])
def transform_world(scene,world):
    spec=importlib.util.spec_from_file_location('bearing_setup',d/('refit' if refit else 'seat' if seated else 'dynamics')/'setup.py')
    setup=importlib.util.module_from_spec(spec);spec.loader.exec_module(setup)
    setup.apply(world)
    scene.delay_secondary_events(world['events'])
