# Bench example: classification and splits

The [classification notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_utm32n_classification.ipynb)
adds two arrays to a [UTM cube](sen2l1c-profile.md). `class` records what
each sample represents. `split` records which samples belong to the
training, validation and test sets.

Follow [Getting started](getting-started.md) and run the notebook from
`examples/`. It creates `data/sen2l1c_utm32n_classification.zarr` at a new
path. The labels are illustrative and the imagery arrays are empty.

## Read the labels

The notebook supplies the class names `["Forest", "Water"]`. The codes
index this list from zero. The sample order links each code to its split.

| Sample ID | Class code | Class name | Split |
| --- | --- | --- | --- |
| `sample-001` | 0 | Forest | `train` |
| `sample-002` | 1 | Water | `val` |
| `sample-003` | 0 | Forest | `test` |

After the notebook opens the dataset as `ds`, select one sample by ID.

```python
sample = ds.sel(sample_id="sample-002")
code = sample["class"].compute().item()
print(ds["class"].attrs["classes"][code])  # Water
print(sample["split"].compute().item())    # val
```

The [classification profile](profiles.md#classification-label-profile)
describes the supported layout. [Store validation](validation.md#zarr-stores)
checks that the arrays align with the sample IDs and that the codes
index the supplied names. It cannot verify that a label describes the
actual image or that a split matches the original benchmark.

For a benchmark such as [EuroSAT](https://github.com/phelber/EuroSAT),
the labelled patch also needs a location within the grid. The notebook
does not convert EuroSAT imagery or establish that spatial alignment.
