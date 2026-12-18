# Sentinel-2 L1C HEALPix profile

The draft HEALPix profile describes Sentinel-2 L1C data on a global discrete
grid. It uses the same sample and optional Bench label structure as the
[UTM profile](sen2l1c-profile.md). The store creator sets up the arrays and metadata.
It does not ingest imagery, convert UTM data or resample observations.

## Structure and grid

The packaged [product profile](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/products/sen2l1c-healpix.json)
selects the level 19 entry in the [HEALPix grid catalog](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/grids/healpix.json).
Level 19 has 3,298,534,883,328 cells globally, each about 12 m across.
The catalog also defines level 20. The current Sentinel-2 L1C profile
uses only level 19.

Each of the 13 band arrays has dimensions `(sample_id, cell_id)`. The required
`sample_id(sample_id)` coordinate contains unique, nonempty strings. Optional
`time(sample_id)` contains acquisition timestamps. Times may repeat or be
unknown (`NaT`). Optional `split(sample_id)` and `class(sample_id)` arrays describe
Bench splits and single-label classification. Sample IDs identify cube slices.
A slice can cover a subset of the global grid, with other cells at the fill
value.

## Cell IDs

Each band stores the global grid along a single `cell_id` dimension in
nested order. An **array position** counts cells from zero. A **ZUNIQ ID**
identifies a cell and its refinement level. For example, position 42
corresponds to ZUNIQ ID 89,128,960 at level 19.

![Positions 41, 42 and 43 map to ZUNIQ IDs 87,031,808, 89,128,960 and 91,226,112 at level 19.](images/healpix-cell-ids.svg)

The store avoids writing trillions of IDs to a coordinate array. Instead,
each band records a starting ID (`eopf4ai:cell_id_start`) and a step
(`eopf4ai:cell_id_step`). The mapping is linear at a fixed level.

```python
position = 42
cell_id_start = 1_048_576
cell_id_step = 2_097_152
zuniq_id = cell_id_start + position * cell_id_step
```

To reverse the mapping, subtract the start and divide by the step. The
result must be an integer in `[0, 3_298_534_883_328)`. The
[notebook example](sen2l1c-healpix-example.md#find-a-cell-id) reads the
attributes from the band and uses the position with xarray's `isel`.

Each band's `dggs` metadata identifies the HEALPix grid, refinement level,
ZUNIQ indexing scheme and WGS 84 ellipsoid under the pilot
[DGGS Zarr convention](https://github.com/zarr-conventions/dggs/blob/v1/README.md).
`eopf4ai:bbox` records the global longitude/latitude extent
`[-180, -90, 180, 90]`. Individual samples may cover only part of that extent.

## Create a store

```python
import numpy as np
from eopf4ai.healpix_store import create_healpix_zarr_store
from eopf4ai.validation import validate_store

cube = create_healpix_zarr_store(
    "sen2l1c-healpix.zarr",
    product_profile="sen2l1c-healpix",
    sample_ids=["sample-001", "sample-002"],
    time_axis=np.array(["2026-01-01", "2026-01-02"], dtype="datetime64[ns]"),
)
validate_store("sen2l1c-healpix.zarr", profile=cube)
```

`time_axis` is optional. If supplied, it must contain one timezone-naive
`datetime64` value per sample in UTC. An empty sample list is allowed.
The creator refuses to overwrite an existing store.

The [Bench example](sen2l1c_utm_classification.md) shows how to supply
`labels` and `splits` in sample order. The optional `classes` list names
the integer codes and requires `labels`.

Run the [HEALPix notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_healpix.ipynb)
from the `examples` directory for a complete example. The global band arrays
are very large. Open them lazily and select a small region before reading data.

## Storage and validation

The store uses Zarr v3, with separate `uint16` arrays for the 13 bands. For valid
reflectance values, the profile specifies `stored_value * 0.0001 - 0.1`. Mask packed
`0` before decoding. The profile declares chunks of `(4, 65536)` and shards
of `(4, 67108864)`. The current writer does not support custom codecs.

From the repository root, validate the store created above.

```sh
pixi run validate zarr sen2l1c-healpix.zarr --product-profile sen2l1c-healpix --healpix
```

Validation checks the required sample coordinate, optional sample metadata,
band arrays, encoding, storage layout, DGGS metadata and implicit cell-ID
mapping. It does not inspect all image values or establish scientific validity.
See [Validation](validation.md) for the shared checks and their limits.

## STAC subset

The draft [HEALPix Item](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/stac-item-sen2l1c-healpix.json)
uses `eopf4ai:healpix-subset` on a Zarr asset. `sample_id` is a half-open
`[start, stop]` array-position range. The `cell_id` field is a flat list of half-open
cell-ID start/stop pairs. The optional `indexing_scheme` and `refinement_level`
fields describe those IDs. This Item is illustrative and does not reference
the store created by the notebook.

```sh
pixi run validate stac examples/stac-item-sen2l1c-healpix.json --healpix
```

The validator checks the local draft subset schema, range ordering, STAC core
and declared extensions. Published schemas require network access. HEALPix
subset ranges are **not** checked against the referenced store, its cell-ID
mapping or its geographic footprint.
