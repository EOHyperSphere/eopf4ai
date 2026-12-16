"""Tests for composing GeoZarr conventions."""

import unittest

from eopf4ai.conventions.geozarr import geozarr_attributes
from eopf4ai.model import Cube
from tests.support import profile_data


class GeoZarrConventionTests(unittest.TestCase):
    def test_profile_controls_convention_and_attribute_order(self):
        data = profile_data()
        data["geozarr"]["conventions"].reverse()
        cube = Cube.model_validate(data)
        attributes = geozarr_attributes(cube.grid, cube.geozarr)
        self.assertEqual(
            [entry["name"] for entry in attributes["zarr_conventions"]],
            ["spatial", "proj"],
        )
        self.assertEqual(attributes["proj:code"], "EPSG:32631")
        self.assertEqual(attributes["spatial:transform"], [10, 0, 500000, 0, -10, 1000])
        self.assertEqual(
            set(attributes) - {"zarr_conventions"},
            set(cube.geozarr.required_attributes),
        )
