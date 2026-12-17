"""Reject incorrect HEALPix Zarr array metadata."""

from unittest.mock import MagicMock

import numpy as np
import pytest
import zarr

from eopf4ai.conventions.geozarr import healpix_geozarr_attributes
from eopf4ai.healpix_store import load_healpix_cube_profile
from eopf4ai.validation import validate_healpix_store


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("group", "expected an array"),
        ("shape", "expected shape"),
        ("dimensions", "incorrect dimension names"),
        ("dtype", "expected dtype"),
        ("chunks", "chunks differ"),
        ("shards", "shards differ"),
        ("fill", "fill value differs"),
        ("fill_attribute", "_FillValue differs"),
        ("units", "units differs"),
        ("description", "description differs"),
        ("conventions", "missing Zarr spatial conventions"),
        ("dggs", "dggs differs"),
        ("coordinates", "sample_id coordinate is not declared"),
        ("resampling", "resampling_method differs"),
        ("scale", "scale_factor differs"),
        ("offset", "add_offset differs"),
    ],
)
def test_rejects_malformed_healpix_variable(case, message):
    cube = load_healpix_cube_profile("sen2l1c-healpix")
    cube.variables = cube.variables[:1]
    variable = cube.variables[0]
    array = MagicMock(spec=zarr.Array)
    array.shape = (2, cube.grid.n_cells)
    array.metadata.dimension_names = variable.dimensions
    array.dtype = np.dtype(variable.encoding.dtype)
    array.chunks = cube.storage.chunks
    array.shards = cube.storage.shards
    array.fill_value = variable.encoding.fill_value
    array.attrs = {
        **healpix_geozarr_attributes(cube.grid, cube.geozarr),
        "coordinates": "sample_id",
        "_FillValue": variable.encoding.fill_value,
        "units": variable.units,
        "description": variable.description,
        "resampling_method": variable.resampling_method,
        "scale_factor": variable.encoding.scale_factor,
        "add_offset": variable.encoding.add_offset,
    }
    if case == "shape":
        array.shape = (1, cube.grid.n_cells)
    elif case == "dimensions":
        array.metadata.dimension_names = ("time", "cell_id")
    elif case == "dtype":
        array.dtype = np.dtype("int8")
    elif case == "chunks":
        array.chunks = (1, 1)
    elif case == "shards":
        array.shards = (1, 1)
    elif case == "fill":
        array.fill_value = -1
    else:
        changes = {
            "fill_attribute": ("_FillValue", -1),
            "units": ("units", "wrong"),
            "description": ("description", "wrong"),
            "conventions": ("zarr_conventions", []),
            "dggs": ("dggs", {}),
            "coordinates": ("coordinates", "time"),
            "resampling": ("resampling_method", "nearest"),
            "scale": ("scale_factor", 2),
            "offset": ("add_offset", 2),
        }
        if case in changes:
            key, value = changes[case]
            array.attrs[key] = value
    sample = MagicMock(spec=zarr.Array)
    sample.shape = (2,)
    root = {"sample_id": sample, variable.name: object() if case == "group" else array}
    with pytest.raises(ValueError, match=message):
        validate_healpix_store(root, cube)
