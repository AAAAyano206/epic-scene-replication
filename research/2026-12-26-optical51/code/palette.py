"""Semantic material palette for the scanned 2012 Toyota Camry parts list.

``classify`` is deliberately name-driven: the structural IDs do not specify optical properties.  Numeric prefixes are element labels, not part names.  Numeric suffixes are preserved as geometry. Null/connector records are omitted, while
left/right spellings are normalised to the same material family.
"""
from __future__ import annotations

import re

CATEGORIES = frozenset({
    "paint", "windshield", "glass", "seal", "black", "chrome", "alloy",
    "tire", "rotor", "grille", "headlight", "taillight", "mirror",
    "seat", "interior", "dashboard", "steering", "underbody", "metal",
    "ignore",
})

_GHOST = re.compile(r"\.\d+$")
_LEADING_ID = re.compile(r"^(?:[lr]_)?\d+_")

_PAINT = {
    "frontdoorouter", "frontdoorouterr",
    "reardoorouter", "reardoorouterr",
    "roofouter", "fenderfront", "fenderfrontr",
    "hoodouter", "trunkouter", "sidepanel", "sidepanelr",
    "uppertailleft", "uppertarilbridge",
    "bumperfront", "bumperrear",
    "bumperfrontcover", "bumperrearcover",
    "bumperextra1", "bumperextra2",
}

_DOOR_GLASS = {
    "doorfrontwindow", "doorfrontwindowr",
    "doorrearwindow", "doorrearwindowsmall",
    "doorearwindowr",
}

_ROTORS = {
    "rotor", "rotorr", "disk", "diskr",
    "hubdiskrear", "hubdiskrearr", "hubdisk2", "hubdisk2r",
}


def _core(name: str) -> str:
    """Strip export labels (and any repeated numeric prefix)."""
    value = str(name).strip().lower()
    while _LEADING_ID.match(value):
        value = _LEADING_ID.sub("", value, count=1)
    return value


def classify(pid: int, name: str) -> str:
    """Return one palette class for a finite-element part.

    The first windshield/rear-window layer is the canonical glazing surface;
    its other laminate layers are visual duplicates and are ignored.
    """
    del pid  # Element ids are stable but do not carry material information.
    raw = str(name).strip().lower()
    if not raw:
        return "ignore"

    # Repeat shells and placeholder nodes do not describe a visible surface.
    if "null" in raw or "spot weld" in raw:
        return "ignore"

    core = _GHOST.sub("", _core(raw))

    # Keep exactly one layer from each laminated glazing group.  The
    # mid-layer is the canonical entry in this export (first occurrence).
    if "windshield" in raw:
        return "ignore" if ("_top" in raw or "_bottom" in raw) else "windshield"
    if "windowrear" in raw:
        return "ignore" if ("_top" in raw or "_bottom" in raw) else "glass"

    if "headlight" in core:
        return "headlight"
    if "taillight" in core:
        return "taillight"
    if "mirror" in core:
        return "mirror"
    if "grille" in core or "grill" in core:
        return "grille"

    if core in _DOOR_GLASS:
        return "glass"

    # Painted exterior skin; inner panels and reinforcements stay metal.
    if core in _PAINT:
        return "paint"

    # Wheels and brakes are kept separate from generic metal.
    if "tirerim" in core:
        return "alloy"
    if "tire" in core:
        return "tire"
    if core in _ROTORS:
        return "rotor"

    # Occupant compartments take precedence over the generic trim rule.
    if "steeringwheel" in core or "steeringcol" in core:
        return "steering"
    if "seat" in core or "headrest" in core:
        return "seat"
    if ("dash" in core or "ipbeam" in core or "radio" in core
            or "display" in core or "passairbag" in core
            or "passkneeairbag" in core or "driverkneeairbag" in core):
        return "dashboard"
    if ("windowframetrim" in core or "weatherstrip" in core
            or "gasket" in core or "seal" in core):
        return "seal"
    if "trim" in core or "console" in core or "shelfpanel" in core:
        return "interior"
    if ("doorrearpanel" in core or "doorfrontpassengerfoam" in core
            or "tray" in core or "airbag" in core):
        return "interior"

    # Exterior soft/rubber parts read as black even when they sit low down.
    if ("foam" in core or "rubber" in core
            or core in {"coolant", "coolanttrim", "radiatortrim",
                        "radiatorfanhousing", "battery"}
            or "black" in core):
        return "black"

    # Lower body, suspension, exhaust and (non-disc) brakes.
    under_markers = (
        "floor", "rocker", "tunnel", "subframe", "subfram", "subfame",
        "subrame", "subfrarme", "suspro", "susppro", "suspen", "exhaust",
        "gastank", "gas tank", "fuel", "aarm", "spindle", "hub", "brake",
        "breakboost", "steeringrack", "shock", "strut", "spring",
        "antisway", "swaybar", "driveshaft", "axle", "differential",
        "oilpan", "wheelhous", "wheelwell", "underbody",
    )
    if any(marker in core for marker in under_markers):
        return "underbody"

    # The remaining body-in-white, powertrain, brackets and fasteners are
    # unpainted metal.  Unknown records fail closed to metal, never to a
    # guessed bright, glass or painted material.
    return "metal"
