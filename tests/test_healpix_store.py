"""HEALPix store creation and validation."""

import numpy as np
import pytest
import zarr

from eopf4ai.healpix_model import HealpixCube
from eopf4ai.healpix_store import create_healpix_zarr_store, load_healpix_cube_profile
from eopf4ai.resources import load_packaged_grid_catalog
from eopf4ai.validation import validate_store


def test_store_has_validated_implicit_zuniq_coordinates(tmp_path):
    level = 19
    path = tmp_path / "cube.zarr"
    cube = create_healpix_zarr_store(
        path,
        "sen2l1c-healpix",
        time_axis=np.array(["2026-01-01"], dtype="datetime64[ns]"),
    )
    assert load_healpix_cube_profile("sen2l1c-healpix") == cube
    assert cube.grid_resolution_m == cube.grid.resolution_m
    assert validate_store(path, cube) == "Store validation passed."
    array = zarr.open_group(str(path), mode="r+")["b02"]
    attrs = array.attrs
    assert attrs["dggs"]["indexing_scheme"] == "zuniq"
    assert attrs["eopf4ai:cell_id_start"] == 4 ** (29 - level)
    assert attrs["eopf4ai:cell_id_step"] == 2 * 4 ** (29 - level)
    assert attrs["eopf4ai:bbox"] == [-180, -90, 180, 90]
    attrs["eopf4ai:cell_id_step"] = 1
    with pytest.raises(ValueError, match="cell_id_step"):
        validate_store(path, cube)


def test_sentinel_profile_rejects_level_20():
    data = load_healpix_cube_profile("sen2l1c-healpix").model_dump()
    data["grid"] = load_packaged_grid_catalog("healpix")["grids"]["level-20-zuniq"]
    with pytest.raises(ValueError, match="level 19"):
        HealpixCube.model_validate(data)
