# Forge example: Sentinel-2 L1C UTM cube

The [UTM notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_utm32n.ipynb)
creates a cube with eight samples on the 10 m grid of UTM zone 32N.
It demonstrates how a STAC Item can point to a small window in that cube.

## Run the notebook

Follow [Getting started](getting-started.md) and run the notebook from
`examples/`. It creates `data/sen2l1c_utm32n.zarr` at a new path, opens it
with xarray and checks the [UTM profile](sen2l1c-profile.md).
The sample IDs and timestamps are examples. No imagery is written.

## Select the window

The [example STAC Item](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/stac-item-sen2l1c-utm.json)
refers to this store. The asset's `eopf4ai:utm-subset` specifies the first
sample and a 100 × 100 pixel window. Each range includes its start and
excludes its stop.

| Axis | Range | Selection |
| --- | --- | --- |
| `sample_id` | `[0, 1]` | Sample `example-0` |
| `x` | `[33398, 33498]` | 100 columns |
| `y` | `[432901, 433001]` | 100 rows |

Run this after the notebook opens the dataset as `ds`. The selection uses
array positions, independent of the coordinates in metres.

```python
window = ds["b02"].isel(
    sample_id=slice(0, 1),
    x=slice(33398, 33498),
    y=slice(432901, 433001),
)
print(window.shape)  # (1, 100, 100)
```

The notebook also [validates the STAC Item](validation.md#stac-items).
This requires the referenced store and may require network access for
published schemas.
