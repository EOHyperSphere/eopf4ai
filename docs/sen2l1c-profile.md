# Sentinel-2 L1C UTM profile

The Sentinel-2 L1C product profile and the UTM 10 m grid catalog describe a
shared cube for Forge and Bench. This page documents the current structure,
metadata, storage and discovery rules. See [Modular profiles](profiles.md) for
how definitions combine and [Validation](validation.md) for supported checks.

## 1. Structure

A logical cube covers a WGS 84 UTM zone and hemisphere. Each `(sample_id, x, y)`
slice contains one source observation placed in the zone's 10 m grid; the rest
of the slice is unpopulated. `sample_id(sample_id)` is required and unique within
the cube. An optional `time(sample_id)` records acquisition times and may contain
missing values; duplicate timestamps are allowed. An optional `split(sample_id)`
and classification `class(sample_id)` support Bench datasets. Sample IDs can link
to Forge records when their provenance establishes that relationship. A mosaic
is a separate operation. Identifier namespaces and repeat ingestion remain open.

The grid records the upper-left pixel **corner**, width and height; x increases east
and y decreases south. Cell centres are `origin_x + (column + 0.5) * 10` and
`origin_y - (row + 0.5) * 10`. Zone-wide bounds, grid origin, tile alignment and
cross-zone handling need agreement. Grid alignment and coverage need to be verified for each source.

