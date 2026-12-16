"""Create empty Zarr cubes from a mission profile and a grid catalog."""

from pathlib import Path

import numpy as np
import zarr

from .conventions.geozarr import geozarr_attributes
from .model import Cube
from .resources import load_packaged_grid_catalog, load_packaged_profile


def create_zarr_store(
    path: str | Path,
    mission_profile: str,
    utm_zone: str,
    *,
    time_axis: np.ndarray,
) -> Cube:
    """Create a store for a named mission profile and UTM zone/hemisphere.

    ``time_axis`` contains one datetime64 timestamp per source tile; duplicates
    are allowed. Existing paths are never overwritten. The current Cube model supports
    the Sentinel-2 L1C profile and 10 m UTM grids.
    """
    cube = load_cube_profile(mission_profile, utm_zone)
    create_cube_store(path, cube, time_axis=time_axis)
    return cube


def load_cube_profile(mission_profile: str, utm_zone: str) -> Cube:
    profile_data = load_packaged_profile(mission_profile)
    catalog = load_packaged_grid_catalog(profile_data["grid_catalog"])
    try:
        grid = catalog["grids"][utm_zone]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"UTM zone {utm_zone!r} not found in catalog") from exc
    return Cube.model_validate(
        {
            **profile_data,
            "id": f"{profile_data['profile']}-{utm_zone.lower()}",
            "grid": grid,
        }
    )


def create_cube_store(path: str | Path, cube: Cube, *, time_axis: np.ndarray) -> None:
    """Create a Zarr v3 store from a validated, fully resolved cube description."""
    if getattr(time_axis, "tz", None) is not None:
        raise ValueError(
            "time_axis must be timezone-naive; convert timestamps to UTC first"
        )
    timestamps = np.asarray(time_axis)
    if timestamps.ndim != 1 or timestamps.dtype.kind != "M":
        raise ValueError("time_axis must be a one-dimensional datetime64 array")
    if np.isnat(timestamps).any():
        raise ValueError("time_axis must not contain NaT")
    try:
        time_values = timestamps.astype("datetime64[ns]")
        round_trip = time_values.astype(timestamps.dtype)
    except (OverflowError, ValueError) as exc:
        raise ValueError(
            "time_axis timestamps must be representable at nanosecond precision"
        ) from exc
    if not np.array_equal(round_trip, timestamps):
        raise ValueError(
            "time_axis timestamps must be representable at nanosecond precision"
        )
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
    time_steps = len(time_values)
    root.create_array("time", data=time_values, dimension_names=("time",))
    root.create_array(
        "tile_id",
        shape=(time_steps,),
        dtype="str",
        fill_value="",
        dimension_names=("time",),
    )

    grid = cube.grid
    for name, length, start, step in (
        ("x", grid.width, grid.origin_x + grid.resolution_m / 2, grid.resolution_m),
        ("y", grid.height, grid.origin_y - grid.resolution_m / 2, -grid.resolution_m),
    ):
        values = (start + np.arange(length, dtype="float64") * step).astype("float32")
        root.create_array(
            name,
            data=values,
            chunks=(min(length, 13200),),
            dimension_names=(name,),
            attributes={"units": getattr(cube.coordinates, name).units},
        )

    spatial_attrs = geozarr_attributes(grid, cube.geozarr)
    for variable in cube.variables:
        encoding = variable.encoding
        attrs = {**spatial_attrs, "coordinates": "tile_id"}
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
            shape=(time_steps, grid.height, grid.width),
            dtype=encoding.dtype,
            chunks=cube.storage.chunks,
            shards=cube.storage.shards,
            fill_value=encoding.fill_value,
            dimension_names=variable.dimensions,
            attributes=attrs,
        )
