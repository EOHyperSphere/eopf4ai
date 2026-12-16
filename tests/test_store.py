"""Tests for creating stores from mission profiles and grids."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import xarray as xr
import zarr

from eopf4ai.model import Cube
from eopf4ai.resources import load_packaged_grid_catalog, load_packaged_profile
from eopf4ai.store import create_cube_store, create_zarr_store
from eopf4ai.validation import validate_store


class CreateStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.path = self.directory / "cube.zarr"
        self.time_axis = np.array([], dtype="datetime64[ns]")
        self.catalog = load_packaged_grid_catalog("utm-10m")
        self.catalog["grids"]["32N"].update(width=3, height=2)
        patcher = patch(
            "eopf4ai.store.load_packaged_grid_catalog", return_value=self.catalog
        )
        self.catalog_loader = patcher.start()
        self.addCleanup(patcher.stop)

    def test_create_empty_store_from_json(self):
        cube = create_zarr_store(self.path, "sen2l1c", "32N", time_axis=self.time_axis)
        validate_store(self.path, cube)
        root = zarr.open_group(self.path, mode="r")
        self.assertEqual(root["b02"].shape, (0, 2, 3))
        self.assertEqual(root["time"].shape, (0,))
        self.assertEqual(root["x"][:].tolist(), [166025, 166035, 166045])
        self.assertEqual(root["y"][:].tolist(), [9329005, 9328995])
        self.assertEqual(root["b02"].attrs["scale_factor"], 0.0001)
        self.assertEqual(root["b02"].attrs["add_offset"], -0.1)
        self.assertEqual(root["b02"].attrs["units"], "1")
        self.assertIn("Blue", root["b02"].attrs["description"])
        for variable in cube.variables:
            self.assertEqual(root[variable.name].fill_value, 0)
            self.assertEqual(root[variable.name].attrs["_FillValue"], 0)
            conventions = root[variable.name].attrs["zarr_conventions"]
            self.assertEqual(
                {entry["name"] for entry in conventions}, {"proj", "spatial"}
            )
            for name in cube.geozarr.required_attributes:
                self.assertIn(name, root[variable.name].attrs)
        attrs = root["b02"].attrs
        self.assertEqual(attrs["proj:code"], "EPSG:32632")
        self.assertEqual(attrs["spatial:dimensions"], ["y", "x"])
        self.assertEqual(attrs["spatial:transform"], [10, 0, 166020, 0, -10, 9329010])
        self.assertEqual(attrs["spatial:bbox"], [166020, 9328990, 166050, 9329010])
        self.assertEqual(attrs["spatial:shape"], [2, 3])
        self.assertEqual(attrs["spatial:registration"], "pixel")
        self.assertNotIn("spatial:dimensions", root["time"].attrs)
        self.assertEqual(list((self.path / "b02").rglob("c/*")), [])
        with self.assertRaises(FileExistsError):
            create_zarr_store(self.path, "sen2l1c", "32N", time_axis=self.time_axis)

    def test_packaged_resources_select_requested_grid(self):
        with patch("eopf4ai.store.create_cube_store") as create:
            cube = create_zarr_store(
                self.path,
                mission_profile="sen2l1c",
                utm_zone="31S",
                time_axis=self.time_axis,
            )
        self.assertEqual(cube.grid.epsg, 32731)
        self.catalog_loader.assert_called_once_with("utm-10m")
        create.assert_called_once_with(self.path, cube, time_axis=self.time_axis)

    def test_datetime_axis_and_duplicate_timestamps(self):
        timestamps = pd.DatetimeIndex(["2026-01-01T10:00:00", "2026-01-01T10:00:00"])
        cube = create_zarr_store(self.path, "sen2l1c", "32N", time_axis=timestamps)
        validate_store(self.path, cube)
        root = zarr.open_group(self.path, mode="r")
        np.testing.assert_array_equal(root["time"][:], timestamps.to_numpy())
        self.assertEqual(root["tile_id"][:].tolist(), ["", ""])
        with xr.open_zarr(self.path, consolidated=False, chunks=None) as ds:
            np.testing.assert_array_equal(ds.time.values, timestamps.to_numpy())
            self.assertIn("tile_id", ds.coords)
            self.assertEqual(ds.tile_id.dims, ("time",))
            self.assertEqual(ds.tile_id.values.tolist(), ["", ""])
        writable = zarr.open_group(self.path, mode="r+")
        writable["tile_id"][0] = "32TMT"
        with xr.open_zarr(self.path, consolidated=False, chunks=None) as ds:
            self.assertEqual(ds.tile_id.values.tolist(), ["32TMT", ""])
        validate_store(self.path, cube)
        self.assertEqual(root["b02"].shape, (2, 2, 3))

    def test_inconsistent_spatial_metadata_is_rejected(self):
        cube = create_zarr_store(self.path, "sen2l1c", "32N", time_axis=self.time_axis)
        root = zarr.open_group(self.path, mode="r+")
        root["b02"].attrs["spatial:transform"] = [10, 0, 0, 0, -10, 0]
        with self.assertRaisesRegex(ValueError, "spatial:transform"):
            validate_store(self.path, cube)

    def test_invalid_inputs_leave_no_store(self):
        with self.assertRaises(TypeError):
            create_zarr_store(self.path)
        for mission in ("", "sen2l2c", "../sen2l1c", None):
            with self.subTest(mission=mission):
                with self.assertRaisesRegex(ValueError, "unknown mission profile"):
                    create_zarr_store(
                        self.path, mission, "32N", time_axis=self.time_axis
                    )
        for zone in ("99N", "32", "", None):
            with self.subTest(zone=zone):
                with self.assertRaisesRegex(ValueError, "UTM zone.*not found"):
                    create_zarr_store(
                        self.path, "sen2l1c", zone, time_axis=self.time_axis
                    )
        invalid_axes = (
            ["2026-01-01"],
            np.array(["NaT"], dtype="datetime64[ns]"),
            np.datetime64("2026-01-01"),
            np.array([["2026-01-01"]], dtype="datetime64[D]"),
            np.array(["3000-01-01"], dtype="datetime64[D]"),
            pd.DatetimeIndex(["2026-01-01"], tz="Europe/Berlin"),
        )
        for axis in invalid_axes:
            with self.subTest(axis=axis):
                with self.assertRaises(ValueError):
                    create_zarr_store(self.path, "sen2l1c", "32N", time_axis=axis)
        self.assertFalse(self.path.exists())

    def test_custom_codecs_are_rejected_before_store_creation(self):
        profile = load_packaged_profile("sen2l1c")
        profile["storage"]["codecs"] = [{"name": "zstd", "configuration": {"level": 3}}]
        cube = Cube.model_validate(
            {**profile, "id": "test", "grid": self.catalog["grids"]["32N"]}
        )
        with self.assertRaisesRegex(ValueError, "custom codecs are not supported"):
            create_cube_store(self.path, cube, time_axis=self.time_axis)
        self.assertFalse(self.path.exists())
