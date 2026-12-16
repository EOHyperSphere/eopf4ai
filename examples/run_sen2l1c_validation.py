"""Validate a synthetic store and STAC Item, then remove the temporary store."""

import json
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

import xarray as xr
import zarr

from eopf4ai.model import Cube
from eopf4ai.validation import validate_stac, validate_store, validate_subset_bounds
from examples.create_sen2l1c_store import PROFILE_PATH, create_store

root = Path(__file__).resolve().parent.parent
profile = Cube.model_validate_json(PROFILE_PATH.read_text())
item = json.loads((root / "examples/sen2l1c-utm-stac-item.json").read_text())

with TemporaryDirectory(prefix="sen2l1c-example-", dir=root) as temporary_dir:
    store = Path(temporary_dir) / "cube.zarr"
    create_store(store)
    print(f"Created synthetic store at {store.relative_to(root)}")
    validate_store(store, profile)
    print("Zarr store: valid")
    validate_stac(item)
    validate_subset_bounds(item, store, profile)
    print("STAC Item and subset bounds: valid")
    # Open each group as an xarray Dataset and attach the shared coordinates.
    with ExitStack() as stack:
        reflectance = stack.enter_context(
            xr.open_zarr(
                store,
                group="reflectance",
                consolidated=False,
                chunks=None,
                mask_and_scale=False,
            )
        )
        quality = stack.enter_context(
            xr.open_zarr(
                store,
                group="quality",
                consolidated=False,
                chunks=None,
                mask_and_scale=False,
            )
        )
        root_group = zarr.open_group(str(store), mode="r")
        dataset = xr.merge([reflectance, quality]).assign_coords(
            time=("time", root_group[profile.coordinates.time.path][:]),
            tile_id=("time", root_group[profile.coordinates.tile_id.path][:]),
        )
        print("\nSynthetic xarray dataset (stored integer values):")
        with xr.set_options(display_max_rows=30):
            print(dataset[sorted(dataset.data_vars)])

print("Temporary example store removed")
