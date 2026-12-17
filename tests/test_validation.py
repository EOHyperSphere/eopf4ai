"""Tests for STAC and Zarr validation."""

import json
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
import pystac
import zarr
from jsonschema.exceptions import ValidationError as SchemaError

from eopf4ai.store import create_cube_store
from eopf4ai.validation import validate_stac, validate_store, validate_subset_bounds
from tests.support import EXAMPLES, StoreFixture, item_data


class StacTests(unittest.TestCase):
    def test_healpix_asset_subsets_and_ranges(self):
        data = json.loads((EXAMPLES / "stac-item-sen2l1c-healpix.json").read_text())
        subset = data["assets"]["zarr"]["eopf4ai:healpix-subset"]
        with patch.object(pystac.Item, "validate", return_value=[]):
            self.assertEqual(validate_stac(data, variant="healpix"), [])
            for ranges in ([100, 100], [100, 200, 300], [200, 100]):
                subset["cell_id"] = ranges
                with (
                    self.subTest(ranges=ranges),
                    self.assertRaisesRegex(ValueError, "cell_id"),
                ):
                    validate_stac(data, variant="healpix")
            subset["cell_id"] = [100, 200]
            subset["sample_id"] = [1, 1]
            with self.assertRaisesRegex(ValueError, "sample_id"):
                validate_stac(data, variant="healpix")
            del data["assets"]["zarr"]["eopf4ai:healpix-subset"]
            with self.assertRaises(SchemaError):
                validate_stac(data, variant="healpix")

    def test_healpix_cell_id_is_an_additional_datacube_dimension(self):
        data = json.loads((EXAMPLES / "stac-item-sen2l1c-healpix.json").read_text())
        dimension = data["properties"]["cube:dimensions"]["cell_id"]
        self.assertEqual(dimension["type"], "healpix")
        self.assertNotIn("axis", dimension)

    def test_item(self):
        item = pystac.Item.from_dict(item_data())
        item.set_self_href("/tmp/example/item.json")
        with (
            patch.object(pystac.Item, "validate", return_value=[]),
            patch("eopf4ai.validation.validate_subset_bounds") as bounds,
        ):
            validate_stac(item)
            bounds.assert_called_once_with(
                item.assets["zarr"].extra_fields["eopf4ai:utm-subset"],
                path="/tmp/example/data/sen2l1c_utm32n.zarr",
            )

    def test_declared_extensions_are_validated_for_items_and_dicts(self):
        data = item_data()
        extension = "https://example.com/extension/schema.json"
        data["stac_extensions"].append(extension)
        data["assets"]["zarr"]["href"] = "/tmp/cube.zarr"
        item = pystac.Item.from_dict(data)
        with (
            patch.object(
                pystac.Item, "validate", autospec=True, return_value=[extension]
            ) as validate,
            patch("eopf4ai.validation.validate_subset_bounds") as bounds,
        ):
            self.assertEqual(validate_stac(item), [extension])
            self.assertEqual(
                validate.call_args.args[0].stac_extensions, data["stac_extensions"]
            )
            self.assertEqual(validate_stac(data), [extension])
            self.assertEqual(bounds.call_count, 2)
            self.assertIn(extension, data["stac_extensions"])
        with patch.object(
            pystac.Item, "validate", side_effect=ValueError("invalid extension")
        ):
            with self.assertRaisesRegex(ValueError, "invalid extension"):
                validate_stac(item)

    def test_example_does_not_declare_unpublished_extension(self):
        data = item_data()
        self.assertTrue(data["stac_extensions"])
        self.assertFalse(any("example.org" in uri for uri in data["stac_extensions"]))
        data["assets"]["zarr"]["href"] = "/tmp/cube.zarr"
        with (
            patch.object(
                pystac.Item, "validate", autospec=True, return_value=[]
            ) as validate,
            patch("eopf4ai.validation.validate_subset_bounds"),
        ):
            validate_stac(data)
            self.assertEqual(
                validate.call_args.args[0].stac_extensions, data["stac_extensions"]
            )

    def test_multiple_assets_have_independent_subsets(self):
        data = item_data()
        first = data["assets"]["zarr"]
        first["href"] = "/tmp/first.zarr"
        data["assets"]["other"] = {
            "href": "/tmp/other.zarr",
            "eopf4ai:utm-subset": {"sample_id": [1, 2], "y": [2, 5], "x": [3, 7]},
        }
        data["assets"]["thumbnail"] = {"href": "/tmp/preview.png"}
        with (
            patch.object(pystac.Item, "validate", return_value=[]),
            patch("eopf4ai.validation.validate_subset_bounds") as bounds,
        ):
            validate_stac(data)
        self.assertEqual(bounds.call_count, 2)
        bounds.assert_any_call(first["eopf4ai:utm-subset"], path="/tmp/first.zarr")
        bounds.assert_any_call(
            data["assets"]["other"]["eopf4ai:utm-subset"], path="/tmp/other.zarr"
        )
        data["assets"]["other"]["eopf4ai:utm-subset"]["x"] = [0, -1]
        with self.assertRaises(SchemaError):
            validate_stac(data)

    def test_relative_href_needs_item_location(self):
        with patch.object(pystac.Item, "validate", return_value=[]):
            with self.assertRaisesRegex(ValueError, "requires an Item with a self href"):
                validate_stac(item_data())

    def test_invalid_store_bounds_propagate(self):
        data = item_data()
        data["assets"]["zarr"]["href"] = "/tmp/cube.zarr"
        with (
            patch.object(pystac.Item, "validate", return_value=[]),
            patch(
                "eopf4ai.validation.validate_subset_bounds",
                side_effect=ValueError("exceeds"),
            ),
        ):
            with self.assertRaisesRegex(ValueError, "exceeds"):
                validate_stac(data)

    def test_bounds_use_store_coordinate_lengths(self):
        data = item_data()
        arrays = {}
        for axis, length in (("sample_id", 2), ("y", 100), ("x", 100)):
            array = MagicMock(spec=zarr.Array)
            array.ndim = 1
            array.shape = (length,)
            array.metadata.dimension_names = (axis,)
            arrays[axis] = array
        with patch("zarr.open_group", return_value=arrays) as open_group:
            validate_subset_bounds(
                data["assets"]["zarr"]["eopf4ai:utm-subset"], path="/tmp/cube.zarr"
            )
            open_group.assert_called_once_with("/tmp/cube.zarr", mode="r")
            for axis in ("sample_id", "y", "x"):
                bad = item_data()
                bad["assets"]["zarr"]["eopf4ai:utm-subset"][axis][1] = (
                    arrays[axis].shape[0] + 1
                )
                with self.subTest(axis=axis), self.assertRaisesRegex(ValueError, axis):
                    validate_subset_bounds(
                        bad["assets"]["zarr"]["eopf4ai:utm-subset"],
                        path="/tmp/cube.zarr",
                    )
            arrays["x"].metadata.dimension_names = ("y",)
            with self.assertRaisesRegex(ValueError, "one-dimensional coordinate"):
                validate_subset_bounds(
                    data["assets"]["zarr"]["eopf4ai:utm-subset"], path="/tmp/cube.zarr"
                )

    def test_inaccessible_store_is_reported(self):
        data = item_data()
        data["assets"]["zarr"]["href"] = "/tmp/missing.zarr"
        with (
            patch.object(pystac.Item, "validate", return_value=[]),
            patch("zarr.open_group", side_effect=FileNotFoundError("missing store")),
        ):
            with self.assertRaisesRegex(FileNotFoundError, "missing store"):
                validate_stac(data)

    def test_missing_subset(self):
        data = item_data()
        del data["assets"]["zarr"]["eopf4ai:utm-subset"]
        with self.assertRaises(SchemaError):
            validate_stac(data)

    def test_subset_asset_rejects_non_v3_media_type(self):
        data = item_data()
        data["assets"]["zarr"]["type"] = "application/vnd+zarr; version=2"
        with self.assertRaises(SchemaError):
            validate_stac(data)

    def test_invalid_ranges(self):
        data = item_data()
        data["assets"]["zarr"]["eopf4ai:utm-subset"]["sample_id"] = [1, 1]
        with self.assertRaises(ValueError):
            validate_stac(data)
        data["assets"]["zarr"]["eopf4ai:utm-subset"]["sample_id"] = [0, 1]
        data["assets"]["zarr"]["eopf4ai:utm-subset"]["x"] = [-1, 1]
        with self.assertRaises(SchemaError):
            validate_stac(data)


