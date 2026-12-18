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
        product_profile="sen2l1c-healpix",
        sample_ids=["sample-1"],
        time_axis=np.array(["2026-01-01"], dtype="datetime64[ns]"),
    )
    assert load_healpix_cube_profile("sen2l1c-healpix") == cube
    assert cube.grid_resolution_m == cube.grid.resolution_m
    assert validate_store(path, cube) == "Store validation passed."
    array = zarr.open_group(str(path), mode="r+")["b02"]
    assert array.dtype == np.dtype("uint16")
    assert all(variable.encoding.dtype == "uint16" for variable in cube.variables)
    attrs = array.attrs
    assert attrs["dggs"]["indexing_scheme"] == "zuniq"
    assert attrs["eopf4ai:cell_id_start"] == 4 ** (29 - level)
    assert attrs["eopf4ai:cell_id_step"] == 2 * 4 ** (29 - level)
    assert attrs["eopf4ai:bbox"] == [-180, -90, 180, 90]
    attrs["eopf4ai:cell_id_step"] = 1
    with pytest.raises(ValueError, match="cell_id_step"):
        validate_store(path, cube)


def test_healpix_bench_samples_with_optional_time_and_labels(tmp_path):
    path = tmp_path / "bench.zarr"
    cube = create_healpix_zarr_store(
        path,
        product_profile="sen2l1c-healpix",
        sample_ids=["a", "b"],
        labels=[0, 1],
        classes=["forest", "water"],
        splits=["train", "test"],
    )
    assert set(cube.label_profiles) == {"classification", "split"}
    assert validate_store(path, cube) == "Store validation passed."
    root = zarr.open_group(str(path), mode="r")
    assert "time" not in root
    assert root["b02"].metadata.dimension_names == ("sample_id", "cell_id")
    assert root["sample_id"][:].tolist() == ["a", "b"]
    assert root["class"][:].tolist() == [0, 1]
    assert root["split"][:].tolist() == ["train", "test"]


def test_sentinel_profile_rejects_level_20():
    data = load_healpix_cube_profile("sen2l1c-healpix").model_dump()
    data["grid"] = load_packaged_grid_catalog("healpix")["grids"]["level-20-zuniq"]
    with pytest.raises(ValueError, match="level 19"):
        HealpixCube.model_validate(data)


def test_healpix_rejects_invalid_sample_and_time_inputs(tmp_path):
    for ids, times, message in (
        (["a", "a"], None, "unique"),
        (
            ["a"],
            np.array(["2026-01-01", "2026-01-02"], dtype="datetime64[ns]"),
            "one value",
        ),
    ):
        with pytest.raises(ValueError, match=message):
            create_healpix_zarr_store(
                tmp_path / "invalid.zarr",
                product_profile="sen2l1c-healpix",
                sample_ids=ids,
                time_axis=times,
            )


def test_profile_loading_rejects_missing_grid_and_duplicate_labels(monkeypatch):
    with pytest.raises(ValueError, match="label profiles must be unique"):
        load_healpix_cube_profile("sen2l1c-healpix", label_profiles=["split", "split"])
    monkeypatch.setattr("eopf4ai.healpix_store.load_packaged_grid_catalog", lambda _: {})
    with pytest.raises(ValueError, match="level 19 not found"):
        load_healpix_cube_profile("sen2l1c-healpix")


def test_create_resolved_healpix_cube_store(tmp_path):
    from eopf4ai.healpix_store import create_healpix_cube_store

    cube = load_healpix_cube_profile("sen2l1c-healpix")
    path = tmp_path / "resolved.zarr"
    create_healpix_cube_store(path, cube, sample_ids=["sample-1"])
    assert validate_store(path, cube) == "Store validation passed."
