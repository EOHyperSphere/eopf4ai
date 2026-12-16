"""Validation of draft STAC subsets and Zarr metadata."""

import json
from copy import deepcopy
from importlib.resources import files
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from pystac import Item

from .model import Cube

EXTENSIONS = {
    "utm": "https://example.org/eopf4ai/stac/v0.1.0/utm-schema.json",
    "healpix": "https://example.org/eopf4ai/stac/v0.1.0/healpix-schema.json",
}


def validate_stac(data: dict, extensions: bool = False, variant: str = "utm") -> None:
    match variant:
        case "utm":
            validate_stac_utm(data, extensions)
        case "healpix":
            validate_stac_healpix(data, extensions)
        case _:
            raise ValueError(f"Unknown variant {variant}")

def validate_stac_utm(data: dict, extensions: bool = False) -> None:
    """Check STAC core and the local draft schema; optionally check remote extensions."""
    schema = json.loads(
        files("eopf4ai").joinpath("schemas/eopf4ai-utm-stac-item.json").read_text()
    )
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(data)
    subset = data["properties"]["eopf4ai:utm-subset"]
    if subset["asset"] not in data["assets"]:
        raise ValueError("subset asset must reference an Item asset")
    for axis in ("time", "y", "x"):
        start, stop = subset[axis]
        if start >= stop:
            raise ValueError(f"{axis}: subset stop must be greater than start")
    item_data = deepcopy(data)
    # The draft URI is an identifier only; never attempt to fetch it from example.org.
    item_data["stac_extensions"] = (
        [uri for uri in item_data["stac_extensions"] if uri not in EXTENSIONS.values()]
        if extensions
        else []
    )
    Item.from_dict(item_data).validate()


def validate_stac_healpix(data: dict, extensions: bool = False) -> None:
    """Check STAC core and the local draft schema; optionally check remote extensions."""
    schema = json.loads(
        files("eopf4ai").joinpath("schemas/eopf4ai-healpix-stac-item.json").read_text()
    )
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(data)
    subset = data["properties"]["eopf4ai:healpix-subset"]
    if subset["asset"] not in data["assets"]:
        raise ValueError("subset asset must reference an Item asset")
    if subset["time"][0] >= subset["time"][1]:
        raise ValueError("time stop must be greater than start")
    ranges = subset["cell_id"]
    if len(ranges) % 2:
        raise ValueError("pixel ranges array must be of even length")
    for i in range(0, len(ranges), 2):
        start, stop = ranges[i:i+2]
        if start >= stop:
            raise ValueError(f"range pair {start}, {stop}: "
                             f"range stop must be greater than start")
    item_data = deepcopy(data)
    # The draft URI is an identifier only; never attempt to fetch it from example.org.
    item_data["stac_extensions"] = (
        [uri for uri in item_data["stac_extensions"] if uri not in EXTENSIONS.values()]
        if extensions
        else []
    )
    Item.from_dict(item_data).validate()


def validate_store(path: str | Path, profile: Cube) -> None:
    """Check a local Zarr v3 group against the declared subset of the draft profile."""
    import zarr

    root = zarr.open_group(str(path), mode="r")
    if root.metadata.zarr_format != 3:
        raise ValueError("store must use Zarr v3")
    if root.attrs.get("eopf4ai:profile") != profile.profile:
        raise ValueError("root eopf4ai:profile does not match profile")
    if root.attrs.get("eopf4ai:grid") != profile.grid.model_dump():
        raise ValueError("root eopf4ai:grid does not match profile")
    time = root[profile.coordinates.time.path]
    tile = root[profile.coordinates.tile_id.path]
    if not isinstance(time, zarr.Array) or not isinstance(tile, zarr.Array):
        raise ValueError("time and tile_id must be arrays")
    for array, coordinate in (
        (time, profile.coordinates.time),
        (tile, profile.coordinates.tile_id),
    ):
        if (
            tuple(array.metadata.dimension_names or ()) != coordinate.dimensions
            or array.ndim != 1
        ):
            raise ValueError(
                f"{coordinate.path}: expected a one-dimensional time coordinate"
            )
    if time.shape != tile.shape:
        raise ValueError("time and tile_id coordinate lengths differ")
    if getattr(time.dtype, "kind", "") not in ("M", "U", "S", "O", "T"):
        raise ValueError("time coordinate must be datetime or a string encoding")
    if getattr(tile.dtype, "kind", "") not in ("U", "S", "O", "T"):
        raise ValueError("tile_id coordinate must contain strings")
    shape = (time.shape[0], profile.grid.height, profile.grid.width)
    for variable in profile.variables:
        array = root[variable.path]
        if not isinstance(array, zarr.Array):
            raise ValueError(f"{variable.path}: expected an array")
        if tuple(array.shape) != shape:
            raise ValueError(
                f"{variable.path}: expected shape {shape}, got {array.shape}"
            )
        if tuple(array.metadata.dimension_names or ()) != variable.dimensions:
            raise ValueError(f"{variable.path}: incorrect dimension names")
        if str(array.dtype) != variable.encoding.dtype:
            raise ValueError(
                f"{variable.path}: expected dtype {variable.encoding.dtype}, got {array.dtype}"
            )
        if array.attrs.get("resampling_method") != variable.resampling_method:
            raise ValueError(f"{variable.path}: resampling_method differs from profile")
        for name in ("scale_factor", "add_offset"):
            value = getattr(variable.encoding, name)
            if value is not None and array.attrs.get(name) != value:
                raise ValueError(f"{variable.path}: {name} differs from profile")


def validate_subset_bounds(data: dict, path: str | Path, profile: Cube) -> None:
    """Check index ranges against a supplied, previously validated store."""
    import zarr

    root = zarr.open_group(str(path), mode="r")
    subset = data["properties"]["eopf4ai:utm-subset"]
    dimensions = {
        "time": root[profile.coordinates.time.path].shape[0],
        "y": profile.grid.height,
        "x": profile.grid.width,
    }
    for axis, length in dimensions.items():
        if subset[axis][1] > length:
            raise ValueError(f"{axis}: subset exceeds store dimension {length}")
