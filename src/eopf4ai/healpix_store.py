"""Create HEALPix Zarr cubes from product and label profiles."""

from pathlib import Path

import numpy as np

from .healpix_model import HealpixCube
from .resources import (
    load_packaged_grid_catalog,
    load_packaged_label_profile,
    load_packaged_product_profile,
)
from .store import create_cube_store


def create_healpix_zarr_store(
    path: str | Path,
    *,
    product_profile: str,
    sample_ids: list[str] | np.ndarray,
    time_axis: np.ndarray | None = None,
    splits: list[str] | None = None,
    labels: list[int] | None = None,
    classes: list[str] | None = None,
    label_profiles: list[str] | None = None,
) -> HealpixCube:
    """Create a level 19 HEALPix store with one entry per sample."""
    selected = list(label_profiles or [])
    for name, present in (
        ("classification", labels is not None),
        ("split", splits is not None),
    ):
        if present and name not in selected:
            selected.append(name)
    cube = load_healpix_cube_profile(product_profile, label_profiles=selected)
    create_cube_store(
        path,
        cube,
        sample_ids=sample_ids,
        time_axis=time_axis,
        splits=splits,
        labels=labels,
        classes=classes,
    )
    return cube


def load_healpix_cube_profile(
    product_profile: str, *, label_profiles: list[str] | None = None
) -> HealpixCube:
    """Resolve a product profile, the level 19 grid, and optional label profiles."""
    profile_data = load_packaged_product_profile(product_profile)
    catalog = load_packaged_grid_catalog(profile_data["grid_catalog"])
    try:
        grid = catalog["grids"]["level-19-zuniq"]
    except (KeyError, TypeError) as exc:
        raise ValueError("HEALPix level 19 not found in catalog") from exc
    names = list(label_profiles or [])
    if len(set(names)) != len(names):
        raise ValueError("label profiles must be unique")
    components = {name: load_packaged_label_profile(name) for name in names}
    return HealpixCube.model_validate(
        {
            **profile_data,
            "id": f"{profile_data['profile']}-19",
            "grid": grid,
            "label_profiles": components,
        }
    )


def create_healpix_cube_store(
    path: str | Path,
    cube: HealpixCube,
    *,
    sample_ids: list[str] | np.ndarray,
    time_axis: np.ndarray | None = None,
    splits: list[str] | None = None,
    labels: list[int] | None = None,
    classes: list[str] | None = None,
) -> None:
    """Create a HEALPix store from a resolved cube description."""
    create_cube_store(
        path,
        cube,
        sample_ids=sample_ids,
        time_axis=time_axis,
        splits=splits,
        labels=labels,
        classes=classes,
    )
