"""Shared, small cube fixtures for the unit tests."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from eopf4ai.model import Cube
from eopf4ai.resources import load_packaged_grid_catalog, load_packaged_product_profile
from eopf4ai.store import create_cube_store

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def profile_data():
    profile = load_packaged_product_profile("sen2l1c")
    catalog = load_packaged_grid_catalog("utm-10m")
    grid = catalog["grids"]["31N"]
    grid.update(origin_x=500000, origin_y=1000, width=100, height=100)
    return {**profile, "id": "test-cube", "grid": grid}


def item_data():
    item = json.loads((EXAMPLES / "stac-item-sen2l1c-utm.json").read_text())
    item["assets"]["zarr"]["eopf4ai:utm-subset"].update(x=[0, 100], y=[0, 100])
    return item


class StoreFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "cube.zarr"
        self.profile = Cube.model_validate(profile_data())
        create_cube_store(
            self.path,
            cube=self.profile,
            sample_ids=["sample-1", "sample-2"],
            time_axis=np.array(["2026-01-01", "2026-01-02"], dtype="datetime64[ns]"),
        )
