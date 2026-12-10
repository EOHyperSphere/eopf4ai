"""Create a tiny, synthetic Zarr store for trying the draft validator."""

import sys
from pathlib import Path

import zarr

from eopf4ai.model import Cube

PROFILE_PATH = Path(__file__).with_name("sen2l1c-utm-cube.json")


def create_store(path: Path) -> None:
    """Create a store, refusing to overwrite an existing path."""
    profile = Cube.model_validate_json(PROFILE_PATH.read_text())
    root = zarr.open_group(str(path), mode="w-", zarr_format=3)
    root.attrs.update(
        {"eopf4ai:profile": profile.profile, "eopf4ai:grid": profile.grid.model_dump()}
    )
    times = root.create_array(
        profile.coordinates.time.path,
        shape=(2,),
        dtype="str",
        dimension_names=("time",),
    )
    tile_ids = root.create_array(
        profile.coordinates.tile_id.path,
        shape=(2,),
        dtype="str",
        dimension_names=("time",),
    )
    times[:] = ["2026-01-01T10:00:00Z", "2026-01-01T10:00:00Z"]
    tile_ids[:] = ["example-tile-a", "example-tile-b"]
    for variable in profile.variables:
        array = root.create_array(
            variable.path,
            shape=(2, profile.grid.height, profile.grid.width),
            dtype=variable.encoding.dtype,
            dimension_names=variable.dimensions,
        )
        if variable.resampling_method is not None:
            array.attrs["resampling_method"] = variable.resampling_method
        for name in ("scale_factor", "add_offset"):
            value = getattr(variable.encoding, name)
            if value is not None:
                array.attrs[name] = value


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sen2l1c-example.zarr")
    create_store(path)
    print(f"Created synthetic store at {path}")
