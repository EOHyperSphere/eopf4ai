# Forge example: Sentinel-2 L1C HEALPix cube

The [HEALPix notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_healpix.ipynb)
creates a global level 19 cube with two sample IDs and acquisition times.
It opens the cube with xarray and checks the [HEALPix profile](sen2l1c-healpix.md).

## Run the notebook

Follow [Getting started](getting-started.md) and run the notebook from
`examples/`. It creates `data/sen2l1c_healpix.zarr` at a new path.
The band arrays contain no imagery. Keep them lazy and select a small
number of cells before reading values.

## Find a cell ID

The notebook uses position 42 in the blue band. The band attributes
define the [mapping from array positions to ZUNIQ IDs](sen2l1c-healpix.md#cell-ids).
Run this after opening the dataset as `ds`.

```python
attrs = ds["b02"].attrs
position = 42
start = attrs["eopf4ai:cell_id_start"]
step = attrs["eopf4ai:cell_id_step"]
print(start + position * step)  # 89128960
cell = ds["b02"].isel(sample_id=0, cell_id=position)
```

The calculated ID identifies the cell on the grid. The `isel` call takes
its array position, `42`.

The final [STAC check](validation.md#stac-items) uses a separate illustrative
Item. It may fetch published schemas online. It does not check the cell
ranges against the notebook's store.
