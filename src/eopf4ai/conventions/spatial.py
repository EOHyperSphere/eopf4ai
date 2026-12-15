"""Zarr spatial convention"""

from ..model import Grid

CONVENTION = {
    "uuid": "689b58e2-cf7b-45e0-9fff-9cfc0883d6b4",
    "name": "spatial",
    "schema_url": (
        "https://raw.githubusercontent.com/zarr-conventions/"
        "spatial/refs/tags/v0.1/schema.json"
    ),
    "spec_url": "https://github.com/zarr-conventions/spatial/blob/v0.1/README.md",
}


def attributes(grid: Grid) -> dict:
    """Describe a north-up pixel-registered grid using pixel corner bounds."""
    resolution = grid.resolution_m
    return {
        "spatial:dimensions": ["y", "x"],
        "spatial:transform_type": "affine",
        "spatial:transform": [
            resolution,
            0,
            grid.origin_x,
            0,
            -resolution,
            grid.origin_y,
        ],
        "spatial:shape": [grid.height, grid.width],
        "spatial:bbox": [
            grid.origin_x,
            grid.origin_y - grid.height * resolution,
            grid.origin_x + grid.width * resolution,
            grid.origin_y,
        ],
        "spatial:registration": "pixel",
    }
