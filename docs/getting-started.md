# Getting started

The following example creates a local Sentinel-2 Level-1C cube with two
samples in UTM zone 32N. It requires no satellite imagery or catalogue access.

## Set up the environment

Install [Pixi](https://pixi.sh/) and run the following commands from the
repository root. The current Pixi configuration targets `linux-64`.

```sh
pixi install
pixi run python
```

## Create and validate an example cube

Run this code in the Python session. Choose a new output path for each run.
The creator refuses to overwrite an existing store.

```python
from eopf4ai.store import create_zarr_store
from eopf4ai.validation import validate_store

path = "example-32n.zarr"
cube = create_zarr_store(
    path,
    product_profile="sen2l1c",
    utm_zone="32N",
    sample_ids=["sample-001", "sample-002"],
)
print(validate_store(path, profile=cube))
```

A successful run prints `Store validation passed.` The store contains the
sample IDs, grid coordinates and 13 band arrays. The bands contain only
fill values. The store is sparse, so its full grid does not have to fit in
memory for this example.

Run the following command in a terminal to validate the same store.

```sh
pixi run validate zarr example-32n.zarr --product-profile sen2l1c --utm-zone 32N
```

The expected output is `zarr: valid`. See [Validation](validation.md) for
the checks and their limits.

## Run the notebooks

The optional development environment includes JupyterLab.

```sh
pixi install -e dev
pixi run -e dev jupyter lab
```

Open a notebook in `examples/` and use the development environment's kernel.
The notebooks use paths relative to `examples/` and write separate stores in
`examples/data/`. STAC validation may need network access for published schemas.

- [UTM cube and STAC subset](sen2l1c-utm.md)
- [HEALPix cube and cell IDs](sen2l1c-healpix-example.md)
- [Classification labels and dataset splits](sen2l1c_utm_classification.md)

## Development checks

Pixi installs the local package in editable mode. Run these tasks from the
repository root.

```sh
pixi run tests
pixi run coverage
pixi run checks
pixi run -e doc docs-serve
```

`checks` combines linting, selected type checks and formatting checks.
Use `pixi run lint` or `pixi run format-check` for individual checks.
`pixi run format` applies isort and Black.
