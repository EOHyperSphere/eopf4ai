# Bench example: classification and splits

This example extends the Sentinel-2 L1C UTM cube with classification labels and
split membership. It combines the product and grid with the classification and
split definitions described in [Modular profiles](profiles.md). The same approach
is intended to help describe benchmark datasets such as EuroSAT-S2 after they
have been transformed into the EOPF4AI data model.

Run the [classification notebook](https://github.com/EOHyperSphere/eopf4ai/blob/main/examples/example_sen2l1c_utm32n_classification.ipynb)
from the `examples` directory. It creates a separate store with example sample
IDs, classes and splits. Its imagery arrays are empty; it does not ingest or
convert EuroSAT data. See [Getting started](getting-started.md) for setup.

## Dataset motivation

For the initial design, assume source patches already fit the UTM grid. Actual
EuroSAT TIFFs must be checked before ingestion; conversion, grid alignment,
resampling, overlapping patches and preservation of labelled footprints remain
future work. Copernicus-Bench EuroSAT-S2 contains 64 × 64 images with 13 bands
and 10 classes, and its paper says acquisition times are unavailable. See the
[paper and Table 3](https://openaccess.thecvf.com/content/ICCV2025/papers/Wang_Towards_a_Unified_Copernicus_Foundation_Model_for_Earth_Vision_ICCV_2025_paper.pdf),
[benchmark supplement](https://openaccess.thecvf.com/content/ICCV2025/supplemental/Wang_Towards_a_Unified_ICCV_2025_supplemental.pdf),
and [EuroSAT](https://github.com/phelber/EuroSAT).

## Validation

The notebook validates the created cube with `validate_store`. See the
[validation guide](validation.md) for the checks and their limits.
