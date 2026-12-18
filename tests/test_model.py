"""Tests for the cube profile model."""

import unittest

from pydantic import ValidationError

from eopf4ai.model import Cube
from eopf4ai.resources import load_packaged_grid_catalog, load_packaged_product_profile
from tests.support import profile_data


class ModelTests(unittest.TestCase):
    def test_example_and_encoding(self):
        cube = Cube.model_validate(profile_data())
        self.assertEqual(len(cube.variables), 13)
        for variable in cube.variables:
            if variable.kind == "reflectance":
                self.assertEqual(variable.encoding.scale_factor, 0.0001)
                self.assertEqual(variable.encoding.add_offset, -0.1)
            else:
                self.assertIsNone(variable.encoding.scale_factor)
                self.assertIsNone(variable.encoding.add_offset)
        self.assertEqual(
            (cube.variables[0].encoding.dtype, cube.variables[0].resampling_method),
            ("uint16", "bilinear"),
        )
        self.assertEqual(
            (cube.variables[-1].encoding.dtype, cube.variables[-1].resampling_method),
            ("uint16", "bilinear"),
        )

    def test_unknown_profile_fields_are_rejected(self):
        for section in (None, "provenance", "storage"):
            with self.subTest(section=section):
                data = profile_data()
                target = data if section is None else data[section]
                target["unknown_field"] = "unexpected"
                with self.assertRaises(ValidationError):
                    Cube.model_validate(data)

    def test_invalid_crs(self):
        data = profile_data()
        data["grid"]["epsg"] = 32731
        with self.assertRaises(ValidationError):
            Cube.model_validate(data)

    def test_geozarr_requirements_are_mandatory_and_supported(self):
        for change in ("missing", "attribute", "convention", "version", "duplicate"):
            with self.subTest(change=change):
                data = profile_data()
                if change == "missing":
                    del data["geozarr"]
                elif change == "attribute":
                    data["geozarr"]["required_attributes"].remove("spatial:bbox")
                elif change == "convention":
                    data["geozarr"]["conventions"].pop()
                elif change == "version":
                    data["geozarr"]["conventions"][0]["version"] = "0.2"
                else:
                    data["geozarr"]["required_attributes"].append("proj:code")
                with self.assertRaises(ValidationError):
                    Cube.model_validate(data)

    def test_categorical_interpolation(self):
        data = profile_data()
        data["variables"][-1].update(kind="categorical", resampling_method="bilinear")
        with self.assertRaises(ValidationError):
            Cube.model_validate(data)

    def test_coarse_reflectance_resampling(self):
        data = profile_data()
        data["variables"][0]["resampling_method"] = "nearest"
        with self.assertRaises(ValidationError):
            Cube.model_validate(data)

    def test_invalid_encodings_resampling_and_storage_shapes(self):
        cases = (
            (
                "reflectance must use uint16",
                lambda d: d["variables"][0]["encoding"].update(dtype="int8"),
            ),
            (
                "chunks must contain positive",
                lambda d: d["storage"].update(chunks=[1, 0, 1]),
            ),
            (
                "shard dimensions must be multiples",
                lambda d: d["storage"].update(chunks=[1, 2, 2], shards=[1, 3, 4]),
            ),
            (
                "x must have dimensions",
                lambda d: d["coordinates"]["x"].update(dimensions=["y"]),
            ),
            (
                "time has an incorrect required setting",
                lambda d: d["coordinates"]["time"].update(required=True),
            ),
            (
                "root-level array names",
                lambda d: d["variables"][0].update(name="reflectance/b01"),
            ),
        )
        for message, change in cases:
            with self.subTest(message=message):
                data = profile_data()
                change(data)
                with self.assertRaisesRegex(ValidationError, message):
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

    def test_source_resolution_and_categorical_dtype_are_not_sentinel_specific(self):
        data = profile_data()
        data["variables"][1].update(
            source_resolution_m=300, resampling_method="bilinear"
        )
        data["variables"][-1].update(kind="categorical", resampling_method="nearest")
        data["variables"][-1]["encoding"]["dtype"] = "int16"
        cube = Cube.model_validate(data)
        self.assertEqual(cube.variables[1].source_resolution_m, 300)
        self.assertEqual(cube.variables[-1].encoding.dtype, "int16")

    def test_invalid_resampling_values(self):
        for method in ("none", "", "lilinear"):
            with self.subTest(method=method):
                data = profile_data()
                data["variables"][0]["resampling_method"] = method
                with self.assertRaises(ValidationError):
                    Cube.model_validate(data)

    def test_coordinate_and_variable_paths_cannot_collide(self):
        data = profile_data()
        data["variables"][0]["name"] = "sample_id"
        with self.assertRaises(ValidationError):
            Cube.model_validate(data)

    def test_selected_classification_must_match_sample_dimension(self):
        from eopf4ai.resources import load_packaged_label_profile

        data = profile_data()
        classification = load_packaged_label_profile("classification")
        classification["layouts"]["single-label"]["dimensions"] = ["x"]
        data["label_profiles"] = {"classification": classification}
        with self.assertRaisesRegex(ValidationError, "must align with sample_id"):
            Cube.model_validate(data)

    def test_selected_profile_key_must_match_profile_name(self):
        from eopf4ai.resources import load_packaged_label_profile

        data = profile_data()
        data["label_profiles"] = {"wrong": load_packaged_label_profile("split")}
        with self.assertRaisesRegex(ValidationError, "key must match"):
            Cube.model_validate(data)

    def test_split_profile_rejects_wrong_dimensions_and_dtype(self):
        from eopf4ai.resources import load_packaged_label_profile

        for field, value in (("dimensions", ["x"]), ("dtype", "int8")):
            with self.subTest(field=field):
                data = profile_data()
                split = load_packaged_label_profile("split")
                split[field] = value
                data["label_profiles"] = {"split": split}
                with self.assertRaises(ValidationError):
                    Cube.model_validate(data)


class GridCatalogTests(unittest.TestCase):
    def test_all_zones_resolve_and_enclose_standard_bounds(self):
        profile = load_packaged_product_profile("sen2l1c")
        catalog = load_packaged_grid_catalog("utm-10m")
        grids = catalog["grids"]
        self.assertEqual(len(grids), 120)
        for hemisphere, suffix in (("north", "N"), ("south", "S")):
            for zone in range(1, 61):
                key = f"{zone:02d}{suffix}"
                grid = grids[key]
                cube = Cube.model_validate({**profile, "id": key, "grid": grid})
                self.assertEqual(cube.grid.zone, zone)
                self.assertEqual(cube.grid.hemisphere, hemisphere)
                self.assertEqual(grid["origin_x"], 166020)
                self.assertEqual(grid["width"], 66796)
                if hemisphere == "north":
                    self.assertEqual(
                        (grid["origin_y"], grid["height"]), (9329010, 932901)
                    )
                else:
                    self.assertEqual(
                        (grid["origin_y"], grid["height"]), (10000000, 888309)
                    )
