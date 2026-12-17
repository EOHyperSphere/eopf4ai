"""Tests for packaged definitions."""

import unittest

from eopf4ai.resources import load_packaged_grid_catalog, load_packaged_product_profile


class ResourceTests(unittest.TestCase):
    def test_packaged_definitions(self):
        self.assertEqual(
            load_packaged_product_profile("sen2l1c")["profile"], "sen2l1c-utm-10m"
        )
        self.assertEqual(
            load_packaged_grid_catalog("utm-10m")["grids"]["32N"]["epsg"], 32632
        )

    def test_sentinel2_l1c_contains_thirteen_spectral_bands(self):
        profile = load_packaged_product_profile("sen2l1c")
        self.assertEqual(
            {variable["name"] for variable in profile["variables"]},
            {
                "b01",
                "b02",
                "b03",
                "b04",
                "b05",
                "b06",
                "b07",
                "b08",
                "b8a",
                "b09",
                "b10",
                "b11",
                "b12",
            },
        )
        self.assertTrue(all(v["kind"] == "reflectance" for v in profile["variables"]))
        self.assertTrue(
            all(v["encoding"]["fill_value"] == 0 for v in profile["variables"])
        )

    def test_unknown_profile_is_rejected(self):
        for name in ("unknown", "../sen2l1c", None):
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, "unknown product profile"):
                    load_packaged_product_profile(name)

    def test_registered_mission_selects_its_grid_catalog(self):
        profile = load_packaged_product_profile("sen2l1c")
        catalog = load_packaged_grid_catalog(profile["grid_catalog"])
        self.assertEqual(profile["grid_resolution_m"], 10)
        self.assertTrue(
            all(grid["resolution_m"] == 10 for grid in catalog["grids"].values())
        )
        with self.assertRaisesRegex(ValueError, "unknown grid catalog"):
            load_packaged_grid_catalog("../utm-10m")
