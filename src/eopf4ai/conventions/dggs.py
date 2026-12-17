"""Zarr projection convention"""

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
        "dggs": {
            "name": "healpix",
            "indexing_scheme": grid.indexing,
            "refinement_level": grid.level,
            "spatial_dimension": "cell_id",
            "ellipsoid": {
                "name": "WGS84",
                "semi_major_axis": 6378137.0,
                "inverse_flattening": 298.257223563,
            },
        },
        "eopf4ai:cell_id_start": 4 ** (29 - grid.level),
        "eopf4ai:cell_id_step": 2 * 4 ** (29 - grid.level),
        "eopf4ai:bbox": [-180, -90, 180, 90],
    }
