"""Validate malformed sample and label metadata without a filesystem store."""

from unittest.mock import MagicMock, patch

import numpy as np
import pytest
import zarr

from eopf4ai.model import Cube
from eopf4ai.validation import validate_stac, validate_store
from tests.support import profile_data


def array(values, dtype, *, dimensions=("sample_id",), attrs=None, fill_value=None):
    values = np.asarray(values, dtype=dtype)
    result = MagicMock(spec=zarr.Array)
    result.ndim = values.ndim
    result.shape = values.shape
    result.dtype = values.dtype
    result.metadata.dimension_names = dimensions
    result.attrs = attrs or {}
    result.fill_value = fill_value
    result.__getitem__.side_effect = lambda key: values[key]
    return result


def sample_root(cube):
    entries = {"sample_id": array(["sample-1", "sample-2"], "str")}
    root = MagicMock()
    root.metadata.zarr_format = 3
    root.attrs = {
        "eopf4ai:profile": cube.profile,
        "eopf4ai:source_product_type": cube.provenance.source_product_type,
        "eopf4ai:processing_software": cube.provenance.processing_software,
        "eopf4ai:processing_version": cube.provenance.processing_version,
        "eopf4ai:license": cube.license,
    }
    root.__getitem__.side_effect = entries.__getitem__
    root.__contains__.side_effect = entries.__contains__
    return root, entries


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("sample_group", "sample_id must be a one-dimensional array"),
        ("sample_dimensions", "sample_id must have dimension sample_id"),
        ("sample_empty", "sample_id values must be nonempty and unique"),
        ("sample_duplicate", "sample_id values must be nonempty and unique"),
        ("split_dtype", "split coordinate must contain strings"),
        ("split_empty", "split coordinate values must be nonempty"),
        ("label_shape", "class must be an int8 array aligned"),
        ("label_negative", "label class code is outside the classes array"),
        ("classes_duplicate", "classes must contain unique nonempty names"),
        ("classes_type", "classes must contain unique nonempty names"),
        ("label_out_of_range", "label class code is outside the classes array"),
    ],
)
def test_rejects_malformed_sample_metadata(case, message):
    cube = Cube.model_validate(profile_data())
    root, entries = sample_root(cube)
    if case == "sample_group":
        entries["sample_id"] = object()
    elif case == "sample_dimensions":
        entries["sample_id"].metadata.dimension_names = ("x",)
    elif case == "sample_empty":
        entries["sample_id"] = array(["", "sample-2"], "str")
    elif case == "sample_duplicate":
        entries["sample_id"] = array(["same", "same"], "str")
    elif case == "split_dtype":
        entries["split"] = array([0, 1], "int8")
    elif case == "split_empty":
        entries["split"] = array(["train", ""], "str")
    else:
        values = [-2, 0] if case == "label_negative" else [0, 1]
        if case == "label_shape":
            values = [0]
        attrs = {}
        if case == "classes_duplicate":
            attrs["classes"] = ["forest", "forest"]
        elif case == "classes_type":
            attrs["classes"] = "forest"
        elif case in ("label_out_of_range", "label_negative"):
            attrs["classes"] = ["forest"]
        entries["class"] = array(values, "int8", attrs=attrs)
    with patch("zarr.open_group", return_value=root):
        with pytest.raises(ValueError, match=message):
            validate_store("unused.zarr", profile=cube)


def test_unknown_stac_variant_is_rejected():
    with pytest.raises(ValueError, match="Unknown variant"):
        validate_stac({}, variant="unknown")
