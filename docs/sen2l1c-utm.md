# SEN2L1C UTM cube: working draft

This is an early EOPF4AI proposal for a Sentinel-2 L1C cube, not an agreed standard or
a CPM product model. It follows the four layers in the [workshop overview](https://github.com/EOHyperSphere/eopf4ai/blob/main/attic/specification_overview/00-eopf4ai-overview.md).
The [shared profile](../eopf4ai/profiles/sen2l1c.json) and
[STAC Item](../examples/stac-item-sen2l1c.json) contain synthetic values.

## 1. Structure

A logical cube covers a WGS 84 UTM zone and hemisphere. Each `(time, y, x)` slice
represents one source EOPF Zarr tile, placed in its part of the 10 m zone grid. The
rest of the slice is unpopulated. A time index has one timestamp and one `tile_id`;
timestamps may be duplicated and a time query can select multiple slices. `tile_id`
is a string identifying the source tile. A mosaic is a separate operation. Source
timestamp semantics, identifier scope, ordering and repeat ingestion remain open.

The grid records the upper-left pixel **corner**, width and height; x increases east
and y decreases south. Cell centres are `origin_x + (column + 0.5) * 10` and
`origin_y - (row + 0.5) * 10`. Zone-wide bounds, grid origin, tile alignment and
cross-zone handling need agreement. The small example is not a full zone.

The profile uses separate arrays for the 13 spectral bands and an illustrative
classification layer. The latter's exact source name, availability, native resolution
and class definitions need confirmation; it is not asserted to be L2A SCL. The
`resampling_method` field uses the same name as the
[GeoZarr multiscales convention](https://github.com/zarr-conventions/multiscales/blob/v0.1/README.md).
This single-grid proposal does not claim to implement that convention's multiscale
layout. `resampling_method` is optional: native 10 m bands omit it; when declared,
20 m and 60 m reflectance uses `bilinear` and classification uses `nearest` if
resampling is needed. Reflectance is decoded to
`float64` for computation; classification is computed as `int8`. Tile misalignment,
mask handling and cross-zone reprojection may need additional operations.

### Shared profile and UTM grid catalog

[sen2l1c.json](../eopf4ai/profiles/sen2l1c.json) describes the common
10 m Sentinel-2 L1C bands, coordinates and storage settings.
The band descriptions include Sentinel-2A and Sentinel-2B central wavelengths
from the [Sentinel Hub L1C band reference](https://docs.sentinel-hub.com/api/latest/data/sentinel-2-l1c/#available-bands-and-data).
[utm-10m.json](../eopf4ai/grids/utm-10m.json) describes rectangular
10 m grids for all 60 WGS 84 UTM zones in both hemispheres. Select an entry
such as `32N` and combine it with the profile to make a concrete cube:

```python
from eopf4ai.model import Cube
from eopf4ai.resources import load_grid_catalog, load_mission_profile

profile = load_mission_profile()
catalog = load_grid_catalog()
cube = Cube.model_validate({
    **profile,
    "id": "s2-l1c-utm32n",
    "title": "Sentinel-2 L1C UTM zone 32N cube",
    "grid": catalog["grids"]["32N"],
})
```

Create an empty store directly from the two files and a grid identifier:

```python
import numpy as np
from eopf4ai.store import create_zarr_store

cube = create_zarr_store(
    "sen2l1c-32n.zarr",
    mission_profile="sen2l1c",
    utm_zone="32N",
    time_axis=np.array(["2026-01-01", "2026-01-02"], dtype="datetime64[ns]"),
)
```

The required mission name selects a packaged profile. That profile declares its
grid catalog and 10 m resolution, so the creator selects the requested UTM zone
and hemisphere from the appropriate catalog. The current supported mission is
`sen2l1c`. The function returns the resolved cube description and refuses to overwrite an
existing store. Supply a one-dimensional NumPy `datetime64` array or a
timezone-naive pandas `DatetimeIndex` as `time_axis`. Values represent UTC,
are stored at nanosecond precision, and may repeat for different source tiles.
Convert timezone-aware values to UTC and remove the timezone before passing
them. An empty `datetime64` array creates an empty time dimension. The tile IDs
are initially empty strings and must be filled when ingesting the matching tiles.
Data arrays use the profile's chunking, sharding, fill values and encoding
attributes. Custom codecs are not yet supported. The current model validates
the Sentinel-2 L1C profile and 10 m UTM grids; support for other missions will
require extending the model. The CLI validator consumes a complete cube
description: save `cube.model_dump_json(indent=2)` to use it with the CLI.

Each data variable declares the pilot [proj v0.1](https://github.com/zarr-conventions/proj/blob/v0.1/README.md)
and [spatial v0.1](https://github.com/zarr-conventions/spatial/blob/v0.1/README.md)
Zarr conventions. The shared profile's required `geozarr` section specifies
the convention names, versions and required data-array attributes. The current
model requires both v0.1 conventions and the listed attributes; unsupported
versions, missing fields and duplicates are rejected. The CRS code, spatial dimensions, affine transform, shape,
pixel registration and bounding box are derived from the selected grid. The
transform and bounding box describe pixel outer edges; `x` and `y` hold pixel
centres. Convention metadata is attached to each spatial data array, not the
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
resampling, units and provenance. Empty strings and `null` mark unresolved fields.
The paired `time` and `tile_id` coordinate arrays both have dimension `(time,)`.
Their identifiers, lengths and values must correspond to the data slices. Full
per-tile processing lineage, quality, calibration differences between input products,
missing data and licensing require further work.

## 3. Physical storage

The [Pydantic profile](../eopf4ai/model.py) places per-array packed `dtype`,
`scale_factor`, `add_offset` and `nodata` under `encoding`: spectral bands are `int16`
on disk; classification is `int8`. This is a profile description, not a literal
`zarr.json` object. Zarr v3 array metadata contains the actual stored data type;
scale and offset are array attributes. Decoded reflectance is
`stored_value * scale_factor + add_offset` for valid pixels. The profile uses
`scale_factor = 0.0001` and `add_offset = -0.1` for reflectance; categorical
values are not scaled. These describe the output encoding, and ingestion must
account for the source product's actual calibration. Source and output
calibration may differ; if output slices have differing calibration, per-slice encoding
or normalization must be designed. Nodata, rounding, saturation and
overflow policies remain unresolved. Packing bilinearly interpolated values into
integers entails quantisation. Specifications of chunking, sharding, codecs and fill 
policy are currently open, and will be determined pragmatically based on tests
 of compression performance and throughput.

For this prototype, a Zarr group declares root attributes `eopf4ai:profile` and
`eopf4ai:grid` matching the profile. Arrays have Zarr v3 `dimension_names`, and data
arrays declare the profile's `resampling_method` attribute when specified. The
coordinate keys (`time`, `tile_id`, `x` and `y`) and variable names identify
arrays at the Zarr root; no separate paths are needed for this layout. A real store also
needs a way to distinguish unpopulated coverage,
nodata and quality flags. The cube-level `license` describes reuse rights for the
output; provenance records its source products and processing history.

## 4. Discovery and subset access

A STAC Item represents a **small rectangular subset** of a cube. The proposed local
[EOPF4AI STAC extension schema](../eopf4ai/schemas/stac/eopf4ai-stac-item.schema.json)
requires `properties.eopf4ai:subset` with:

- `asset`: the Item asset key pointing to the Zarr group;
- `time`, `y`, `x`: zero-based `[start, stop]` index pairs, with an inclusive start
  and exclusive stop, applied in the profile's `(time, y, x)` axis order.

A client can select `array[t0:t1, y0:y1, x0:x1]` for each variable. Time indices
preserve distinct tiles even when timestamps are equal. The Item's STAC geometry,
bbox and time describe the subset, while Datacube and Projection extension fields
describe its dimensions and CRS. The synthetic example uses one time slice and a
100 × 100 spatial window. The item granularity, non-contiguous selections, exact
geometry/time derivation, store versioning and stable array references need agreement.
The draft schema URI under `example.org` is a placeholder identifier, **not a
published endpoint**. The validator uses the local schema and never fetches that URI.

The [EOPF STAC extension](https://github.com/CS-SI/eopf-stac-extension) defines fields
such as datatake, datastrip, instrument and origin time. They can describe individual
source acquisitions but do not describe the index selection or the provenance of a
multi-tile cube. It is not limited by its schema to SAFE conversion, but we have no
reason to require it for every EOPF4AI subset. We will reuse it for source-specific metadata
if appropriate; the draft example does not declare it. Datacube and Projection are
retained as independent standard extensions.

## Validation and environment

The Pixi configuration and lock file define the Python environment. From the root:

```sh
pixi install
pixi run test
pixi run example
```

The example creates a synthetic Zarr store in a temporary directory in the repository,
validates the store and STAC Item, prints an xarray view, then removes the directory,
including if validation fails. The view shows stored integer values because the example
does not specify scale and offset. For your own data, the validator has two main operations:

```sh
pixi run validate zarr /path/to/cube.zarr --profile /path/to/cube-profile.json
pixi run validate stac examples/stac-item-sen2l1c.json --store /path/to/cube.zarr --profile /path/to/cube-profile.json
```

1. `stac` checks STAC core plus the local EOPF4AI schema, verifies that the asset key
   exists and that every interval has positive length. Add `--extensions` to also
   validate the other declared STAC extensions; fetching their published schemas and
   references requires network access. With `--store` and `--profile`, it additionally
   validates the supplied local store and checks the index bounds. The user must ensure
   the supplied store is the asset referenced by the Item; the tool does not verify
   the URL or compare geometry/time with the selected data.
2. `zarr` opens a local Zarr v3 group and checks the profile/grid attributes, array
   paths, dimensions, shapes, storage dtypes, resampling methods, coordinate lengths
   and logical coordinate dtypes. It checks scale and offset when specified in the
   profile. It does not read all coordinate/pixel values or prove correct coverage,
   scaling, interpolation, source lineage, encoding, codecs, chunk/shard performance,
   or scientific validity. It cannot certify unresolved profile fields.

The Zarr command first validates the **profile description** with the Pydantic model.
The profile groups structure, metadata and array encoding; the STAC extension has its
own independent schema. Further modular contracts should follow agreed reusable needs.

[CPM's validation documentation](https://cpm.pages.eopf.copernicus.eu/eopf-cpm/3.0.0/v3/validation_migration.html)
separates structure, metadata and model checks. This prototype follows that division
in spirit.
