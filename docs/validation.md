# Validation

EOPF4AI checks two different parts of a dataset. **Store validation**
compares a Zarr cube with a product profile. **STAC validation** checks
an Item and its subset description. A successful check of one does not
imply that the other has passed.

Run the commands below from the repository root after
[setting up the environment](getting-started.md). Use the paths shown for
the notebook outputs or substitute the path to another store.

## Zarr stores

The [UTM example](sen2l1c-utm.md) uses zone 32N. The
[HEALPix example](sen2l1c-healpix-example.md) uses the global level 19 grid.

```sh
pixi run validate zarr examples/data/sen2l1c_utm32n.zarr --product-profile sen2l1c --utm-zone 32N
pixi run validate zarr examples/data/sen2l1c_healpix.zarr --product-profile sen2l1c-healpix --healpix
```

Both commands print `zarr: valid` on success. A validation failure reports
the failed check and returns a nonzero exit code.

| Scope | Checks |
| --- | --- |
| Both grids | Zarr v3, root attributes, required band arrays, dimensions, shapes, data types, chunks, shards, fill values, scale and offset |
| Samples | Unique, nonempty sample IDs and alignment of optional time, split and classification arrays |
| [UTM](sen2l1c-profile.md) | Pixel centre coordinates, units, projection and spatial metadata |
| [HEALPix](sen2l1c-healpix.md) | Global cell count, DGGS metadata and the mapping from array positions to cell IDs |
| [Classification](sen2l1c_utm_classification.md) | One integer code per sample and valid class indices when class names are supplied |

The store must include strings for `eopf4ai:processing_software` and
`eopf4ai:processing_version`. An empty profile value accepts any string.
A nonempty profile value must match the store exactly.

The validator does not read every pixel or verify coverage, interpolation,
source lineage or label accuracy. An empty store can pass. Custom profile
codecs are unsupported, and the checks do not measure storage performance.

## STAC Items

The UTM Item refers to the store created by the UTM notebook. Run that
notebook first. The smaller [Getting started](getting-started.md) example
writes a different store.

```sh
pixi run validate stac examples/stac-item-sen2l1c-utm.json
pixi run validate stac examples/stac-item-sen2l1c-healpix.json --healpix
```

Both commands check STAC core, declared extensions, the local draft subset
schema and the order of each start/stop pair. Published schemas may require
network access. The draft EOPF4AI schemas are not yet published STAC
extensions.

- **UTM** opens the referenced Zarr asset and checks that the sample and
  spatial index ranges fit within the store. The asset must be accessible.
- **HEALPix** checks the sample range and cell-ID pairs. It does not open
  the referenced store or verify that the IDs belong to its grid.

Neither check compares the Item's geometry or time with the selected data.

## Python

Use the cube returned by the store creator with `validate_store`. For a
STAC Item, read the file with PySTAC so that relative asset paths resolve
against its location.

```python
import pystac
from eopf4ai.store import load_cube_profile
from eopf4ai.validation import validate_stac, validate_store

cube = load_cube_profile("sen2l1c", utm_zone="32N")
validate_store("examples/data/sen2l1c_utm32n.zarr", profile=cube)

item = pystac.read_file("examples/stac-item-sen2l1c-utm.json")
validate_stac(item)

healpix_item = pystac.read_file("examples/stac-item-sen2l1c-healpix.json")
validate_stac(healpix_item, variant="healpix")
```
