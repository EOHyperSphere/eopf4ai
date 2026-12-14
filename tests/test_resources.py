"""Tests for packaged and user-supplied definitions."""

import json
import tempfile
import unittest
from pathlib import Path

from eopf4ai.resources import (
    load_grid_catalog,
    load_mission_profile,
    load_packaged_grid_catalog,
    load_packaged_profile,
)


class ResourceTests(unittest.TestCase):
    def test_packaged_definitions(self):
        self.assertEqual(load_mission_profile()["profile"], "sen2l1c-utm-10m")
        self.assertEqual(load_grid_catalog()["grids"]["32N"]["epsg"], 32632)

    def test_custom_json_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "definition.json"
            path.write_text(json.dumps({"custom": True}))
            self.assertEqual(load_mission_profile(path), {"custom": True})
            self.assertEqual(load_grid_catalog(path), {"custom": True})

    def test_registered_mission_selects_its_grid_catalog(self):
        profile = load_packaged_profile("sen2l1c")
        catalog = load_packaged_grid_catalog(profile["grid_catalog"])
        self.assertEqual(profile["grid_resolution_m"], 10)
        self.assertTrue(
            all(grid["resolution_m"] == 10 for grid in catalog["grids"].values())
        )
        with self.assertRaisesRegex(ValueError, "unknown grid catalog"):
            load_packaged_grid_catalog("../utm-10m")
