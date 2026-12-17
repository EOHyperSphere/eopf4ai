# Validation

The EOPF4AI validator checks the current Zarr cube and STAC subset contracts.
The checks apply to both the Forge and Bench examples. Install the environment
as described in [Getting started](getting-started.md).

## Zarr stores

Validate a local store against a product profile and UTM grid:

```sh
pixi run validate zarr /path/to/cube.zarr --product-profile sen2l1c --utm-zone 32N
```

The command resolves and validates the profile description before checking the
store. It checks root attributes, array paths, dimensions, shapes, data types,
declared chunk and shard shapes, fill values, variable attributes, GeoZarr
metadata and spatial coordinate values. It checks sample IDs and optional time,
split and classification arrays when present.

For `eopf4ai:processing_software` and `eopf4ai:processing_version`, the store
must contain string attributes. An empty value in the profile leaves the field
unresolved and accepts any string in the store, including an empty string. A
nonempty profile value must match the corresponding store attribute exactly.

The check does not inspect all image pixels or prove coverage, interpolation,
source lineage, label quality or scientific validity. It cannot verify profile
fields that are not represented in the store, does not support custom profile
codecs, and does not assess chunk or shard performance. See the
[Sentinel-2 L1C UTM profile](sen2l1c-profile.md) for the current cube contract.

## STAC Items

Validate the synthetic UTM Item from the repository root:

```sh
pixi run validate stac examples/stac-item-sen2l1c-utm.json
```

This checks STAC core, declared extensions and the local EOPF4AI subset schema.
It opens the referenced Zarr asset and checks subset index bounds against the
store. The asset must be accessible; remote assets and published extension
schemas may require network access. This check does not validate the store
against the cube profile or compare Item geometry and time with the selected data.

The draft EOPF4AI subset schema is checked locally; it is not yet a published
STAC extension. The HEALPix example has a separate local schema, but bounds
checking against a HEALPix store is not implemented.

## Python

The notebooks use the same checks from Python:

```python
from eopf4ai.validation import validate_stac, validate_store

validate_store(path, profile=cube)
validate_stac(item)
```

The Zarr and STAC checks are separate: validating one does not automatically
validate the other. The [Forge example](sen2l1c-utm.md) demonstrates both; the
[Bench example](sen2l1c_utm_classification.md) validates its labeled store.
