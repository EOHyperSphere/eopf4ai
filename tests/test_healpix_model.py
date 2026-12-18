"""HEALPix profile contract tests."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from eopf4ai.conventions import spatial
from eopf4ai.healpix_model import HealpixCube
from eopf4ai.healpix_store import load_healpix_cube_profile
from eopf4ai.resources import load_packaged_label_profile


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("resolution", "expected 12m"),
        ("cell_count", "should have"),
        ("categorical_bilinear", "categorical and quality"),
        ("reflectance_dtype", "reflectance must use uint16"),
        ("reflectance_nearest", "coarser reflectance"),
        ("negative_chunks", "positive integers"),
        ("misaligned_shards", "multiples of chunk"),
        ("sample_dtype", "sample_id must have dimensions"),
        ("time_dtype", "time must have dimensions"),
        ("missing_dggs", "geozarr requires dggs"),
        ("missing_attribute", "each supported required attribute"),
        ("duplicate_variables", "names must be unique"),
        ("reserved_name", "names must be unique"),
        ("nested_name", "root-level array"),
        ("label_key", "label profile key"),
        ("label_layout", "classification profile must align"),
    ],
)
def test_rejects_invalid_healpix_profile(case, message):
    data = load_healpix_cube_profile("sen2l1c-healpix").model_dump(mode="json")
    variable = data["variables"][0]
    if case == "resolution":
        data["grid"]["resolution_m"] = 6
    elif case == "cell_count":
        data["grid"]["n_cells"] = 13194139533312
    elif case == "categorical_bilinear":
        variable.update(kind="categorical", resampling_method="bilinear")
    elif case == "reflectance_dtype":
        variable["encoding"]["dtype"] = "int8"
    elif case == "reflectance_nearest":
        variable["resampling_method"] = "nearest"
    elif case == "negative_chunks":
        data["storage"]["chunks"][0] = 0
    elif case == "misaligned_shards":
        data["storage"]["shards"][1] += 1
    elif case in ("sample_dtype", "time_dtype"):
        name = "sample_id" if case == "sample_dtype" else "time"
        data["coordinates"][name]["dtype"] = "float32"
    elif case == "missing_dggs":
        data["geozarr"]["conventions"] = []
    elif case == "missing_attribute":
        data["geozarr"]["required_attributes"].pop()
    elif case == "duplicate_variables":
        data["variables"].append(deepcopy(variable))
    elif case == "reserved_name":
        variable["name"] = "sample_id"
    elif case == "nested_name":
        variable["name"] = "group/band"
    elif case in ("label_key", "label_layout"):
        label = load_packaged_label_profile("classification")
        if case == "label_key":
            data["label_profiles"]["incorrect"] = label
        else:
            label["layouts"]["single-label"]["dimensions"] = ["time"]
            data["label_profiles"]["classification"] = label
    with pytest.raises(ValidationError, match=message):
        HealpixCube.model_validate(data)


def test_spatial_grid_dispatch():
    grid = load_healpix_cube_profile("sen2l1c-healpix").grid
    assert spatial.attributes(grid) == {"spatial:bbox": [-180, -90, 180, 90]}
    with pytest.raises(ValueError, match="Unknown grid type"):
        spatial.attributes(object())
