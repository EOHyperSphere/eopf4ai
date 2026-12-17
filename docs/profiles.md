# Modular profiles

EOPF4AI describes a cube by combining reusable definitions. A product profile
describes its variables and their encoding; a grid catalog supplies spatial
reference grids; optional label profiles describe additional benchmark data. A
resolved `Cube` brings the selected definitions together. Dataset-specific
values, such as sample identifiers, class names and split membership, are
supplied when the dataset is created.

## Current profiles

| Component | Available definition | Purpose |
| --- | --- | --- |
| Product | [sen2l1c.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/products/sen2l1c.json) | Sentinel-2 L1C bands, dimensions, encoding, coordinates and storage settings |
| Product | [sen2l1c-healpix.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/products/sen2l1c-healpix.json) | Sentinel-2 L1C bands on the HEALPix grid |
| Grid | [utm-10m.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/grids/utm-10m.json) | 10 m WGS 84 UTM grids, indexed by zone and hemisphere |
| Grid | [healpix.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/grids/healpix.json) | Global HEALPix grids; the Sentinel-2 L1C profile uses level 19 |
| Label | [classification.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/labels/classification.json) | Classification variable `class` and its possible layouts |
| Split | [split.json](https://github.com/EOHyperSphere/eopf4ai/blob/main/src/eopf4ai/profiles/labels/split.json) | Optional split membership associated with `sample_id` |

Additional product and label profiles are planned. The definitions and their
interfaces will evolve as more datasets and partner requirements are added.

## Combine profiles

A Forge-style Sentinel-2 cube selects the product and one grid. The product
profile identifies the grid catalog; `32N` selects a grid from that catalog:

```python
from eopf4ai.store import load_cube_profile

cube = load_cube_profile("sen2l1c", utm_zone="32N")
```

A Bench cube can include the classification and split definitions as well:

```python
from eopf4ai.store import load_cube_profile

bench_cube = load_cube_profile(
    "sen2l1c", utm_zone="32N", label_profiles=["classification", "split"]
)
```

`label_profiles` is optional. Its definitions describe optional arrays; they do
not provide data values. `create_zarr_store` selects the corresponding definitions
automatically when labels or splits are supplied, and also accepts an explicit
`label_profiles` list. The resolved model checks that selected definitions fit
the sample coordinate. The current implementation supports single-label
classification; the classification profile's multilabel layout is a draft and
is not yet supported by the store creator.

## From a profile to a dataset

The product and grid define a shared coordinate system and array structure.
`sample_id` identifies a slice; optional time, class and split arrays align with
that identifier. A concrete dataset supplies those values and records its source
and processing. The profile does not by itself establish equivalence between a
Bench sample and Forge data or define the spatial window for a labelled patch.

The [Sentinel-2 L1C UTM profile](sen2l1c-profile.md) and
[HEALPix profile](sen2l1c-healpix.md) explain the cube layouts in detail.
The [Forge example](sen2l1c-utm.md) and [Bench example](sen2l1c_utm_classification.md)
illustrate the cube without and with labels and splits. Both
are prototypes: source ingestion, dataset-specific lineage, further product and
label types, and conversion between grid representations need additional work.

## Cube and classification labels

Each band has dimensions `(sample_id, x, y)` on a zone-wide UTM grid. A required,
nonempty `sample_id(sample_id)` identifies each slice and can connect Bench samples
to the corresponding Forge data. Identifiers must be unique within a cube;
their cross-dataset namespace and versioning remain to be agreed. `time(sample_id)`
is optional; when present it may contain missing timestamps. An optional
`split(sample_id)` identifies each sample's dataset split.
Its values are nonempty strings; `train`, `val` and `test` are examples, not
an exhaustive list of permitted values.

For single-label classification, the optional `class(sample_id)` array contains one
integer class code per sample. The current store creator uses `int8` codes.
It stores the one-dimensional class array in a single chunk.
Class names may be supplied in the class array's
optional `classes` attribute, ordered by class code. Without that attribute,
class code semantics must be provided separately. Splits and labels are aligned
by sample index, not by their position in an external list. Split membership
must be preserved from the selected benchmark; it is not inferred by the model.

A sample cutout is a spatial window of a cube slice. A sample record needs the
cube identity and version, `sample_id`, spatial selection, and label association
to reproduce it. The draft UTM STAC subset selects half-open `sample_id`, `x` and
`y` index ranges. A reference to a Forge sample is valid only when provenance
establishes that relationship; matching IDs alone do not prove pixel equivalence.


## Classification label profile

The classification profile describes a single class code per sample and a
candidate multilabel layout with one indicator per sample and class. Only the
single-label array is supported by the current store creator and validator.
Other task families in the paper, such as segmentation and regression, need
separate label profiles when their requirements have been worked out.

No missing-value code, scale factor or offset is defined for classification.
Zarr v3 nevertheless requires a `fill_value` in array metadata; the writer uses
the library default and does not assign it a classification meaning.

