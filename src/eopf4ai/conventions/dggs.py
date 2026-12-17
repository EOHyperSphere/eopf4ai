"""Zarr projection convention"""

from ..model import Grid
from ..healpix_model import HealpixGrid

CONVENTION = {
    "uuid": "7b255807-140c-42ca-97f6-7a1cfecdbc38",
    "name": "dggs",
    "schema_url": (
        "https://raw.githubusercontent.com/zarr-conventions/"
        "dggs/refs/tags/v1/schema.json"
    ),
    "spec_url": "https://github.com/zarr-conventions/dggs/blob/v1/README.md",
}


def attributes(grid: HealpixGrid) -> dict:
    """Describe the grid's coordinate reference system."""
    return {
        "dggs:name": "healpix",
        "dggs:indexing_scheme": "zuniq",
        "dggs:refinement_level": grid.level,
        "dggs:spatial_dimension": "cell_id",
        "dggs:ellipsoid": "wgs84"
    }
