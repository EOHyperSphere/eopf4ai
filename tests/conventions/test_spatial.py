"""Tests for the spatial convention."""

import unittest

from eopf4ai.conventions import spatial
from eopf4ai.model import Grid


class SpatialConventionTests(unittest.TestCase):
    def test_transform_and_bounds_use_pixel_corners(self):
        grid = Grid(
            zone=32,
            hemisphere="south",
            epsg=32732,
            origin_x=166020,
            origin_y=10000000,
            width=3,
            height=2,
        )
        attrs = spatial.attributes(grid)
        self.assertEqual(attrs["spatial:transform"], [10, 0, 166020, 0, -10, 10000000])
        self.assertEqual(attrs["spatial:bbox"], [166020, 9999980, 166050, 10000000])
        self.assertEqual(attrs["spatial:shape"], [2, 3])
        self.assertEqual(attrs["spatial:registration"], "pixel")
