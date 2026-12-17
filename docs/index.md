# EOPF4AI

!!! warning "Work in progress"
    This repository is under active development. Its profiles, examples and
    validation checks are drafts and may change; they are not yet an agreed standard.

EOPF4AI is a proposed data and access profile for EO HyperSphere. It describes
how Earth observation data can be organised, stored and discovered for AI
training, inference and benchmarking.

The aim is to give applications a shared way to understand data: its variables,
coordinates, grid, encoding and provenance. EOPF4AI uses a modular set of
profiles so that a dataset can combine the definitions it needs. It builds on
Zarr for multidimensional storage and STAC for discovery and subset access.

Forge uses the profile to organise Earth observation data for AI workflows.
Bench uses the same data model and adds information such as classification
labels and dataset splits. The current examples illustrate both uses with
Sentinel-2 Level-1C cubes on a 10 m UTM grid and a level 19 HEALPix grid.

## Explore the documentation

Start with [Getting started](getting-started.md) to install the package and run
an example. [Modular profiles](profiles.md) explains how product, grid and label
definitions combine; [Validation](validation.md) describes the checks.

- **Product profiles**
    - [Sentinel-2 L1C UTM](sen2l1c-profile.md)
    - [Sentinel-2 L1C HEALPix](sen2l1c-healpix.md)
- **Examples**
    - [Forge: UTM cube and STAC subset](sen2l1c-utm.md)
    - [Sentinel-2 L1C HEALPix cube](sen2l1c-healpix-example.md)
    - [Bench: classification and splits](sen2l1c_utm_classification.md)

## Background

The [workshop minutes](https://github.com/EOHyperSphere/eopf4ai/blob/main/attic/workshop/02-meeting-minutes.md)
and [four-layer overview](https://github.com/EOHyperSphere/eopf4ai/blob/main/attic/specification_overview/00-eopf4ai-overview.md)
record earlier discussions that inform the current work.
