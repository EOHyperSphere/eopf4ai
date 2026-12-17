"""Validation of draft STAC subsets and Zarr metadata."""

import json
from copy import deepcopy
from importlib.resources import files
from pathlib import Path

import numpy as np
import zarr
from jsonschema import FormatChecker, validate
from pystac import Item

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
        for axis in (("sample_id", "y", "x") if variant == "utm" else ("sample_id",)):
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
            validate_subset_bounds(subset, path=href)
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
        "eopf4ai:license": profile.license,
    }
    for key, value in expected_attributes.items():
        if root.attrs.get(key) != value:
            raise ValueError(f"root {key} does not match profile")
    for name in ("processing_software", "processing_version"):
        key = f"eopf4ai:{name}"
        actual = root.attrs.get(key)
        if not isinstance(actual, str):
            raise ValueError(f"root {key} must be present and contain a string")
        expected = getattr(profile.provenance, name)
        if expected and actual != expected:
            raise ValueError(f"root {key} does not match profile")
    sample = root["sample_id"]
    if not isinstance(sample, zarr.Array) or sample.ndim != 1:
        raise ValueError("sample_id must be a one-dimensional array")
    if tuple(sample.metadata.dimension_names or ()) != ("sample_id",):
        raise ValueError("sample_id must have dimension sample_id")
    if getattr(sample.dtype, "kind", "") not in ("U", "S", "O", "T"):
        raise ValueError("sample_id coordinate must contain strings")
    ids = sample[:].tolist()
    if any(not value for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("sample_id values must be nonempty and unique")
    for name in ("time", "split"):
        if name not in root:
            continue
        array = root[name]
        if (
            not isinstance(array, zarr.Array)
            or array.ndim != 1
            or tuple(array.metadata.dimension_names or ()) != ("sample_id",)
        ):
            raise ValueError(f"{name}: expected a one-dimensional sample coordinate")
        if array.shape != sample.shape:
            raise ValueError(f"{name} and sample_id coordinate lengths differ")
        kind = getattr(array.dtype, "kind", "")
        if name == "time" and kind != "M":
            raise ValueError("time coordinate must be datetime")
        if name == "split" and kind not in ("U", "S", "O", "T"):
            raise ValueError("split coordinate must contain strings")
        if name == "split" and any(not value for value in array[:].tolist()):
            raise ValueError("split coordinate values must be nonempty")
    if "class" in root:
        label = root["class"]
        if (
            not isinstance(label, zarr.Array)
            or label.shape != sample.shape
            or tuple(label.metadata.dimension_names or ()) != ("sample_id",)
            or str(label.dtype) != "int8"
        ):
            raise ValueError("class must be an int8 array aligned with samples")
        values = label[:]
        classes = label.attrs.get("classes")
        if classes is not None:
            if (
                not isinstance(classes, list)
                or not classes
                or any(not isinstance(v, str) or not v for v in classes)
                or len(set(classes)) != len(classes)
            ):
                raise ValueError("classes must contain unique nonempty names")
            if np.any(values < 0) or np.any(values >= len(classes)):
                raise ValueError("label class code is outside the classes array")
    if isinstance(profile, HealpixCube):
        return validate_healpix_store(root, profile)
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
        # Read each storage chunk once, using the creator's coordinate rounding.
        chunk_size = array.chunks[0]
        for offset in range(0, length, chunk_size):
            end = min(offset + chunk_size, length)
            expected = (
                start + step / 2 + np.arange(offset, end, dtype="float64") * step
            ).astype(coordinate.dtype)
            if not np.array_equal(array[offset:end], expected):
                raise ValueError(f"{name}: coordinate values differ from grid")
    shape = (sample.shape[0], profile.grid.width, profile.grid.height)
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
        if "sample_id" not in array.attrs.get("coordinates", "").split():
            raise ValueError(f"{variable.name}: sample_id coordinate is not declared")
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
    for axis in ("sample_id", "x", "y"):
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
    shape = (root["sample_id"].shape[0], profile.grid.n_cells)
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
        if "sample_id" not in array.attrs.get("coordinates", "").split():
            raise ValueError(f"{variable.name}: sample_id coordinate is not declared")
        if array.attrs.get("resampling_method") != variable.resampling_method:
            raise ValueError(f"{variable.name}: resampling_method differs from profile")
        for name in ("scale_factor", "add_offset"):
            value = getattr(variable.encoding, name)
            if array.attrs.get(name) != value:
                raise ValueError(f"{variable.name}: {name} differs from profile")
    return "Store validation passed."
