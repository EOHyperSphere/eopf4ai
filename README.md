# EOPF4AI

EOPF4AI is the proposed data and access profile for EO HyperSphere. This repository
contains an early working model for organising, describing and discovering Earth
observation data for AI training, inference and benchmarking.

The first example is a **Sentinel-2 Level-1C UTM cube**. It places each source tile in
a 10 m grid, records its tile identifier and describes small cube subsets with STAC.
The model, examples and validation checks are discussion drafts, not an agreed
standard or a production-ready implementation.

## Documentation

- [Documentation home](docs/index.md)
- [SEN2L1C UTM cube draft](docs/sen2l1c-utm-draft.md) — the proposed structure,
  metadata, storage and discovery model, with open questions and validation details
- [Workshop minutes](attic/workshop/02-meeting-minutes.md) and
  [four-layer overview](attic/specification_overview/00-eopf4ai-overview.md)
- [Input documents](attic/inputs/)

The `docs/` directory is the starting point for a future Zensical website; it is
currently intended to be read in the repository.

## Getting started

Install [Pixi](https://pixi.sh/) and set up the environment:

```sh
pixi install
pixi run test
```

Validate a STAC Item or a local Zarr store against a cube profile:

```sh
pixi run validate stac examples/sen2l1c-utm-stac-item.json
pixi run validate zarr /path/to/cube.zarr --profile examples/sen2l1c-utm-cube.json
```

Run `pixi run example` to create a small synthetic store in the repository, validate
it and the example STAC subset, print an xarray view, and remove the store afterwards. See the
[validation guide](docs/sen2l1c-utm-draft.md#validation-and-environment) for optional
extension checks and the current limitations.

## Repository contents

| Path | Purpose |
| --- | --- |
| [docs/](docs/) | Working documentation and the SEN2L1C draft |
| [eopf4ai/](eopf4ai/) | Pydantic cube profile and validation code |
| [examples/](examples/) | Synthetic cube profile, STAC Item and store generator |
| [tests/](tests/) | Model, STAC and Zarr validation tests |
| [attic/](attic/) | Workshop material, earlier overview and project inputs |

The [EOPF4AI STAC extension schema](eopf4ai/schemas/eopf4ai-utm-stac-item.json)
is maintained with the validation code. Its identifier is provisional.

## Development

```sh
pixi run lint          # Check with Ruff
pixi run format        # Apply isort and Black
pixi run format-check  # Check formatting without changing files
pixi run test
```
