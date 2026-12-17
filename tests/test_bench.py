"""Checks for reusable Bench label profiles."""

import pytest

from eopf4ai.bench import LabelProfile, SplitProfile
from eopf4ai.resources import load_packaged_label_profile


@pytest.mark.parametrize(
    ("name", "layout", "dimensions"),
    [
        ("classification", "single-label", ("sample_id",)),
        ("classification", "multi-label", ("sample_id", "class_id")),
    ],
)
def test_label_profile_layouts(name, layout, dimensions):
    profile = LabelProfile.model_validate(load_packaged_label_profile(name))
    assert profile.name == "class"
    assert profile.layouts[layout].dimensions == dimensions


@pytest.mark.parametrize("name", ["../products/sen2l1c", "segmentation", "regression"])
def test_unknown_label_profile_is_rejected(name):
    with pytest.raises(ValueError, match="unknown label profile"):
        load_packaged_label_profile(name)


def test_split_profile_describes_optional_sample_coordinate():
    split = SplitProfile.model_validate(load_packaged_label_profile("split"))
    assert split.dimensions == ("sample_id",)
    assert not split.required
    assert split.examples == ["train", "val", "test"]
