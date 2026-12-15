"""Tests for packaged definitions."""

import unittest

from eopf4ai.resources import load_packaged_grid_catalog, load_packaged_profile


class ResourceTests(unittest.TestCase):
    def test_packaged_definitions(self):
        self.assertEqual(load_packaged_profile("sen2l1c")["profile"], "sen2l1c-utm-10m")
        self.assertEqual(
            load_packaged_grid_catalog("utm-10m")["grids"]["32N"]["epsg"], 32632
        )

    def test_unknown_profile_is_rejected(self):
        for name in ("unknown", "../sen2l1c", None):
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, "unknown mission profile"):
                    load_packaged_profile(name)

    def test_registered_mission_selects_its_grid_catalog(self):
        profile = load_packaged_profile("sen2l1c")
        catalog = load_packaged_grid_catalog(profile["grid_catalog"])
        self.assertEqual(profile["grid_resolution_m"], 10)
        self.assertTrue(
            all(grid["resolution_m"] == 10 for grid in catalog["grids"].values())
        )
        with self.assertRaisesRegex(ValueError, "unknown grid catalog"):
            load_packaged_grid_catalog("../utm-10m")
