# SEN2L1C UTM cube: working draft

This is an early EOPF4AI proposal for a Sentinel-2 UTM L1C cube, not an agreed standard or
a CPM product model. It follows the four layers in the [workshop overview](https://github.com/EOHyperSphere/eopf4ai/blob/main/attic/specification_overview/00-eopf4ai-overview.md).
The UTM [example profile](../examples/sen2l1c-utm-cube.json) and
[STAC Item](../examples/sen2l1c-utm-stac-item.json) contain synthetic values.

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

If data exist north of 84°N or south of 80°S, the model may be extended to
include north and south polar UPS zones. This is to be decided with the consortium.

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

## 2. Metadata and provenance

The profile records grid, coordinate paths, variables and their source resolution,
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
`stored_value * scale_factor + add_offset` for valid pixels. Source and output
calibration may differ; if output slices have differing calibration, per-slice encoding
or normalization must be designed. Scale, offset, nodata, rounding, saturation and
overflow policies remain unresolved. Packing bilinearly interpolated values into
integers entails quantisation. Specifications of chunking, sharding, codecs and fill 
policy are currently open, and will be determined pragmatically based on tests
 of compression performance and throughput.

For this prototype, a Zarr group declares root attributes `eopf4ai:profile` and
`eopf4ai:grid` matching the profile. Arrays have Zarr v3 `dimension_names`, and data
arrays declare the profile's `resampling_method` attribute when specified. The coordinate paths,
variable paths and encoding in the example are draft choices. A real store also
needs agreed time/string encoding and a way to distinguish unpopulated coverage,
nodata and quality flags.

## 4. Discovery and subset access

A STAC Item represents a **small rectangular subset** of a cube. The proposed local
[EOPF4AI STAC extension schema](../eopf4ai/schemas/eopf4ai-utm-stac-item.json)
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
pixi run validate zarr /path/to/cube.zarr --profile examples/sen2l1c-utm-cube.json
pixi run validate stac examples/sen2l1c-utm-stac-item.json --store /path/to/cube.zarr --profile examples/sen2l1c-utm-cube.json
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
