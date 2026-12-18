# Sentinel-2 L1C HEALPix profile

The draft HEALPix profile describes Sentinel-2 L1C data on a global discrete
grid. It uses the same sample and optional Bench label structure as the
[UTM profile](sen2l1c-profile.md). The implementation creates empty stores;
ingestion, conversion from UTM, resampling, and source lineage are not yet
implemented.

## Structure and grid

The packaged [product profile](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/products/sen2l1c-healpix.json)
selects the level 19 entry in the [HEALPix grid catalog](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/grids/healpix.json).
Level 19 is fixed for this Sentinel-2 L1C profile and has approximately 12 m
cell size and 3,298,534,883,328 cells globally. The catalog also contains a
level 20 definition, but this product profile and its creator do not select it.

Each of the 13 band arrays has dimensions `(sample_id, cell_id)`. The required
`sample_id(sample_id)` coordinate contains unique, nonempty strings. Optional
`time(sample_id)` contains acquisition timestamps; duplicate times and `NaT`
are allowed. Optional `split(sample_id)` and `class(sample_id)` arrays describe
Bench splits and single-label classification. Sample IDs identify cube slices;
a slice can cover a subset of the global grid, with other cells at the fill
value.

The `cell_id` dimension covers the complete level 19 grid in nested order.
There is no physical `cell_id` coordinate array. Each band instead has a
`dggs` object declaring HEALPix, level 19, ZUNIQ indexing and the WGS 84
ellipsoid. The `eopf4ai:cell_id_start` and `eopf4ai:cell_id_step` attributes
specify the mapping from zero-based array position to ZUNIQ ID:

```python
zuniq_id = cell_id_start + position * cell_id_step
```

At level 19 the start is 1,048,576 and the step is 2,097,152. Conversely,
subtract the start and divide by the step to recover an array position; the
result must be an integer in `[0, 3_298_534_883_328)`. These two mapping
attributes are EOPF4AI metadata, not a materialized xarray coordinate. Use
positional indexing, such as `ds.b02.isel(sample_id=0, cell_id=position)`,
after calculating a valid position. Generic readers do not automatically
resolve ZUNIQ IDs using these attributes.

Each band declares the pilot [DGGS Zarr convention](https://github.com/zarr-conventions/dggs/blob/v1/README.md).
`eopf4ai:bbox` records the global longitude/latitude extent
`[-180, -90, 180, 90]`; it is not the footprint of an individual sample.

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

`time_axis` may be omitted. When supplied it must have one timezone-naive
`datetime64` value per sample; timestamps represent UTC. An empty sample list
is allowed. The creator refuses to overwrite an existing store. Pass `labels`,
`classes`, and/or `splits` to include classification and split data as in the
[Bench example](sen2l1c_utm_classification.md). `classes` names the supplied
integer label codes; label and split values must align with the sample IDs.

Run the [HEALPix notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_healpix.ipynb)
from the `examples` directory for a complete example. The global band arrays
are very large: open them lazily and select a small region before reading data.

## Storage and validation

The store uses Zarr v3, with separate `uint16` arrays for the 13 bands. For valid
reflectance values, the profile specifies `stored_value * 0.0001 - 0.1`; the
packed fill value is `0`. The profile declares chunks of `(4, 65536)` and shards
of `(4, 67108864)`. This is a draft layout; custom codecs, source conversion and
storage performance remain open. No source pixels are written by the creator.

From the repository root, validate a HEALPix store with:

```sh
pixi run validate zarr /path/to/cube.zarr --product-profile sen2l1c-healpix --healpix
```

Validation checks the required sample coordinate, optional sample metadata,
band arrays, encoding, storage layout, DGGS metadata and implicit cell-ID
mapping. It does not inspect all image values or establish scientific validity.
See [Validation](validation.md) for the shared checks and their limits.

## STAC subset

The draft [HEALPix Item](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/stac-item-sen2l1c-healpix.json)
uses `eopf4ai:healpix-subset` on a Zarr asset. `sample_id` is a half-open
`[start, stop]` array-position range; `cell_id` is a flat list of half-open
cell-ID start/stop pairs. The optional `indexing_scheme` and `refinement_level`
fields describe those IDs. This Item is illustrative and does not reference
the store created by the notebook.

```sh
pixi run validate stac examples/stac-item-sen2l1c-healpix.json --healpix
```

The validator checks the local draft subset schema, range ordering, STAC core
and declared extensions. Published schemas require network access. HEALPix
subset ranges are **not** checked against the referenced store, its cell-ID
mapping, or its geographic footprint.
