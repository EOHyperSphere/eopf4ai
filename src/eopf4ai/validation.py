"""Validation of draft STAC subsets and Zarr metadata."""

import json
from copy import deepcopy
from importlib.resources import files
from pathlib import Path

import numpy as np
from jsonschema import FormatChecker, validate
from pystac import Item

from .conventions.geozarr import geozarr_attributes
from .model import Cube


def validate_stac(data: dict | Item, variant: str = "utm") -> list[str]:
    """Validate an Item, its extensions and its subset against the referenced store.

    Relative asset hrefs require an Item with a self href (for example, one read
    with ``pystac.read_file``). Remote assets and schemas require network access.
    """
    match variant:
        case "utm":
            return validate_stac_utm(data)
        case "healpix":
            return validate_stac_healpix(data)
        case _:
            raise ValueError(f"Unknown variant {variant}")


def validate_stac_utm(data: dict | Item) -> list[str]:
    item = data if isinstance(data, Item) else Item.from_dict(deepcopy(data))
    data = item.to_dict()
    schema = json.loads(
        files("eopf4ai")
        .joinpath("stac_schemas", "eopf4ai-utm-stac-item.json")
        .read_text(encoding="utf-8")
    )
    validate(instance=data, schema=schema, format_checker=FormatChecker())
    subsets = {
        key: asset["eopf4ai:utm-subset"]
        for key, asset in data["assets"].items()
        if "eopf4ai:utm-subset" in asset
    }
    for subset in subsets.values():
        for axis in ("time", "y", "x"):
            start, stop = subset[axis]
            if start >= stop:
                raise ValueError(f"{axis}: subset stop must be greater than start")
    result = item.validate()
    for key, subset in subsets.items():
        href = item.assets[key].get_absolute_href()
        if href is None:
            raise ValueError(
                "relative subset asset href requires an Item with a self href"
            )
        validate_subset_bounds(subset, href)
    return result


def validate_stac_healpix(data: dict | Item) -> list[str]:
    item = data if isinstance(data, Item) else Item.from_dict(deepcopy(data))
    data = item.to_dict()
    schema = json.loads(
        files("eopf4ai")
        .joinpath("stac_schemas", "eopf4ai-healpix-stac-item.json")
        .read_text(encoding="utf-8")
    )
    validate(instance=data, schema=schema, format_checker=FormatChecker())
    subsets = {
        key: asset["eopf4ai:healpix-subset"]
        for key, asset in data["assets"].items()
        if "eopf4ai:healpix-subset" in asset
    }
    for subset in subsets.values():
        for axis in ("time", "cell_id"):
            start, stop = subset[axis]
            if start >= stop:
                raise ValueError(f"{axis}: subset stop must be greater than start")
    result = item.validate()
    for key, subset in subsets.items():
        href = item.assets[key].get_absolute_href()
        if href is None:
            raise ValueError(
                "relative subset asset href requires an Item with a self href"
            )
        # ToDo once HealPix cube is build: validate_subset_bounds(subset, href)
    return result


def validate_store(path: str | Path, profile: Cube) -> str:
    """Check a local Zarr v3 group against the profile fields represented in it."""
    import zarr

    if profile.storage.codecs:
        raise ValueError("custom profile codecs are not supported by store validation")
    root = zarr.open_group(str(path), mode="r")
    if root.metadata.zarr_format != 3:
        raise ValueError("store must use Zarr v3")
    expected_attributes = {
        "eopf4ai:profile": profile.profile,
        "eopf4ai:source_product_type": profile.provenance.source_product_type,
        "eopf4ai:processing_software": profile.provenance.processing_software,
        "eopf4ai:processing_version": profile.provenance.processing_version,
        "eopf4ai:license": profile.license,
    }
    for key, value in expected_attributes.items():
        if root.attrs.get(key) != value:
            raise ValueError(f"root {key} does not match profile")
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
    for offset in range(0, time.shape[0], 13200):
        if np.isnat(time[offset : offset + 13200]).any():
            raise ValueError("time coordinate must not contain NaT")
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
        # Check in bounded blocks, using the same rounding as the store creator.
        for offset in range(0, length, 13200):
            end = min(offset + 13200, length)
            expected = (
                start + step / 2 + np.arange(offset, end, dtype="float64") * step
            ).astype(coordinate.dtype)
            if not np.array_equal(array[offset:end], expected):
                raise ValueError(f"{name}: coordinate values differ from grid")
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
                f"{variable.name}: expected dtype {variable.encoding.dtype}, "
                f"got {array.dtype}"
            )
        if profile.storage.chunks is not None and array.chunks != profile.storage.chunks:
            raise ValueError(f"{variable.name}: chunks differ from profile")
        if profile.storage.shards is not None and array.shards != profile.storage.shards:
            raise ValueError(f"{variable.name}: shards differ from profile")
        if (
            variable.encoding.fill_value is not None
            and array.fill_value != variable.encoding.fill_value
        ):
            raise ValueError(
                f"{variable.name}: fill value differs from profile fill_value"
            )
        if array.attrs.get("_FillValue") != variable.encoding.fill_value:
            raise ValueError(
                f"{variable.name}: _FillValue differs from profile fill_value"
            )
        for name in ("units", "description"):
            if array.attrs.get(name, "") != getattr(variable, name):
                raise ValueError(f"{variable.name}: {name} differs from profile")
        for key, value in expected_spatial.items():
            if key == "zarr_conventions":
                declared = array.attrs.get(key, [])
                if not all(convention in declared for convention in value):
                    raise ValueError(
                        f"{variable.name}: missing Zarr spatial conventions"
                    )
            elif array.attrs.get(key) != value:
                raise ValueError(f"{variable.name}: {key} differs from grid")
        if "tile_id" not in array.attrs.get("coordinates", "").split():
            raise ValueError(f"{variable.name}: tile_id coordinate is not declared")
        if array.attrs.get("resampling_method") != variable.resampling_method:
            raise ValueError(f"{variable.name}: resampling_method differs from profile")
        for name in ("scale_factor", "add_offset"):
            value = getattr(variable.encoding, name)
            if array.attrs.get(name) != value:
                raise ValueError(f"{variable.name}: {name} differs from profile")
    return "Store validation passed."


def validate_subset_bounds(subset: dict, path: str | Path) -> None:
    """Check subset ranges against the referenced store's coordinate dimensions."""
    import zarr

    root = zarr.open_group(str(path), mode="r")
    for axis in ("time", "y", "x"):
        array = root[axis]
        if (
            not isinstance(array, zarr.Array)
            or array.ndim != 1
            or tuple(array.metadata.dimension_names or ()) != (axis,)
        ):
            raise ValueError(f"{axis}: expected a one-dimensional coordinate array")
        length = array.shape[0]
        if subset[axis][1] > length:
            raise ValueError(f"{axis}: subset exceeds store dimension {length}")
