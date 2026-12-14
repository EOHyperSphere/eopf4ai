"""Tests for STAC and Zarr validation."""

import unittest

import numpy as np
import zarr
from jsonschema.exceptions import ValidationError as SchemaError

from eopf4ai.store import create_cube_store
from eopf4ai.validation import validate_stac, validate_store, validate_subset_bounds
from tests.support import StoreFixture, item_data


class StacTests(unittest.TestCase):
    def test_item(self):
        validate_stac(item_data())

    def test_missing_subset(self):
        data = item_data()
        del data["properties"]["eopf4ai:subset"]
        with self.assertRaises(SchemaError):
            validate_stac(data)

    def test_invalid_bounds_and_asset(self):
        data = item_data()
        data["properties"]["eopf4ai:subset"]["time"] = [1, 1]
        with self.assertRaises(ValueError):
            validate_stac(data)
        data["properties"]["eopf4ai:subset"]["time"] = [0, 1]
        data["properties"]["eopf4ai:subset"]["asset"] = "missing"
        with self.assertRaises(ValueError):
            validate_stac(data)


class StoreValidationTests(StoreFixture):
    def test_real_store(self):
        validate_store(self.path, self.profile)
        validate_subset_bounds(item_data(), self.path, self.profile)

    def test_resampling_method_must_match_profile(self):
        root = zarr.open_group(str(self.path), mode="a")
        root[self.profile.variables[0].name].attrs["resampling_method"] = "nearest"
        with self.assertRaisesRegex(ValueError, "resampling_method"):
            validate_store(self.path, self.profile)

    def test_coordinate_values_and_scaling_must_match_profile(self):
        root = zarr.open_group(str(self.path), mode="a")
        root["x"][0] = 0
        with self.assertRaisesRegex(ValueError, "coordinate endpoints"):
            validate_store(self.path, self.profile)
        root["x"][0] = self.profile.grid.origin_x + 5
        root["B01"].attrs["add_offset"] = 0
        with self.assertRaisesRegex(ValueError, "add_offset"):
            validate_store(self.path, self.profile)

    def test_wrong_dtype(self):
        root = zarr.open_group(str(self.path), mode="a")
        del root[self.profile.variables[0].name]
        root.create_array(
            self.profile.variables[0].name,
            shape=(2, 100, 100),
            dtype="int8",
            dimension_names=("time", "y", "x"),
        )
        with self.assertRaisesRegex(ValueError, "dtype"):
            validate_store(self.path, self.profile)

    def test_subset_out_of_bounds(self):
        item = item_data()
        item["properties"]["eopf4ai:subset"]["time"] = [0, 3]
        with self.assertRaisesRegex(ValueError, "exceeds"):
            validate_subset_bounds(item, self.path, self.profile)

    def test_coordinate_length_mismatch(self):
        root = zarr.open_group(str(self.path), mode="a")
        root["tile_id"].resize((1,))
        with self.assertRaisesRegex(ValueError, "lengths differ"):
            validate_store(self.path, self.profile)

    def test_rejects_non_v3_store(self):
        path = self.path.parent / "v2.zarr"
        zarr.open_group(str(path), mode="w", zarr_format=2)
        with self.assertRaisesRegex(ValueError, "must use Zarr v3"):
            validate_store(path, self.profile)

    def test_rejects_inconsistent_store_metadata_and_arrays(self):
        cases = (
            ("profile", "eopf4ai:profile"),
            ("grid", "eopf4ai:grid"),
            ("time_group", "time and tile_id must be arrays"),
            ("time_dimensions", "one-dimensional time coordinate"),
            ("time_dtype", "time coordinate must be datetime"),
            ("tile_dtype", "tile_id coordinate must contain strings"),
            ("x_shape", "incorrect coordinate shape"),
            ("x_units", "units differ"),
            ("variable_group", "expected an array"),
            ("variable_shape", "expected shape"),
            ("variable_dimensions", "incorrect dimension names"),
            ("conventions", "missing Zarr spatial conventions"),
        )
        for case, message in cases:
            with self.subTest(case=case):
                path = self.path.parent / f"{case}.zarr"
                create_cube_store(
                    path,
                    self.profile,
                    time_axis=np.array(
                        ["2026-01-01", "2026-01-02"], dtype="datetime64[ns]"
                    ),
                )
                root = zarr.open_group(str(path), mode="a")
                if case == "profile":
                    root.attrs["eopf4ai:profile"] = "wrong"
                elif case == "grid":
                    root.attrs["eopf4ai:grid"] = {}
                elif case in ("time_group", "variable_group"):
                    name = "time" if case == "time_group" else "B01"
                    del root[name]
                    root.create_group(name)
                elif case in ("time_dimensions", "time_dtype", "tile_dtype"):
                    name = "tile_id" if case == "tile_dtype" else "time"
                    del root[name]
                    root.create_array(
                        name,
                        shape=(2,),
                        dtype="int32" if case.endswith("dtype") else "str",
                        dimension_names=(
                            ("x",) if case == "time_dimensions" else ("time",)
                        ),
                    )
                elif case == "x_shape":
                    root["x"].resize((99,))
                elif case == "x_units":
                    root["x"].attrs["units"] = "km"
                elif case == "variable_shape":
                    root["B01"].resize((1, 100, 100))
                elif case == "variable_dimensions":
                    del root["B01"]
                    root.create_array(
                        "B01",
                        shape=(2, 100, 100),
                        dtype="int16",
                        dimension_names=("time", "x", "y"),
                    )
                elif case == "conventions":
                    root["B01"].attrs["zarr_conventions"] = []
                with self.assertRaisesRegex(ValueError, message):
                    validate_store(path, self.profile)
