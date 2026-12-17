"""Validation of draft STAC subsets and Zarr metadata."""

import json
from copy import deepcopy
from importlib.resources import files
from pathlib import Path

import numpy as np
from jsonschema import FormatChecker, validate
from pystac import Item
import zarr

from .conventions.geozarr import geozarr_attributes, healpix_geozarr_attributes
from .healpix_model import HealpixCube
from .model import Cube


def validate_stac(data: dict | Item, variant: str = "utm") -> list[str]:
    """Validate an Item, its extensions and its subset against the referenced store.

    Relative asset hrefs require an Item with a self href (for example, one read
    with ``pystac.read_file``). Remote assets and schemas require network access.
    """
    if variant not in ("utm", "healpix"):
        raise ValueError(f"Unknown variant {variant}")
    item = data if isinstance(data, Item) else Item.from_dict(deepcopy(data))
    data = item.to_dict()
    schema = json.loads(
        files("eopf4ai")
        .joinpath("stac_schemas", f"eopf4ai-{variant}-stac-item.json")
        .read_text(encoding="utf-8")
    )
    validate(instance=data, schema=schema, format_checker=FormatChecker())
    subset_key = f"eopf4ai:{variant}-subset"
    subsets = {
        key: asset[subset_key]
        for key, asset in data["assets"].items()
        if subset_key in asset
    }
    for subset in subsets.values():
        for axis in (("time", "y", "x") if variant == "utm" else ("time",)):
            start, stop = subset[axis]
            if start >= stop:
                raise ValueError(f"{axis}: subset stop must be greater than start")
        if variant == "healpix":
            cells = subset["cell_id"]
            if len(cells) % 2 or any(
                start >= stop for start, stop in zip(cells[::2], cells[1::2])
            ):
                raise ValueError("cell_id: expected non-empty start/stop pairs")
    result = item.validate()
    if variant == "utm":
        for key, subset in subsets.items():
            href = item.assets[key].get_absolute_href()
            if href is None:
                raise ValueError(
                    "relative subset asset href requires an Item with a self href"
                )
            validate_subset_bounds(subset, href)
    # TODO: Validate HEALPix subset bounds when HEALPix store creation is supported.
    return result


def validate_store(path: str | Path, profile: Cube | HealpixCube) -> str:
    """Check a local Zarr v3 group against the profile fields represented in it."""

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

    match profile:
        case Cube():
            return validate_utm_store(root, profile)
        case HealpixCube():
            return validate_healpix_store(root, profile)
        case _:
            raise ValueError(f"Unknown profile type {type(profile)}")


def validate_utm_store(root, profile: Cube) -> str:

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
    shape = (root["time"].shape[0], profile.grid.height, profile.grid.width)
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


def validate_healpix_store(root: zarr.Group, profile: HealpixCube) -> str:
    shape = (root["time"].shape[0], profile.grid.n_cells)
    expected_spatial = healpix_geozarr_attributes(profile.grid, profile.geozarr)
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
