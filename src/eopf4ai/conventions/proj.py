"""Zarr projection convention"""

from ..model import Grid

CONVENTION = {
    "uuid": "f17cb550-5864-4468-aeb7-f3180cfb622f",
    "name": "proj",
    "schema_url": (
        "https://raw.githubusercontent.com/zarr-conventions/"
        "proj/refs/tags/v0.1/schema.json"
    ),
    "spec_url": "https://github.com/zarr-conventions/proj/blob/v0.1/README.md",
}


def attributes(grid: Grid) -> dict:
    """Describe the grid's coordinate reference system."""
    return {"proj:code": f"EPSG:{grid.epsg}"}
