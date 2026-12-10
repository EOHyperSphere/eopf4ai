# Layer 2 — Metadata, Identifiers and Versioning

## Objective and scope

Ensure datasets, variables, versions, transformations and benchmark uses are understandable and traceable across representations. Agree on metadata semantics and storage before fixing schemas. Assess reuse of EOPF attributes, [CPM validation models](https://cpm.pages.eopf.copernicus.eu/eopf-cpm/v3.X.Y/v3/validation_migration.html), CF and [GeoZarr](https://geozarr.org/conventions.html).

## Decisions and deliverables

- **Metadata model:** Define required and optional fields at dataset, variable, grid, representation and version levels, covering units, quality, uncertainty, temporal and spatial references.
- **Identifiers and versioning:** Specify stable identifiers, namespaces, version changes, relationships and deprecation rules.
- **Provenance:** Record source products, processing software and parameters, transformations, quality, limitations and licences. Link paired UTM and HEALPix representations.
- **Bench metadata:** Define tasks, labels, splits, metrics and evaluation configurations, linked to exact input versions.
- **Storage and schemas:** Agree where metadata is stored, inherited and replicated across Zarr and catalogue records. Deliver machine-readable schemas/models, examples and a field dictionary.
- **Validation:** Check required fields, controlled values, identifier uniqueness and consistency with arrays and catalogue records. Separate schema validation from scientific verification.

## Input requested from partners

- **BRC:** Coordinate the field dictionary, identifier and versioning proposals, schemas and consistency checks.
- **OHB:** Provide Forge metadata, source identifiers, processing software and parameters, licences, quality information and versioning constraints.
- **UTA:** Provide HEALPix grid, resolution, cell ordering and transformation metadata, including source linkage and known differences.
- **TUM:** Provide Bench task, label, split, metric and configuration metadata, including reproducibility and versioning requirements.

Use the samples from [Layer 1](01-raw-data-structure.md). Include existing metadata and explicitly mark unknown or unavailable fields.

## Proposed roadmap

1. **Inventory:** Partners map existing metadata and identify gaps and licence restrictions.
2. **Agree semantics:** BRC drafts field definitions, identifier scope, versioning and inheritance rules; partners review.
3. **Prototype:** Develop schemas/models and example records. OHB and UTA document transformation lineage; TUM provides Bench references.
4. **Validate:** Check complete and incomplete records against arrays and catalogue metadata. Output: reviewed field dictionary, versioned schemas, examples and unresolved issues. Agree on scientific checks separately.