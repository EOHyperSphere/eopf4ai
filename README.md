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
- [SEN2L1C UTM cube](docs/sen2l1c-utm.md) — the proposed structure,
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
pixi run tests
pixi run coverage  # Run pytest with package coverage
```

Pixi installs the local `eopf4ai` package in editable mode, so source changes are
available without reinstalling. In Python, use `import eopf4ai`; for notebooks,
select a kernel using the Pixi environment. The optional `dev` environment adds
`pixi-pycharm` and notebook and development tools; install it with
`pixi install -e dev` and select `.pixi/envs/dev/bin/python` in PyCharm.

Create the example store by running the [example notebook](examples/example_sen2l1c_utm32n.ipynb)
from the `examples` directory. The store path must not already exist. Then validate
the STAC Item and store:

```sh
pixi run validate stac examples/stac-item-sen2l1c-utm.json
pixi run validate zarr /path/to/cube.zarr --mission-profile sen2l1c --utm-zone 32N
```

STAC validation opens the Zarr asset referenced by the Item to check its subset
bounds. It also checks the declared STAC extensions; fetching their schemas may
require network access. See the [validation guide](docs/sen2l1c-utm.md#validation-and-environment)
for details and limitations.

## Repository contents

| Path | Purpose |
| --- | --- |
| [docs/](docs/) | Working documentation and the SEN2L1C draft |
| [src/eopf4ai/](src/eopf4ai/) | Packaged profiles, grids, schemas and cube code |
| [examples/](examples/) | Synthetic STAC Item and store examples |
| [tests/](tests/) | Model, STAC and Zarr validation tests |
| [attic/](attic/) | Workshop material, earlier overview and project inputs |

The [draft EOPF4AI subset schema](src/eopf4ai/stac_schemas/eopf4ai-utm-stac-item.schema.json)
is checked locally; it is not yet a published STAC extension.

## Development

Type checks currently cover the model and convention modules; the Zarr store and
validation modules need further typing work.

```sh
pixi run checks        # Run lint, selected type checks and formatting checks
pixi run lint          # Check with Ruff
pixi run format        # Apply isort and Black
pixi run format-check  # Check formatting without changing files
pixi run tests
```

To create an initially empty, sparse UTM 32N cube, follow
[the notebook](examples/example_sen2l1c_utm32n.ipynb) or use the store creator
shown in the [cube documentation](docs/sen2l1c-utm.md#shared-profile-and-utm-grid-catalog). The 10 m rectangular grid
encloses the standard EPSG:32632 area of use. The shared
[profile](src/eopf4ai/profiles/sen2l1c.json) records the band layout and storage
settings. The store contains no source imagery; ingestion and source calibration
remain to be implemented.