class StoreValidationTests(StoreFixture):
    def test_real_store(self):
        self.assertEqual(
            validate_store(self.path, profile=self.profile), "Store validation passed."
        )
        root = zarr.open_group(str(self.path), mode="r")
        self.assertEqual(
            dict(root.attrs),
            {
                "eopf4ai:profile": self.profile.profile,
                "eopf4ai:source_product_type": (
                    self.profile.provenance.source_product_type
                ),
                "eopf4ai:processing_software": (
                    self.profile.provenance.processing_software
                ),
                "eopf4ai:processing_version": self.profile.provenance.processing_version,
                "eopf4ai:license": self.profile.license,
            },
        )
        validate_subset_bounds(
            item_data()["assets"]["zarr"]["eopf4ai:utm-subset"], path=self.path
        )

    def test_stac_validates_referenced_store(self):
        data = item_data()
        data["assets"]["zarr"]["href"] = self.path.name
        item = pystac.Item.from_dict(data)
        item.set_self_href(str(self.path.parent / "item.json"))
        with patch.object(pystac.Item, "validate", return_value=[]):
            validate_stac(item)
            item.assets["zarr"].extra_fields["eopf4ai:utm-subset"]["x"] = [0, 101]
            with self.assertRaisesRegex(ValueError, "x: subset exceeds"):
                validate_stac(item)

    def test_resampling_method_must_match_profile(self):
        root = zarr.open_group(str(self.path), mode="a")
        root[self.profile.variables[0].name].attrs["resampling_method"] = "nearest"
        with self.assertRaisesRegex(ValueError, "resampling_method"):
            validate_store(self.path, profile=self.profile)

    def test_spatial_transform_must_match_grid(self):
        root = zarr.open_group(str(self.path), mode="a")
        root["b01"].attrs["spatial:transform"] = [10, 0, 0, 0, -10, 0]
        with self.assertRaisesRegex(ValueError, "spatial:transform.*differs from grid"):
            validate_store(self.path, profile=self.profile)

    def test_coordinate_values_and_scaling_must_match_profile(self):
        root = zarr.open_group(str(self.path), mode="a")
        root["x"][0] = 0
        with self.assertRaisesRegex(ValueError, "coordinate values"):
            validate_store(self.path, profile=self.profile)
        root["x"][0] = self.profile.grid.origin_x + 5
        root["b01"].attrs["add_offset"] = 0
        with self.assertRaisesRegex(ValueError, "add_offset"):
            validate_store(self.path, profile=self.profile)

    def test_validation_reads_each_coordinate_chunk_once(self):
        profile = self.profile.model_copy(deep=True)
        profile.grid.width = 13201
        profile.grid.height = 13205
        path = self.path.parent / "large-coordinates.zarr"
        create_cube_store(path, cube=profile, sample_ids=["sample-1"])
        reads = {"x": 0, "y": 0}
        getitem = zarr.Array.__getitem__

        def count_reads(array, selection):
            if array.path in reads:
                reads[array.path] += 1
            return getitem(array, selection)

        with patch.object(zarr.Array, "__getitem__", count_reads):
            validate_store(path, profile=profile)
        self.assertEqual(reads, {"x": 1, "y": 1})

        root = zarr.open_group(str(path), mode="a")
        root["y"][-1] = 0
        with self.assertRaisesRegex(ValueError, "y: coordinate values"):
            validate_store(path, profile=profile)

    def test_storage_layout_and_fill_value(self):
        for field, value, message in (
            ("chunks", (4, 132, 132), "chunks"),
            ("shards", (4, 2640, 2640), "shards"),
        ):
            with self.subTest(field=field):
                profile = self.profile.model_copy(deep=True)
                setattr(profile.storage, field, value)
                with self.assertRaisesRegex(ValueError, message):
                    validate_store(self.path, profile=profile)
        profile = self.profile.model_copy(deep=True)
        profile.variables[0].encoding.fill_value = -123
        with self.assertRaisesRegex(ValueError, "fill value"):
            validate_store(self.path, profile=profile)

    def test_coordinate_interior_and_variable_attributes(self):
        root = zarr.open_group(str(self.path), mode="a")
        root["x"][50] = 0
        with self.assertRaisesRegex(ValueError, "coordinate values"):
            validate_store(self.path, profile=self.profile)
        root["x"][50] = self.profile.grid.origin_x + 505
        for key in ("units", "description"):
            original = root["b01"].attrs[key]
            root["b01"].attrs[key] = "wrong"
            with self.assertRaisesRegex(ValueError, key):
                validate_store(self.path, profile=self.profile)
            root["b01"].attrs[key] = original
        root["b01"].attrs["scale_factor"] = 2
        with self.assertRaisesRegex(ValueError, "scale_factor"):
            validate_store(self.path, profile=self.profile)

    def test_fill_value_attribute_must_match_profile(self):
        root = zarr.open_group(str(self.path), mode="a")
        root["b01"].attrs["_FillValue"] = 1
        with self.assertRaisesRegex(ValueError, "_FillValue"):
            validate_store(self.path, profile=self.profile)

    def test_custom_profile_codecs_are_rejected(self):
        profile = self.profile.model_copy(deep=True)
        profile.storage.codecs = [{"name": "zstd"}]
        with self.assertRaisesRegex(ValueError, "custom profile codecs"):
            validate_store(self.path, profile=profile)

    def test_processing_provenance_fields_allow_unresolved_profile_values(self):
        root = zarr.open_group(str(self.path), mode="a")
        self.assertEqual(self.profile.provenance.processing_software, "")
        self.assertEqual(self.profile.provenance.processing_version, "")
        validate_store(self.path, profile=self.profile)

        values = {"processing_software": "forge-links", "processing_version": "0.1.0"}
        for name, value in values.items():
            root.attrs[f"eopf4ai:{name}"] = value
        validate_store(self.path, profile=self.profile)

        for name, value in values.items():
            key = f"eopf4ai:{name}"
            with self.subTest(field=name, case="specified profile"):
                profile = self.profile.model_copy(deep=True)
                setattr(profile.provenance, name, value)
                validate_store(self.path, profile=profile)
                root.attrs[key] = "different"
                with self.assertRaisesRegex(ValueError, f"{key} does not match profile"):
                    validate_store(self.path, profile=profile)
                root.attrs[key] = value

            for invalid in (None, 42):
                with self.subTest(field=name, case="invalid type", value=invalid):
                    root.attrs[key] = invalid
                    with self.assertRaisesRegex(ValueError, f"{key}.*contain a string"):
                        validate_store(self.path, profile=self.profile)
            with self.subTest(field=name, case="missing"):
                del root.attrs[key]
                with self.assertRaisesRegex(ValueError, f"{key}.*contain a string"):
                    validate_store(self.path, profile=self.profile)
            root.attrs[key] = value

    def test_wrong_dtype(self):
        root = zarr.open_group(str(self.path), mode="a")
        del root[self.profile.variables[0].name]
        root.create_array(
            self.profile.variables[0].name,
            shape=(2, 100, 100),
            dtype="int8",
            dimension_names=("sample_id", "x", "y"),
        )
        with self.assertRaisesRegex(ValueError, "dtype"):
            validate_store(self.path, profile=self.profile)

    def test_subset_out_of_bounds(self):
        item = item_data()
        item["assets"]["zarr"]["eopf4ai:utm-subset"]["sample_id"] = [0, 3]
        with self.assertRaisesRegex(ValueError, "exceeds"):
            validate_subset_bounds(
                item["assets"]["zarr"]["eopf4ai:utm-subset"], path=self.path
            )

    def test_coordinate_length_mismatch(self):
        root = zarr.open_group(str(self.path), mode="a")
        root["time"].resize((1,))
        with self.assertRaisesRegex(ValueError, "lengths differ"):
            validate_store(self.path, profile=self.profile)

    def test_rejects_non_v3_store(self):
        path = self.path.parent / "v2.zarr"
        zarr.open_group(str(path), mode="w", zarr_format=2)
        with self.assertRaisesRegex(ValueError, "must use Zarr v3"):
            validate_store(path, profile=self.profile)

    def test_rejects_inconsistent_store_metadata_and_arrays(self):
        cases = (
            ("profile", "eopf4ai:profile"),
            ("source_product_type", "eopf4ai:source_product_type"),
            ("license", "eopf4ai:license"),
            ("tile_coordinate", "sample_id coordinate is not declared"),
            ("time_group", "expected a one-dimensional sample coordinate"),
            ("time_dimensions", "one-dimensional sample coordinate"),
            ("time_dtype", "time coordinate must be datetime"),
            ("tile_dtype", "sample_id coordinate must contain strings"),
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
                    cube=self.profile,
                    sample_ids=["sample-1", "sample-2"],
                    time_axis=np.array(
                        ["2026-01-01", "2026-01-02"], dtype="datetime64[ns]"
                    ),
                )
                root = zarr.open_group(str(path), mode="a")
                if case == "profile":
                    root.attrs["eopf4ai:profile"] = "wrong"
                elif case in (
                    "source_product_type",
                    "license",
                ):
                    root.attrs[f"eopf4ai:{case}"] = "wrong"
                elif case == "tile_coordinate":
                    del root["b01"].attrs["coordinates"]
                elif case in ("time_group", "variable_group"):
                    name = "time" if case == "time_group" else "b01"
                    del root[name]
                    root.create_group(name)
                elif case in ("time_dimensions", "time_dtype", "tile_dtype"):
                    name = "sample_id" if case == "tile_dtype" else "time"
                    del root[name]
                    root.create_array(
                        name,
                        shape=(2,),
                        dtype="int32" if case.endswith("dtype") else "str",
                        dimension_names=(
                            ("x",) if case == "time_dimensions" else ("sample_id",)
                        ),
                    )
                elif case == "x_shape":
                    root["x"].resize((99,))
                elif case == "x_units":
                    root["x"].attrs["units"] = "km"
                elif case == "variable_shape":
                    root["b01"].resize((1, 100, 100))
                elif case == "variable_dimensions":
                    del root["b01"]
                    root.create_array(
                        "b01",
                        shape=(2, 100, 100),
                        dtype="int16",
                        dimension_names=("sample_id", "y", "x"),
                    )
                elif case == "conventions":
                    root["b01"].attrs["zarr_conventions"] = []
                with self.assertRaisesRegex(ValueError, message):
                    validate_store(path, profile=self.profile)
