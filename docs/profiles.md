# Modular profiles

A profile defines the layout of a data cube; a dataset supplies the values.
For example, the Sentinel-2 L1C profile defines the bands and how to store
them. The selected grid determines which geographic co-ordinate system is used
to locate each pixel or cell. The dataset supplies the sample IDs and, where
available, acquisition times, labels and split membership (training /
validation / testing).

## Current profiles

| Component | Available definition | Purpose |
| --- | --- | --- |
| Product | [sen2l1c.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/products/sen2l1c.json) | Sentinel-2 L1C bands, dimensions, encoding, coordinates and storage settings |
| Product | [sen2l1c-healpix.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/products/sen2l1c-healpix.json) | Sentinel-2 L1C bands on the HEALPix grid |
| Grid | [utm-10m.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/grids/utm-10m.json) | 10 m WGS 84 UTM grids, indexed by zone and hemisphere |
| Grid | [healpix.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/grids/healpix.json) | Global HEALPix grids. The Sentinel-2 L1C profile uses level 19. |
| Label | [classification.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/labels/classification.json) | Classification variable `class` and its possible layouts |
| Split | [split.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/labels/split.json) | Optional split membership associated with `sample_id` |

## Combine profiles

Loading a profile resolves the grid and checks the definitions without
creating a store. For UTM, the product selects the grid catalog containing
all the UTM projections, and the zone identifier selects one particular
UTM projection from the catalog, corresponding to a particular geographic
area.

```python
from eopf4ai.store import load_cube_profile
from eopf4ai.healpix_store import load_healpix_cube_profile

utm = load_cube_profile("sen2l1c", utm_zone="32N")
healpix = load_healpix_cube_profile("sen2l1c-healpix")
```

Each profile defines 13 spectral bands. The same sample can be described
on either grid, but each grid uses different spatial indices.

| Profile | Band dimensions | Spatial selection |
| --- | --- | --- |
| [UTM](sen2l1c-profile.md) | `(sample_id, x, y)` | A window of columns and rows in one zone |
| [HEALPix](sen2l1c-healpix.md) | `(sample_id, cell_id)` | Positions along a global sequence of cells |

Loading both profiles does not convert observations between grids. The
[UTM example](sen2l1c-utm.md) and [HEALPix example](sen2l1c-healpix-example.md)
create independent stores.

## From a profile to a dataset

Each sample has a unique, nonempty string identifier within its cube.
The band arrays share the same sample order. In the first position, for
example, every band and every optional sample field refers to the first
sample ID.

| Array | Required | Meaning |
| --- | --- | --- |
| `sample_id` | Yes | Identifier of the sample within this cube |
| `time` | No | UTC acquisition time. Repeated times and unknown times (`NaT`) are allowed. |
| `class` | No | One integer class code per sample |
| `split` | No | A nonempty string such as `train`, `val` or `test` |

A sample ID alone does not establish that observations in two datasets
are identical. To reproduce a labelled patch, it is necessary to record the
cube and its version, the sample ID, the spatial window and the label
association.

## Classification label profile

The [Bench example](sen2l1c_utm_classification.md) adds labels and dataset
splits to the same structure as the Forge examples. To inspect the combined
definition, load both optional profiles.

```python
from eopf4ai.store import load_cube_profile

bench_cube = load_cube_profile(
    "sen2l1c", utm_zone="32N", label_profiles=["classification", "split"]
)
```

The store creators also select these profiles automatically when supplied
with `labels` or `splits`. Selecting a profile alone does not supply the
values. Split membership comes from the dataset.

The current writer and validator support single-label classification.
The writer stores `class` in one chunk as `int8` codes. If the optional
`classes` attribute is present, each code indexes that list of names.
Otherwise the dataset must document the meanings separately. Code `0`
can represent a valid class. The Zarr fill value has no special meaning
for classification.

The classification definition also describes a possible multilabel layout.
The store creator and validator do not yet support it.
