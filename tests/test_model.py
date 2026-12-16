"""Tests for the cube profile model."""

import json
import tempfile
import unittest
from pathlib import Path

import zarr
from jsonschema.exceptions import ValidationError as SchemaError
from pydantic import ValidationError

from eopf4ai.model import Cube
from eopf4ai.resources import load_packaged_grid_catalog, load_packaged_profile
from tests.support import profile_data
from eopf4ai.validation import validate_stac, validate_store, validate_subset_bounds

ROOT = Path(__file__).resolve().parents[1]


def profile_data(variant: str = "utm"):
    return json.loads((ROOT / f"examples/sen2l1c-{variant}-cube.json").read_text())


def item_data(variant: str = "utm"):
    return json.loads((ROOT / f"examples/sen2l1c-{variant}-stac-item.json").read_text())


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
            ("int16", "bilinear"),
        )
        self.assertEqual(
            (cube.variables[-1].encoding.dtype, cube.variables[-1].resampling_method),
            ("int16", "bilinear"),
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
                "reflectance must use int16",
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


class GridCatalogTests(unittest.TestCase):
    def test_all_zones_resolve_and_enclose_standard_bounds(self):
        profile = load_packaged_profile("sen2l1c")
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
