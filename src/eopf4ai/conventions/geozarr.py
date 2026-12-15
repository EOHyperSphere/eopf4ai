"""Compose the Zarr conventions requested by a cube profile."""

from ..model import GeoZarr, Grid
from . import proj, spatial


def geozarr_attributes(grid: Grid, requirements: GeoZarr) -> dict:
    """Build the profile's convention metadata from a grid."""
    modules = {"proj": proj, "spatial": spatial}
    attributes = {}
    for item in requirements.conventions:
        attributes.update(modules[item.name].attributes(grid))
    return {
        "zarr_conventions": [
            modules[item.name].CONVENTION for item in requirements.conventions
        ],
        **{name: attributes[name] for name in requirements.required_attributes},
    }
