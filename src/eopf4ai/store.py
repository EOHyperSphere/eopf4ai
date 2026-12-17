"""Create empty Zarr cubes from a product profile and a grid catalog."""

from pathlib import Path

import numpy as np
import zarr

from .conventions.geozarr import geozarr_attributes, healpix_geozarr_attributes
from .healpix_model import HealpixCube
from .model import Cube
from .resources import (
    load_packaged_grid_catalog,
    load_packaged_label_profile,
    load_packaged_product_profile,
)


def create_zarr_store(
    path: str | Path,
    *,
    product_profile: str,
    utm_zone: str,
    sample_ids: list[str] | np.ndarray,
    time_axis: np.ndarray | None = None,
    splits: list[str] | None = None,
    labels: list[int] | None = None,
    classes: list[str] | None = None,
    label_profiles: list[str] | None = None,
) -> Cube:
    """Create a store for a named product profile and UTM zone/hemisphere.

    ``sample_ids`` identifies each slice. ``time_axis`` is optional and timestamps
    may repeat. Existing paths are never overwritten. The current Cube model supports
    the Sentinel-2 L1C profile and 10 m UTM grids.
    """
    selected = list(label_profiles or [])
    for name, present in (
        ("classification", labels is not None),
        ("split", splits is not None),
    ):
        if present and name not in selected:
            selected.append(name)
    cube = load_cube_profile(product_profile, utm_zone=utm_zone, label_profiles=selected)
    create_cube_store(
        path,
        cube=cube,
        sample_ids=sample_ids,
        time_axis=time_axis,
        splits=splits,
        labels=labels,
        classes=classes,
    )
    return cube


def load_cube_profile(
    product_profile: str, utm_zone: str, *, label_profiles: list[str] | None = None
) -> Cube:
    """Resolve product, grid and optional label contracts into a cube description."""
    profile_data = load_packaged_product_profile(product_profile)
    catalog = load_packaged_grid_catalog(profile_data["grid_catalog"])
    try:
        grid = catalog["grids"][utm_zone]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"UTM zone {utm_zone!r} not found in catalog") from exc
    names = list(label_profiles or [])
    if len(set(names)) != len(names):
        raise ValueError("label profiles must be unique")
    components = {name: load_packaged_label_profile(name) for name in names}
    return Cube.model_validate(
        {
            **profile_data,
            "id": f"{profile_data['profile']}-{utm_zone.lower()}",
            "grid": grid,
            "label_profiles": components,
        }
    )


def create_cube_store(
    path: str | Path,
    cube: Cube | HealpixCube,
    *,
    sample_ids: list[str] | np.ndarray,
    time_axis: np.ndarray | None = None,
    splits: list[str] | None = None,
    labels: list[int] | None = None,
    classes: list[str] | None = None,
) -> None:
    """Create a Zarr v3 store from a validated, fully resolved cube description."""
    ids = list(sample_ids)
    if any(not isinstance(value, str) or not value for value in ids):
        raise ValueError("sample_ids must contain nonempty strings")
    if len(set(ids)) != len(ids):
        raise ValueError("sample_ids must be unique within the cube")
    if splits is not None and (
        len(splits) != len(ids) or any(not isinstance(v, str) or not v for v in splits)
    ):
        raise ValueError("splits must contain one nonempty string per sample")
    if labels is not None and (
        len(labels) != len(ids)
        or any(
            not isinstance(v, (int, np.integer)) or not -128 <= v <= 127 for v in labels
        )
    ):
        raise ValueError("labels must contain one int8 class code per sample")
    if classes is not None:
        if labels is None or any(not isinstance(v, str) or not v for v in classes):
            raise ValueError("classes require labels and nonempty class names")
        if not classes or len(set(classes)) != len(classes):
            raise ValueError("class names must be nonempty and unique")
        if any(value < 0 or value >= len(classes) for value in labels):
            raise ValueError("label class code is outside the classes array")
    if getattr(time_axis, "tz", None) is not None:
        raise ValueError(
            "time_axis must be timezone-naive; convert timestamps to UTC first"
        )
    timestamps = None if time_axis is None else np.asarray(time_axis)
    time_values = None
    if timestamps is not None:
        time_values = _validate_time_axis(timestamps, len(ids))
    if cube.storage.codecs:
        raise ValueError("custom codecs are not supported by the store creator")

    root = zarr.open_group(str(path), mode="w-", zarr_format=3)
    root.attrs.update(
        {
            "eopf4ai:profile": cube.profile,
            "eopf4ai:source_product_type": cube.provenance.source_product_type,
            "eopf4ai:processing_software": cube.provenance.processing_software,
            "eopf4ai:processing_version": cube.provenance.processing_version,
            "eopf4ai:license": cube.license,
        }
    )
    sample_count = len(ids)
    sample_coordinate = root.create_array(
        "sample_id",
        shape=(sample_count,),
        dtype="str",
        chunks=(max(1, sample_count),),
        dimension_names=("sample_id",),
    )
    if ids:
        sample_coordinate[:] = ids
    if time_values is not None:
        root.create_array("time", data=time_values, dimension_names=("sample_id",))
    if splits is not None:
        split_coordinate = root.create_array(
            "split", shape=(sample_count,), dtype="str", dimension_names=("sample_id",)
        )
        if splits:
            split_coordinate[:] = splits
    if labels is not None:
        attrs = {"coordinates": "sample_id"}
        if classes is not None:
            attrs["classes"] = classes
        root.create_array(
            "class",
            data=np.asarray(labels, dtype="int8"),
            chunks=(max(1, sample_count),),
            dimension_names=("sample_id",),
            attributes=attrs,
        )

    _create_spatial_arrays(
        root,
        cube,
        sample_count,
        has_time=time_values is not None,
        has_split=splits is not None,
    )


