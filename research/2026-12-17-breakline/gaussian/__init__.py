"""Camera-calibrated 3D Gaussian district for the Breakline shot."""

from .district import (
    ASSET_PATH,
    DEFAULT_PLACEMENT,
    FACADE_PATHS,
    GaussianDistrict,
    Placement,
    blender_camera_packet,
    write_camera_packet,
)

__all__ = [
    "ASSET_PATH",
    "DEFAULT_PLACEMENT",
    "FACADE_PATHS",
    "GaussianDistrict",
    "Placement",
    "blender_camera_packet",
    "write_camera_packet",
]
