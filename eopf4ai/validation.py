"""Validation of draft STAC subsets and Zarr metadata."""

import json
from copy import deepcopy
from importlib.resources import files
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from pystac import Item

from .conventions.geozarr import geozarr_attributes
from .model import Cube

EXTENSION = "https://example.org/eopf4ai/stac/v0.1.0/schema.json"


def validate_stac(data: dict, extensions: bool = False) -> None:
    """Check STAC core and the local draft schema; optionally check remote extensions."""
    schema = json.loads(
        files("eopf4ai")
        .joinpath("schemas", "stac", "eopf4ai-stac-item.schema.json")
        .read_text()
    )
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(data)
    subset = data["properties"]["eopf4ai:subset"]
    if subset["asset"] not in data["assets"]:
        raise ValueError("subset asset must reference an Item asset")
    for axis in ("time", "y", "x"):
        start, stop = subset[axis]
        if start >= stop:
            raise ValueError(f"{axis}: subset stop must be greater than start")
    item_data = deepcopy(data)
    # The draft URI is an identifier only; never attempt to fetch it from example.org.
    item_data["stac_extensions"] = (
        [uri for uri in item_data["stac_extensions"] if uri != EXTENSION]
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
    time = root["time"]
    tile = root["tile_id"]
    if not isinstance(time, zarr.Array) or not isinstance(tile, zarr.Array):
        raise ValueError("time and tile_id must be arrays")
    for name, array, coordinate in (
        ("time", time, profile.coordinates.time),
        ("tile_id", tile, profile.coordinates.tile_id),
    ):
        if (
            tuple(array.metadata.dimension_names or ()) != coordinate.dimensions
            or array.ndim != 1
        ):
            raise ValueError(f"{name}: expected a one-dimensional time coordinate")
    if time.shape != tile.shape:
        raise ValueError("time and tile_id coordinate lengths differ")
    if getattr(time.dtype, "kind", "") != "M":
        raise ValueError("time coordinate must be datetime")
    if getattr(tile.dtype, "kind", "") not in ("U", "S", "O", "T"):
        raise ValueError("tile_id coordinate must contain strings")
    for name, length, start, step in (
        ("x", profile.grid.width, profile.grid.origin_x, profile.grid.resolution_m),
        ("y", profile.grid.height, profile.grid.origin_y, -profile.grid.resolution_m),
    ):
        coordinate = getattr(profile.coordinates, name)
        array = root[name]
        if (
            not isinstance(array, zarr.Array)
            or array.shape != (length,)
            or tuple(array.metadata.dimension_names or ()) != coordinate.dimensions
            or str(array.dtype) != coordinate.dtype
        ):
            raise ValueError(f"{name}: incorrect coordinate shape, dimensions or dtype")
        if array.attrs.get("units") != coordinate.units:
            raise ValueError(f"{name}: units differ from profile")
        if array[0] != start + step / 2 or array[-1] != start + (length - 0.5) * step:
            raise ValueError(f"{name}: coordinate endpoints differ from grid")
    shape = (time.shape[0], profile.grid.height, profile.grid.width)
    expected_spatial = geozarr_attributes(profile.grid, profile.geozarr)
    for variable in profile.variables:
        array = root[variable.name]
        if not isinstance(array, zarr.Array):
            raise ValueError(f"{variable.name}: expected an array")
        if tuple(array.shape) != shape:
            raise ValueError(
                f"{variable.name}: expected shape {shape}, got {array.shape}"
            )
        if tuple(array.metadata.dimension_names or ()) != variable.dimensions:
            raise ValueError(f"{variable.name}: incorrect dimension names")
        if str(array.dtype) != variable.encoding.dtype:
            raise ValueError(
                f"{variable.name}: expected dtype {variable.encoding.dtype}, got {array.dtype}"
            )
        for key, value in expected_spatial.items():
            if key == "zarr_conventions":
                declared = array.attrs.get(key, [])
                if not all(convention in declared for convention in value):
                    raise ValueError(
                        f"{variable.name}: missing Zarr spatial conventions"
                    )
            elif array.attrs.get(key) != value:
                raise ValueError(f"{variable.name}: {key} differs from grid")
        if array.attrs.get("resampling_method") != variable.resampling_method:
            raise ValueError(f"{variable.name}: resampling_method differs from profile")
        for name in ("scale_factor", "add_offset"):
            value = getattr(variable.encoding, name)
            if value is not None and array.attrs.get(name) != value:
                raise ValueError(f"{variable.name}: {name} differs from profile")


def validate_subset_bounds(data: dict, path: str | Path, profile: Cube) -> None:
    """Check index ranges against a supplied, previously validated store."""
    import zarr

    root = zarr.open_group(str(path), mode="r")
    subset = data["properties"]["eopf4ai:subset"]
    dimensions = {
        "time": root["time"].shape[0],
        "y": profile.grid.height,
        "x": profile.grid.width,
    }
    for axis, length in dimensions.items():
        if subset[axis][1] > length:
            raise ValueError(f"{axis}: subset exceeds store dimension {length}")
