"""Local-coordinate specifications for the Forge vehicle detail pass.

Keeping these values independent of Blender makes it possible to reject a
detail pass that accidentally expands the collision silhouette before a long
render is submitted.
"""

from __future__ import annotations


POLICE_HALF_BOUNDS = (0.99, 2.525, 1.60)

POLICE_UNDERBODY = {
    # Visible underside skin sits at z~=0.06 in Switchyard.  Earlier values
    # above 0.20 m were hidden behind its broad floor pan in rollover views.
    "rails": ((-0.42, -0.02, 0.065), (0.42, -0.02, 0.065)),
    "crossmembers_y": (-1.80, -0.80, 0.30, 1.26),
    "fuel_tank": (0.33, -1.11, 0.060),
    "engine_sump": (0.0, 1.32, 0.065),
    "rear_diff": (0.0, -1.49, 0.080),
}


def validate() -> dict[str, object]:
    police_x, police_y, police_z = POLICE_HALF_BOUNDS
    assert all(abs(x) <= police_x and -police_y <= y <= police_y and 0 <= z <= police_z
               for key, value in POLICE_UNDERBODY.items() if key != "crossmembers_y"
               for x, y, z in ([value] if key not in {"rails"} else value))
    assert all(-police_y <= y <= police_y for y in POLICE_UNDERBODY["crossmembers_y"])
    return {
        "independent_body_seams_added": False,
        "independent_pickup_front_parts_added": False,
        "police_crossmembers": len(POLICE_UNDERBODY["crossmembers_y"]),
        "changes_vehicle_roots": False,
        "changes_wheelbase": False,
        "changes_animation": False,
    }
