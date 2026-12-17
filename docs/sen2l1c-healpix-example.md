# Example: Sentinel-2 L1C HEALPix cube

The [HEALPix notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_healpix.ipynb)
creates and validates a Sentinel-2 L1C cube on the global level 19 HEALPix grid.
Run it from the `examples` directory after following [Getting started](getting-started.md).
The output path must not already exist.

The notebook creates two sample IDs with optional acquisition times, opens the
store with xarray, and calculates a ZUNIQ cell ID from an array position. The
band arrays are empty: the example does not ingest imagery or convert UTM data.
Open them lazily and select a small region before reading data.

It then validates the store against the HEALPix profile and validates a separate
illustrative STAC Item. STAC validation fetches published schemas online;
HEALPix subset bounds are not checked against the store. See the
[HEALPix profile](sen2l1c-healpix.md) for the grid, sample coordinates, ID
mapping and storage details, and [Validation](validation.md) for the checks.
