# Sentinel-2 L1C UTM profile

The Sentinel-2 L1C product profile and the UTM 10 m grid catalog describe a
shared cube for Forge and Bench. This page documents the current structure,
metadata, storage and discovery rules. See [Modular profiles](profiles.md) for
how definitions combine and [Validation](validation.md) for supported checks.

## 1. Structure

A cube covers one WGS 84 UTM zone and hemisphere. Each of the 13 spectral
bands has dimensions `(sample_id, x, y)`. A single sample can cover just
part of the grid. Unwritten pixels retain the fill value.

Every sample needs a unique, nonempty ID. Acquisition times are optional;
they may be repeated or omitted. The [Bench
example](sen2l1c_utm_classification.md) adds a class code and split membership
for each sample.

### Pixel coordinates

The grid origin is the upper-left **corner** of the first pixel. The
`x` and `y` arrays store pixel **centres** in metres. In zone 32N the origin
is `(166020, 9329010)` and the first centre is `(166025, 9329005)`.

![The first centre is 5 m east and 5 m south of the grid origin. Moving right increases x and moving down decreases y.](images/utm-pixel-centres.svg)

For a zero-based column and row, the centre coordinates are
`origin_x + (column + 0.5) * 10` and `origin_y - (row + 0.5) * 10`.
The store uses `float32` for both coordinate arrays.

### Shared profile and UTM grid catalog

The product profile
[sen2l1c.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/products/sen2l1c.json) describes the
Sentinel-2 L1C bands, coordinates and storage settings.
The band descriptions include Sentinel-2A and Sentinel-2B central wavelengths
from the [Sentinel Hub L1C band reference](https://docs.sentinel-hub.com/api/latest/data/sentinel-2-l1c/#available-bands-and-data).
The grid profile
[utm-10m.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/grids/utm-10m.json) describes rectangular
10 m grids for all 60 WGS 84 UTM zones in both hemispheres. Selecting an entry
such as `32N` resolves the profile for a specific zone.

```python
from eopf4ai.store import load_cube_profile

cube = load_cube_profile("sen2l1c", "32N")
```

### Create a store

This example creates a store with two sample IDs and acquisition times.
The band arrays contain only fill values.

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

The example uses a new store path and supplies unique, nonempty `sample_ids`.
An empty list creates a cube with no samples. The optional `time_axis` accepts
a NumPy `datetime64` array or a timezone-naive pandas `DatetimeIndex`. The
example provides one UTC timestamp per sample; `NaT` ("not a time") can be used
for unknown times.

The writer stores each of `x`, `y` and `sample_id` in a single chunk.
The next example selects a sample by ID and a small spatial window by position
using xarray.

```python
import xarray as xr

with xr.open_zarr("sen2l1c-32n.zarr", consolidated=False, chunks=None) as ds:
    band = ds["b02"].sel(sample_id="sample-001")
    window = band.isel(x=slice(0, 100), y=slice(0, 100))
    print(window.shape)  # (100, 100)
```

### Spatial metadata

Each data variable declares the pilot [proj v0.1](https://github.com/zarr-conventions/proj/blob/v0.1/README.md)
and [spatial v0.1](https://github.com/zarr-conventions/spatial/blob/v0.1/README.md)
Zarr conventions. The profile's `geozarr` section specifies the convention
names, versions and required attributes. The grid determines the coordinate
reference system, affine transform, shape and bounding box. The transform
and bounds describe pixel edges.

| Context | Order |
| --- | --- |
| Band array | `(sample_id, x, y)` |
| `spatial:dimensions` | `["y", "x"]` |
| `spatial:shape` | `[height, width]` |

The spatial convention describes the grid in row and column order.
Band dimensions are used when indexing the data. The spatial attributes
belong to each band, not to the one-dimensional coordinate arrays.

The catalog bounds enclose the standard six-degree UTM zones from
the equator to 84°N or 80°S, rounded outwards to 10 m. These rectangles
can overlap and extend beyond their zones. They do not mask pixels or
guarantee coverage of entire Sentinel-2 tiles. The catalog currently excludes
polar UPS grids and the special MGRS zones in Norway and Svalbard.

## 2. Metadata and provenance

The Zarr group records the profile name (`eopf4ai:profile`), source product
type (`eopf4ai:source_product_type`) and output licence (`eopf4ai:license`).
The attributes `eopf4ai:processing_software` and `eopf4ai:processing_version`
describe the software that produced the store. A profile may leave these
strings empty. See [Validation](validation.md#zarr-stores) for the matching
rules. These group attributes do not record the full history of each sample.

The profile records the source resolution and resampling rules for each
band. Native 10 m bands omit `resampling_method`. For 20 m and 60 m
bands the profile specifies `bilinear`. The field follows the naming of
the [GeoZarr multiscales convention](https://github.com/zarr-conventions/multiscales/blob/v0.1/README.md).
The writer creates a single grid and does not resample source imagery.

## 3. Physical storage

All arrays live at the root of the Zarr v3 group. The
[model](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/model.py)
groups the packed data type, fill value, scale and offset under `encoding`.
The store records the data type in Zarr metadata and the scale and offset
as band attributes.

| Property | Sentinel-2 L1C UTM value |
| --- |--------------------------|
| Stored band type | `uint16`                 |
| Packed fill value and `_FillValue` | `0`                      |
| `scale_factor` and `add_offset` | `0.0001` and `-0.1`      |
| Chunk shape | `(4, 264, 264)`          |
| Shard shape | `(4, 13200, 13200)`      |

Packed `0` values are masked before decoding. For valid pixels, reflectance is
`stored_value * 0.0001 - 0.1`. For example, a packed value of `1000`
represents zero reflectance. An unwritten pixel and a missing measurement
both use the packed fill value, so the band alone cannot distinguish them.

These settings describe the output. Ingestion must account for the source
calibration and any rounding when packing resampled values. Custom codecs
are not supported by the current writer.

## 4. Discovery and subset access

A STAC Item represents a **small rectangular subset** of a cube. The proposed local
[EOPF4AI STAC extension schema](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/stac_schemas/eopf4ai-utm-stac-item.json)
requires the `eopf4ai:utm-subset` attribute on at least one asset. The asset's
`href` points to the Zarr group. Each of `sample_id`, `x` and `y` contains a
zero-based pair of array positions with an inclusive start and exclusive
stop. The ranges correspond to `array[s0:s1, x0:x1, y0:y1]`.

The Item's geometry, bounding box and time describe the subset. Datacube
and Projection fields describe dimensions and the coordinate reference
system. The [UTM example](sen2l1c-utm.md#select-the-window) applies the
ranges to a band. The [HEALPix profile](sen2l1c-healpix.md#stac-subset)
uses cell IDs for its spatial selection.

The draft subset schema is checked locally. PySTAC alone does not validate
this selection. The [EOPF STAC extension](https://github.com/CS-SI/eopf-stac-extension)
can describe individual source acquisitions but does not define the
selection within a cube.
