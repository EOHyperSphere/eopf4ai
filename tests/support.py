"""Shared, small cube fixtures for the unit tests."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from eopf4ai.model import Cube
from eopf4ai.resources import load_grid_catalog, load_mission_profile
from eopf4ai.store import create_cube_store

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def profile_data():
    profile = load_mission_profile()
    catalog = load_grid_catalog()
    grid = catalog["grids"]["31N"]
    grid.update(origin_x=500000, origin_y=1000, width=100, height=100)
    return {**profile, "id": "test-cube", "grid": grid}


def item_data():
    item = json.loads((EXAMPLES / "stac-item-sen2l1c.json").read_text())
    item["properties"]["eopf4ai:subset"].update(x=[0, 100], y=[0, 100])
    return item


class StoreFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "cube.zarr"
        self.profile = Cube.model_validate(profile_data())
        create_cube_store(
            self.path,
            self.profile,
            time_axis=np.array(["2026-01-01", "2026-01-02"], dtype="datetime64[ns]"),
        )
