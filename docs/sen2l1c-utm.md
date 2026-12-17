# Forge example: Sentinel-2 L1C UTM cube

The [Forge notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_utm32n.ipynb)
creates and inspects a Sentinel-2 L1C cube on the UTM 32N grid. It uses the
shared product and grid definitions; see the [Sentinel-2 L1C UTM profile](sen2l1c-profile.md)
for the cube structure, metadata, encoding and discovery model.

## Run the notebook

Follow [Getting started](getting-started.md), then run the notebook from the
`examples` directory. It creates `data/sen2l1c_utm32n.zarr` and refuses to
overwrite an existing path. The imagery arrays are empty: no Sentinel-2 data
is ingested.

The notebook opens the store with xarray, inspects the resolved cube and
validates the store. It also opens and validates the synthetic
[STAC Item](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/stac-item-sen2l1c-utm.json),
whose asset selects a small subset of the cube. Fetching the Item's declared
extension schemas may require network access. The [validation guide](validation.md)
explains the checks and their limits.
