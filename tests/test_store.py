"""Tests for creating and validating sample-indexed Zarr cubes."""

from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
import xarray as xr
import zarr

from eopf4ai.model import Cube
from eopf4ai.store import create_cube_store, create_zarr_store, load_cube_profile
from eopf4ai.validation import validate_store, validate_subset_bounds
from tests.support import profile_data


def test_resolves_product_and_grid():
    cube = load_cube_profile("sen2l1c", utm_zone="32N")
    assert cube.grid.epsg == 32632
    assert all(variable.encoding.dtype == "uint16" for variable in cube.variables)
    assert cube.variables[0].dimensions == ("sample_id", "x", "y")
    assert cube.label_profiles == {}


def test_resolves_label_profiles_into_cube():
    cube = load_cube_profile(
        "sen2l1c", utm_zone="32N", label_profiles=["classification", "split"]
    )
    assert cube.label_profiles["classification"].name == "class"
    assert cube.label_profiles["classification"].layouts["single-label"].dimensions == (
        "sample_id",
    )
    assert cube.label_profiles["split"].dimensions == ("sample_id",)
    assert Cube.model_validate(cube.model_dump()) == cube


@pytest.mark.parametrize("names", [["unknown"], ["classification", "classification"]])
def test_rejects_unknown_or_duplicate_label_profiles(names):
    with pytest.raises(ValueError):
        load_cube_profile("sen2l1c", utm_zone="32N", label_profiles=names)


def test_create_store_resolves_profile_and_passes_options(tmp_path):
    path = tmp_path / "cube.zarr"
    times = np.array(["2026-01-01"], dtype="datetime64[ns]")
    with patch("eopf4ai.store.create_cube_store") as create:
        cube = create_zarr_store(
            path,
            product_profile="sen2l1c",
            utm_zone="32N",
            sample_ids=["a"],
            time_axis=times,
            splits=["train"],
            labels=[0],
            classes=["Forest"],
        )
    assert cube.grid.epsg == 32632
    assert set(cube.label_profiles) == {"classification", "split"}
    create.assert_called_once_with(
        path,
        cube=cube,
        sample_ids=["a"],
        time_axis=times,
        splits=["train"],
        labels=[0],
        classes=["Forest"],
    )


def test_store_creation_passes_sample_metadata_to_arrays(tmp_path):
    data = profile_data()
    data["grid"].update(width=80, height=60)
    cube = Cube.model_validate(data)
    with patch("eopf4ai.store.zarr.open_group") as open_group:
        create_cube_store(
            tmp_path / "cube.zarr",
            cube=cube,
            sample_ids=["a", "b"],
            labels=[0, 1],
            classes=["Forest", "River"],
            splits=["train", "test"],
        )
    calls = open_group.return_value.create_array.call_args_list
    by_name = {call.args[0]: call.kwargs for call in calls}
    assert by_name["sample_id"]["dtype"] == "str"
    assert by_name["sample_id"]["shape"] == (2,)
    open_group.return_value.create_array.return_value.__setitem__.assert_any_call(
        slice(None), ["a", "b"]
    )
    assert by_name["class"]["attributes"]["classes"] == ["Forest", "River"]
    assert by_name["class"]["chunks"] == (2,)
    assert "fill_value" not in by_name["class"]
    assert not {"_FillValue", "scale_factor", "add_offset"} & set(
        by_name["class"]["attributes"]
    )
    assert by_name["split"]["dimension_names"] == ("sample_id",)
    assert "time" not in by_name
    assert by_name["b01"]["shape"] == (2, 80, 60)
    assert by_name["b01"]["dimension_names"] == ("sample_id", "x", "y")
    assert by_name["b01"]["attributes"]["spatial:shape"] == [60, 80]


def test_time_coordinate_preserves_timestamps_and_missing_values(tmp_path):
    cube = Cube.model_validate(profile_data())
    times = np.array(["2026-01-01", "NaT"], dtype="datetime64[ns]")
    with patch("eopf4ai.store.zarr.open_group") as open_group:
        create_cube_store(
            tmp_path / "cube.zarr", cube=cube, sample_ids=["a", "b"], time_axis=times
        )
    calls = open_group.return_value.create_array.call_args_list
    by_name = {call.args[0]: call.kwargs for call in calls}
    np.testing.assert_array_equal(by_name["time"]["data"], times)
    assert by_name["time"]["dimension_names"] == ("sample_id",)


@pytest.mark.parametrize("shards", [(4, 20, 40), None])
def test_selection_coordinates_use_one_chunk(tmp_path, shards):
    data = profile_data()
    data["storage"]["chunks"] = None
    data["storage"]["shards"] = shards
    cube = Cube.model_validate(data)
    with patch("eopf4ai.store.zarr.open_group") as open_group:
        create_cube_store(tmp_path / "cube.zarr", cube=cube, sample_ids=["a", "b"])
    calls = open_group.return_value.create_array.call_args_list
    by_name = {call.args[0]: call.kwargs for call in calls}
    assert by_name["y"]["chunks"] == (100,)
    assert by_name["x"]["chunks"] == (100,)
    assert by_name["sample_id"]["chunks"] == (2,)


