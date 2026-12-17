# EOPF4AI

EOPF4AI is a proposed data and access profile for EO HyperSphere. It describes
how Earth observation data can be organised, stored and discovered for AI
training, inference and benchmarking.

The aim is to give applications a shared way to understand data: its variables,
coordinates, grid, encoding and provenance. EOPF4AI uses a modular set of
profiles so that a dataset can combine the definitions it needs. It builds on
Zarr for multidimensional storage and STAC for discovery and subset access.

Forge uses the profile to organise Earth observation data for AI workflows.
Bench uses the same data model and adds information such as classification
labels and dataset splits. The current examples illustrate both uses with a
Sentinel-2 Level-1C cube on a 10 m UTM grid.

EOPF4AI is under active development. The profiles, examples and validation
checks are working drafts and may change; they are not yet an agreed standard.

## Explore the documentation

- [Modular profiles](profiles.md) — how product, grid and label definitions
  combine into a cube.
- [Sentinel-2 L1C UTM profile](sen2l1c-profile.md) — the shared cube structure,
  storage and discovery model.
- [Forge example: Sentinel-2 L1C UTM cube](sen2l1c-utm.md) — an empty cube and
  a STAC subset, with a notebook.
- [Bench example: classification and splits](sen2l1c_utm_classification.md) — the same cube with
  labels and split membership, with a notebook.
- [Getting started](getting-started.md) — installation, running the examples
  and development checks.
- [Validation](validation.md) — store and STAC checks and their limitations.

The current profiles cover Sentinel-2 L1C, UTM 10 m grids, classification and
splits. More product and label profiles are planned.

## Background

The [workshop minutes](https://github.com/EOHyperSphere/eopf4ai/blob/main/attic/workshop/02-meeting-minutes.md)
and [four-layer overview](https://github.com/EOHyperSphere/eopf4ai/blob/main/attic/specification_overview/00-eopf4ai-overview.md)
record earlier discussions that inform the current work.
