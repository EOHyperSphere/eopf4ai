# Layer 4 — Discovery and Data Access

## Objective and scope

Enable catalogue-first discovery and reproducible access to Forge and Bench data across UTM and HEALPix. Reuse [STAC](https://docs.ogc.org/cs/25-004/25-004.html) and assess EOPF conventions before defining extensions. Preserve coordinates, provenance and quality information.

## Decisions and deliverables

- **Catalogue model:** Define collection/item relationships, geometry and time semantics, asset links, versioning and discovery of paired representations. Link Bench tasks and labels to EO inputs.
- **Metadata mapping:** Map Layer 2 metadata to STAC and Zarr. Identify gaps requiring extensions and provide schemas and examples.
- **Access contract:** Specify spatial/temporal selection, bands, patches, sequences and HEALPix cells, including coordinate systems, boundaries and missing-data behavior.
- **Readers and loaders:** Define expected outputs independently of implementation.
- **Validation:** Provide example records and runnable access examples. Validate STAC metadata consistency.

## Input requested from partners

- **BRC:** Coordinate catalogue mapping, access contracts, Forge-LINKS alignment and validation.
- **OHB:** Provide Forge catalogue records, asset layout, access methods and operational constraints.
- **UTA:** Provide HEALPix discovery and selection examples.
- **TUM:** Provide input for Bench catalogue and loader requirements, task/label links and representative workflows.

Use the [Layer 1](01-raw-data-structure.md) samples, including paired representations where available. Document access prerequisites and sharing restrictions.

## Proposed roadmap

1. **Collect workflows:** Partners provide sample records, readers and discovery-to-load examples; BRC consolidates and identifies gaps