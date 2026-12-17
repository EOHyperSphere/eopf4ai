# Getting started

Install [Pixi](https://pixi.sh/) and set up the environment from the repository root:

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

## Create and validate an example cube

Run the [example notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_utm32n.ipynb)
from the `examples` directory to create an initially empty, sparse UTM 32N cube.
The store path must not already exist. The store contains no source imagery;
ingestion and source calibration remain to be implemented. The
[cube documentation](sen2l1c-profile.md#shared-profile-and-utm-grid-catalog) also
shows how to create a store directly and explains the grid and shared profile.

For a labeled example, run the [classification notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_utm32n_classification.ipynb)
from the `examples` directory. It creates a separate empty cube with example
classification labels and train/validation/test splits.

For the global grid, run the [HEALPix notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_healpix.ipynb)
from the `examples` directory. It creates an empty level 19 cube; the
[HEALPix profile guide](sen2l1c-healpix.md) explains its cell IDs and validation.

See the [validation guide](validation.md) for commands, supported checks and
their limitations.

To preview the documentation locally, run:

```sh
pixi run -e doc docs-serve
```

## Development checks

```sh
pixi run checks        # Run lint, selected type checks and formatting checks
pixi run lint          # Check with Ruff
pixi run format        # Apply isort and Black
pixi run format-check  # Check formatting without changing files
pixi run tests
```

Type checks currently cover the model and convention modules; the Zarr store and
validation modules need further typing work.
