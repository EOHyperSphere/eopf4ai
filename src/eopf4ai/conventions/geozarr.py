"""Compose the Zarr conventions requested by a cube profile."""
from ..healpix_model import HealpixGrid, HealpixGeoZarr
from ..model import GeoZarr, Grid
from . import proj, spatial, dggs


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


def healpix_geozarr_attributes(grid: HealpixGrid, requirements: HealpixGeoZarr) -> dict:
    """Build the profile's convention metadata from a grid."""
    modules = {"dggs": dggs, "spatial": spatial}
    attributes = {}
    for item in requirements.conventions:
        attributes.update(modules[item.name].attributes(grid))
    return {
        "zarr_conventions": [
            modules[item.name].CONVENTION for item in requirements.conventions
        ],
        **{name: attributes[name] for name in requirements.required_attributes},
    }