The profile uses separate arrays for the 13 spectral bands. The
`resampling_method` field uses the same name as the
[GeoZarr multiscales convention](https://github.com/zarr-conventions/multiscales/blob/v0.1/README.md).
This single-grid proposal does not claim to implement that convention's multiscale
layout. `resampling_method` is optional: native 10 m bands omit it; when declared,
20 m and 60 m reflectance uses `bilinear` if resampling is needed. Reflectance is
decoded to `float64` for computation. Tile misalignment, mask handling and
cross-zone reprojection may need additional operations.

### Shared profile and UTM grid catalog

[sen2l1c.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/products/sen2l1c.json) describes the common
10 m Sentinel-2 L1C bands, coordinates and storage settings.
The band descriptions include Sentinel-2A and Sentinel-2B central wavelengths
from the [Sentinel Hub L1C band reference](https://docs.sentinel-hub.com/api/latest/data/sentinel-2-l1c/#available-bands-and-data).
[utm-10m.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/grids/utm-10m.json) describes rectangular
10 m grids for all 60 WGS 84 UTM zones in both hemispheres. Select an entry
such as `32N` and combine it with the profile to make a concrete cube:

```python
from eopf4ai.store import load_cube_profile

cube = load_cube_profile("sen2l1c", "32N")
```

Create an empty store directly from the two files and a grid identifier:

```python
import numpy as np
from eopf4ai.store import create_zarr_store

cube = create_zarr_store(
    "sen2l1c-32n.zarr",
    product_profile="sen2l1c",
    utm_zone="32N",
    sample_ids=["sample-001", "sample-002"],
    time_axis=np.array(["2026-01-01", "2026-01-02"], dtype="datetime64[ns]"),
)
```

The required product name selects a packaged profile. That profile declares its
grid catalog and 10 m resolution, so the creator selects the requested UTM zone
and hemisphere from the appropriate catalog. The current supported product is
`sen2l1c`. Supply unique nonempty `sample_ids`; optionally supply one timestamp
per sample as a NumPy `datetime64` array or timezone-naive pandas `DatetimeIndex`.
Timestamps represent UTC; `NaT` indicates an unknown timestamp. An empty ID
list creates an empty sample dimension. The creator can also write optional
split and classification arrays, described in the [Bench guide](sen2l1c_utm_classification.md).
Data arrays use the profile's chunking, sharding, fill values and encoding.
The selection coordinates `x`, `y` and `sample_id` are each stored in a single
chunk. Chunking is a storage property: a reader may still open an array lazily.
For example, with xarray, load these coordinates explicitly before selection:

```python
ds = ds.assign_coords({name: ds[name].compute() for name in ("x", "y", "sample_id")})
```

`sample_id` is a dimension coordinate, so xarray can index it directly with
`ds.sel(sample_id="sample-001")`.
Custom codecs are not yet supported. The creator refuses to overwrite a store.

Each data variable declares the pilot [proj v0.1](https://github.com/zarr-conventions/proj/blob/v0.1/README.md)
and [spatial v0.1](https://github.com/zarr-conventions/spatial/blob/v0.1/README.md)
Zarr conventions. The shared profile's required `geozarr` section specifies
the convention names, versions and required data-array attributes. The current
model requires both v0.1 conventions and the listed attributes; unsupported
versions, missing fields and duplicates are rejected. The CRS code, spatial dimensions, affine transform, shape,
pixel registration and bounding box are derived from the selected grid. The
transform and bounding box describe pixel outer edges; `x` and `y` hold pixel
centres. `spatial:dimensions` remains `["y", "x"]` and `spatial:shape` remains
`[height, width]` as required by the spatial convention, independently of array
axis order. Convention metadata is attached to each spatial data array, not the
one-dimensional coordinate arrays. This implements these two pilot conventions;
it does not assert conformance with every GeoZarr convention or reader.

The catalog bounds enclose the standard six-degree geographic areas of use,
from the equator to 84°N or 80°S, projected into each zone and rounded outward
to 10 m. Rectangles extend beyond the geographic zone and can overlap; they
are not masks. Norway and Svalbard MGRS exceptions are not included yet; we
will address them later. Tile data outside a rectangle is cut off. These bounds
do not guarantee coverage of all pixels in Sentinel-2 tile footprints.

Polar UPS grids will be added later for other missions; they are not needed for
the Sentinel-2 baseline coverage, which extends from 56°S to 84°N. See the
[ESA Sentinel-2 data products and access sheet](https://sentinels.copernicus.eu/documents/247904/1848117/Sentinel-2_Data_Products_and_Access).

Grid origins denote upper-left pixel corners. Each grid's origin and resolution
define its pixel edges. For a future grid at an integer multiple of 10 m, choose
an origin offset by whole 10 m cells from the existing origin to align its
pixel edges; its dimensions and outer bounds may differ. The 10 m `x` and `y`
cell centres are stored as `float32`; all their
integer-metre values are exactly representable. Future grids with finer or
fractional-metre coordinates need a separate precision assessment.

## 2. Metadata and provenance

The profile records grid, coordinates, variables and their source resolution,
resampling, units and provenance. The required `sample_id` and optional `time`
and `split` coordinates use dimension `(sample_id,)` and align with data slices.
Full per-source processing lineage, quality, calibration differences, missing
data and licensing require further work.

## 3. Physical storage

The [Pydantic profile](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/model.py) places per-array packed `dtype`,
`scale_factor`, `add_offset` and `fill_value` under `encoding`: spectral bands are `uint16`
on disk. This is a profile description, not a literal
`zarr.json` object. Zarr v3 array metadata contains the actual stored data type;
scale and offset are array attributes. Decoded reflectance is
`stored_value * scale_factor + add_offset` for valid pixels. The profile uses
`scale_factor = 0.0001`, `add_offset = -0.1` and a packed nodata/fill value of
`0` for reflectance, also declared as the `_FillValue` array attribute. These describe
the output encoding, and ingestion must
account for the source product's actual calibration. Source and output
calibration may differ; if output slices have differing calibration, per-slice encoding
or normalization must be designed. Rounding, saturation and
overflow policies remain unresolved. Packing bilinearly interpolated values into
integers entails quantisation. The current profile specifies chunk and shard shapes and nodata fill values.
Codec selection and performance tuning remain open.

For this prototype, a Zarr group declares root attributes `eopf4ai:profile`,
`eopf4ai:source_product_type`, `eopf4ai:processing_software`,
`eopf4ai:processing_version` and `eopf4ai:license`. Arrays have Zarr v3 `dimension_names`, and data
arrays declare the profile's `resampling_method` attribute when specified. The
coordinate keys (`sample_id`, `time`, `split`, `x` and `y`) and variable names identify
arrays at the Zarr root; no separate paths are needed for this layout. A real store also
needs a way to distinguish unpopulated coverage,
nodata and quality flags. The cube-level `license` describes reuse rights for the
output; the root provenance attributes record the source product type and processing
software and version.
An empty processing software or version in the profile is unresolved; stores
may supply their actual values. See [Validation](validation.md#zarr-stores) for
the corresponding checks.

## 4. Discovery and subset access

A STAC Item represents a **small rectangular subset** of a cube. The proposed local
[EOPF4AI STAC extension schema](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/stac_schemas/eopf4ai-utm-stac-item.json)
requires `eopf4ai:utm-subset` on at least one asset, containing:

- `sample_id`, `x`, `y`: zero-based `[start, stop]` index pairs, with an inclusive start
  and exclusive stop, applied in the profile's `(sample_id, x, y)` axis order.

The subset ranges refer to the Zarr group identified by that asset’s `href`. A client
can select `array[s0:s1, x0:x1, y0:y1]` for each variable. Sample indices preserve distinct observations even when timestamps are equal or absent. The Item's STAC geometry,
bbox and time describe the subset, while Datacube and Projection extension fields
describe its dimensions and CRS. The synthetic STAC example uses one sample and a 100 × 100 spatial window. The item granularity, non-contiguous selections, exact
geometry/time derivation, store versioning and stable array references need agreement.
The draft EOPF4AI schema is checked locally and is not declared as a STAC extension
until a schema is published at a stable URL. PySTAC alone does not validate the draft
subset property.

The draft [HEALPix example](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/stac-item-sen2l1c-healpix.json)
uses `eopf4ai:healpix-subset` on an asset. Its `sample_id` range and consecutive
`cell_id` start/stop pairs are half-open. The [HEALPix schema](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/stac_schemas/eopf4ai-healpix-stac-item.json)
is validated locally; checking the ranges against a HEALPix store is not yet supported.

The [EOPF STAC extension](https://github.com/CS-SI/eopf-stac-extension) defines fields
such as datatake, datastrip, instrument and origin time. They can describe individual
source acquisitions but do not describe the index selection or the provenance of a
multi-tile cube. It is not limited by its schema to SAFE conversion, but we have no
reason to require it for every EOPF4AI subset. We will reuse it for source-specific metadata
if appropriate; the draft example does not declare it. Datacube and Projection are
retained as independent standard extensions.

