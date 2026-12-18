# EOPF4AI

EOPF4AI is a draft data and access profile for EO HyperSphere. It describes
how to organise Earth observation data for AI training, inference and
benchmarking, and how to find a subset of a larger dataset.

!!! warning "Work in progress"
    The profiles, examples and validation checks are drafts and may change.

## From a profile to a data cube

![The EOPF4AI profile defines the layout of a Zarr cube. A STAC Item points to a subset of that cube.](images/profile-and-cube.svg)

- A **profile** defines the variables, grid and storage rules for a product.
- A **Zarr store** holds the data cube. Each spectral band has its own array.
  A sample ID identifies the same observation across all bands.
- A **STAC Item** describes a selection of samples and locations. Its asset
  points to the store and specifies which part of the arrays to read.

The examples create the cube structure and sample coordinates. The band
arrays contain fill values indicating "no data" until an application writes
observations.

## Explore the examples

[Getting started](getting-started.md) shows how to create and validate a
first cube. The Forge examples focus on the structure of Sentinel-2
Level-1C observations. The Bench example adds labels and dataset splits
for model evaluation.

| Example | What it shows |
| --- | --- |
| [Forge · UTM](sen2l1c-utm.md) | Select a 100 × 100 pixel window from one sample on a regional grid. |
| [Forge · HEALPix](sen2l1c-healpix-example.md) | Find the global cell ID for an array position. |
| [Bench · Classification](sen2l1c_utm_classification.md) | Match each sample to a class and a training, validation or test split. |

[Modular profiles](profiles.md) explains how the definitions fit together.
[Validation](validation.md) lists the checks for stores and STAC Items.