def _validate_time_axis(timestamps: np.ndarray, sample_count: int) -> np.ndarray:
    if timestamps.ndim != 1 or timestamps.dtype.kind != "M":
        raise ValueError("time_axis must be a one-dimensional datetime64 array")
    if len(timestamps) != sample_count:
        raise ValueError("time_axis must have one value per sample")
    try:
        time_values = timestamps.astype("datetime64[ns]")
        round_trip = time_values.astype(timestamps.dtype)
    except (OverflowError, ValueError) as exc:
        raise ValueError(
            "time_axis timestamps must be representable at nanosecond precision"
        ) from exc
    if not np.array_equal(round_trip, timestamps, equal_nan=True):
        raise ValueError(
            "time_axis timestamps must be representable at nanosecond precision"
        )
    return time_values


def _create_spatial_arrays(root, cube, sample_count, has_time, has_split):
    grid = cube.grid
    if not isinstance(cube, HealpixCube):
        for name, length, start, step in (
            ("x", grid.width, grid.origin_x + grid.resolution_m / 2, grid.resolution_m),
            (
                "y",
                grid.height,
                grid.origin_y - grid.resolution_m / 2,
                -grid.resolution_m,
            ),
        ):
            values = (start + np.arange(length, dtype="float64") * step).astype(
                "float32"
            )
            root.create_array(
                name,
                data=values,
                chunks=(length,),
                dimension_names=(name,),
                attributes={"units": getattr(cube.coordinates, name).units},
            )

    if isinstance(cube, HealpixCube):
        spatial_attrs = healpix_geozarr_attributes(grid, cube.geozarr)
        shape = (sample_count, grid.n_cells)
    else:
        spatial_attrs = geozarr_attributes(grid, cube.geozarr)
        shape = (sample_count, grid.width, grid.height)
    for variable in cube.variables:
        encoding = variable.encoding
        coords = (
            ["sample_id"]
            + (["time"] if has_time else [])
            + (["split"] if has_split else [])
        )
        attrs = {**spatial_attrs, "coordinates": " ".join(coords)}
        if encoding.fill_value is not None:
            attrs["_FillValue"] = encoding.fill_value
        if variable.resampling_method is not None:
            attrs["resampling_method"] = variable.resampling_method
        for name in ("units", "description"):
            value = getattr(variable, name)
            if value:
                attrs[name] = value
        for name in ("scale_factor", "add_offset"):
            value = getattr(encoding, name)
            if value is not None:
                attrs[name] = value
        root.create_array(
            variable.name,
            shape=shape,
            dtype=encoding.dtype,
            chunks=cube.storage.chunks,
            shards=cube.storage.shards,
            fill_value=encoding.fill_value,
            dimension_names=variable.dimensions,
            attributes=attrs,
        )