def test_samples_without_time_and_with_optional_labels(tmp_path):
    path = tmp_path / "cube.zarr"
    cube = Cube.model_validate(profile_data())
    create_cube_store(
        path,
        cube=cube,
        sample_ids=["a", "b"],
        splits=["train", "test"],
        labels=[1, 0],
        classes=["Forest", "River"],
    )
    root = zarr.open_group(path, mode="r")
    assert root["b01"].shape == (2, 100, 100)
    assert root["sample_id"][:].tolist() == ["a", "b"]
    assert "time" not in root
    assert root["split"][:].tolist() == ["train", "test"]
    assert root["class"].attrs["classes"] == ["Forest", "River"]
    assert not {"_FillValue", "scale_factor", "add_offset"} & set(root["class"].attrs)
    assert root["class"][:].tolist() == [1, 0]
    assert root["class"].chunks == (2,)
    validate_store(path, profile=cube)
    validate_subset_bounds({"sample_id": [0, 1], "x": [0, 64], "y": [0, 64]}, path=path)


def test_sample_ids_and_splits_can_be_updated_to_longer_strings(tmp_path):
    path = tmp_path / "cube.zarr"
    cube = Cube.model_validate(profile_data())
    create_cube_store(path, cube=cube, sample_ids=["a", "b"], splits=["val", "test"])
    root = zarr.open_group(path, mode="r+")
    root["sample_id"][0] = "longer-sample-id-ä"
    root["split"][0] = "validation"
    assert root["sample_id"][:].tolist() == ["longer-sample-id-ä", "b"]
    assert root["split"][:].tolist() == ["validation", "test"]
    validate_store(path, profile=cube)
    with xr.open_zarr(path, chunks=None, consolidated=False) as ds:
        assert ds.sel(sample_id="longer-sample-id-ä")["split"].item() == "validation"


def test_empty_class_array_uses_valid_chunk_size(tmp_path):
    cube = Cube.model_validate(profile_data())
    with patch("eopf4ai.store.zarr.open_group") as open_group:
        create_cube_store(tmp_path / "cube.zarr", cube=cube, sample_ids=[], labels=[])
    calls = open_group.return_value.create_array.call_args_list
    by_name = {call.args[0]: call.kwargs for call in calls}
    assert by_name["class"]["chunks"] == (1,)


def test_optional_time_and_labels_without_names(tmp_path):
    path = tmp_path / "cube.zarr"
    cube = Cube.model_validate(profile_data())
    times = np.array(["2026-01-01", "NaT"], dtype="datetime64[ns]")
    create_cube_store(
        path, cube=cube, sample_ids=["a", "b"], time_axis=times, labels=[0, -1]
    )
    root = zarr.open_group(path, mode="r")
    assert np.isnat(root["time"][1])
    assert "classes" not in root["class"].attrs
    assert "split" not in root
    validate_store(path, profile=cube)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"sample_ids": ["a", "a"]},
        {"sample_ids": [""]},
        {"sample_ids": ["a"], "splits": []},
        {"sample_ids": ["a"], "time_axis": np.array([], dtype="datetime64[ns]")},
        {"sample_ids": ["a"], "labels": [2], "classes": ["forest"]},
        {"sample_ids": ["a"], "classes": ["forest"]},
        {"sample_ids": ["a"], "labels": [128]},
        {"sample_ids": ["a"], "labels": [-129]},
        {"sample_ids": ["a"], "labels": [0], "classes": []},
        {"sample_ids": ["a"], "labels": [0], "classes": ["forest", "forest"]},
        {"sample_ids": ["a"], "time_axis": ["2026-01-01"]},
        {
            "sample_ids": ["a"],
            "time_axis": np.array(["3000-01-01"], dtype="datetime64[D]"),
        },
        {
            "sample_ids": ["a"],
            "time_axis": np.array(
                ["1970-01-01T00:00:00.000000000001"], dtype="datetime64[ps]"
            ),
        },
        {"sample_ids": ["a"], "time_axis": pd.DatetimeIndex(["2026-01-01"], tz="UTC")},
    ],
)
def test_invalid_sample_metadata_rejected_before_creation(tmp_path, kwargs):
    path = tmp_path / "cube.zarr"
    with pytest.raises(ValueError):
        create_cube_store(path, cube=Cube.model_validate(profile_data()), **kwargs)
    assert not path.exists()


def test_custom_codecs_rejected_before_creation(tmp_path):
    cube = Cube.model_validate(profile_data())
    cube.storage.codecs = [{"name": "custom"}]
    path = tmp_path / "cube.zarr"
    with pytest.raises(ValueError, match="custom codecs"):
        create_cube_store(path, cube=cube, sample_ids=["a"])
    assert not path.exists()
