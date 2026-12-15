import json
import tempfile
import unittest
from pathlib import Path

import zarr
from jsonschema.exceptions import ValidationError as SchemaError
from pydantic import ValidationError

from eopf4ai.model import Cube
from eopf4ai.validation import validate_stac, validate_store, validate_subset_bounds

ROOT = Path(__file__).resolve().parents[1]


def profile_data(variant: str = "utm"):
    return json.loads((ROOT / f"examples/sen2l1c-{variant}-cube.json").read_text())


def item_data(variant: str = "utm"):
    return json.loads((ROOT / f"examples/sen2l1c-{variant}-stac-item.json").read_text())


class ModelTests(unittest.TestCase):
    def test_example_and_encoding(self):
        cube = Cube.model_validate(profile_data())
        self.assertEqual(len(cube.variables), 14)
        self.assertEqual(
            (cube.variables[0].encoding.dtype, cube.variables[0].resampling_method),
            ("int16", "bilinear"),
        )
        self.assertEqual(
            (cube.variables[-1].encoding.dtype, cube.variables[-1].resampling_method),
            ("int8", "nearest"),
        )

    def test_invalid_crs(self):
        data = profile_data()
        data["grid"]["epsg"] = 32731
        with self.assertRaises(ValidationError):
            Cube.model_validate(data)

    def test_categorical_interpolation(self):
        data = profile_data()
        data["variables"][-1]["resampling_method"] = "bilinear"
        with self.assertRaises(ValidationError):
            Cube.model_validate(data)

    def test_coarse_reflectance_resampling(self):
        data = profile_data()
        data["variables"][0]["resampling_method"] = "nearest"
        with self.assertRaises(ValidationError):
            Cube.model_validate(data)

    def test_optional_resampling(self):
        for index in (0, 1, -1):
            for omit in (False, True):
                with self.subTest(index=index, omit=omit):
                    data = profile_data()
                    if omit:
                        data["variables"][index].pop("resampling_method", None)
                    else:
                        data["variables"][index]["resampling_method"] = None
                    self.assertIsNone(
                        Cube.model_validate(data).variables[index].resampling_method
                    )

    def test_invalid_resampling_values(self):
        for method in ("none", "", "lilinear"):
            with self.subTest(method=method):
                data = profile_data()
                data["variables"][0]["resampling_method"] = method
                with self.assertRaises(ValidationError):
                    Cube.model_validate(data)

    def test_coordinate_and_variable_paths_cannot_collide(self):
        data = profile_data()
        data["coordinates"]["tile_id"]["path"] = data["variables"][0]["path"]
        with self.assertRaises(ValidationError):
            Cube.model_validate(data)


class StacTests(unittest.TestCase):
    def test_item(self):
        for variant in "utm", "healpix":
            validate_stac(item_data(variant), variant=variant)

    def test_missing_subset(self):
        for variant in "utm", "healpix":
            data = item_data(variant)
            del data["properties"][f"eopf4ai:{variant}-subset"]
            with self.assertRaises(SchemaError):
                validate_stac(data, variant=variant)

    def test_invalid_bounds_and_asset(self):
        data = item_data()
        data["properties"]["eopf4ai:utm-subset"]["time"] = [1, 1]
        with self.assertRaises(ValueError):
            validate_stac(data)
        data["properties"]["eopf4ai:utm-subset"]["time"] = [0, 1]
        data["properties"]["eopf4ai:utm-subset"]["asset"] = "missing"
        with self.assertRaises(ValueError):
            validate_stac(data)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "cube.zarr"
        self.profile = Cube.model_validate(profile_data())
        root = zarr.open_group(str(self.path), mode="w", zarr_format=3)
        root.attrs.update(
            {
                "eopf4ai:profile": self.profile.profile,
                "eopf4ai:grid": self.profile.grid.model_dump(),
            }
        )
        for coord in (self.profile.coordinates.time, self.profile.coordinates.tile_id):
            root.create_array(
                coord.path, shape=(2,), dtype="str", dimension_names=("time",)
            )
        for var in self.profile.variables:
            a = root.create_array(
                var.path,
                shape=(2, self.profile.grid.height, self.profile.grid.width),
                dtype=var.encoding.dtype,
                dimension_names=var.dimensions,
            )
            if var.resampling_method is not None:
                a.attrs["resampling_method"] = var.resampling_method

    def test_real_store(self):
        validate_store(self.path, self.profile)
        validate_subset_bounds(item_data(), self.path, self.profile)

    def test_resampling_method_must_match_profile(self):
        root = zarr.open_group(str(self.path), mode="a")
        root[self.profile.variables[0].path].attrs["resampling_method"] = "nearest"
        with self.assertRaisesRegex(ValueError, "resampling_method"):
            validate_store(self.path, self.profile)

    def test_wrong_dtype(self):
        root = zarr.open_group(str(self.path), mode="a")
        del root[self.profile.variables[0].path]
        root.create_array(
            self.profile.variables[0].path,
            shape=(2, 100, 100),
            dtype="int8",
            dimension_names=("time", "y", "x"),
        )
        with self.assertRaisesRegex(ValueError, "dtype"):
            validate_store(self.path, self.profile)

    def test_subset_out_of_bounds(self):
        item = item_data()
        item["properties"]["eopf4ai:utm-subset"]["time"] = [0, 3]
        with self.assertRaisesRegex(ValueError, "exceeds"):
            validate_subset_bounds(item, self.path, self.profile)

    def test_coordinate_length_mismatch(self):
        root = zarr.open_group(str(self.path), mode="a")
        root[self.profile.coordinates.tile_id.path].resize((1,))
        with self.assertRaisesRegex(ValueError, "lengths differ"):
            validate_store(self.path, self.profile)


if __name__ == "__main__":
    unittest.main()
