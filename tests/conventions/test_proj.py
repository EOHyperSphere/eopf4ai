"""Tests for the projection convention."""

import unittest

from eopf4ai.conventions import proj
from eopf4ai.model import Grid


class ProjectionConventionTests(unittest.TestCase):
    def test_crs_uses_the_grid_epsg_code(self):
        grid = Grid(
            zone=32,
            hemisphere="south",
            epsg=32732,
            origin_x=166020,
            origin_y=10000000,
            width=3,
            height=2,
        )
        self.assertEqual(proj.attributes(grid), {"proj:code": "EPSG:32732"})
