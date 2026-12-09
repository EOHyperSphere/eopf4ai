# EOPF4AI data model — working proposal

## Purpose

Define a shared, testable EO data model for AI training, inference, and benchmarking in
EO HyperSphere. It should support Forge, Bench, and Forge-LINKS in UTM and HEALPix, with
consistent metadata, traceability, discovery, and access.

## What the specification should deliver

**Input from all partners is needed** to define the scope, interfaces, examples, and
acceptance criteria. The intended outputs are:

- A versioned core specification and UTM, HEALPix, Forge, and Bench profiles.
- Machine-readable contracts, examples, and conformance checks for the four layers below.
- A Bench data model covering datasets, labels, tasks, splits, metrics, and evaluation
  configurations, linked to the common EO data model.
- A source-by-source baseline for grids, transformations, quality, provenance, licences,
  and validation, agreed with ESA before large-scale production.
- An evidence package with conformance results, paired-representation checks, and AI
  workload and storage performance measurements.

The specification should be analogous to **EOPF Zarr** where appropriate: use common
concepts and product-specific models, and assess reuse of EOPF-CPM definitions and
validation. EOPF4AI cubes are not automatically EOPF products. Their structure, including
grouping, remains to be designed; no fixed top-level group split is proposed here.

## Four layers

| Contract | Form and content | Validation |
|---|---|---|
| Structure | Versioned cube and dataset profiles: arrays, dimensions, coordinates, types, and relations. Assess CPM-style Pydantic models exportable as JSON. | Open a Zarr store and check its structure, coordinates, and cross-array relations. |
| Metadata | JSON Schemas or Pydantic models for dataset, grid, variable, provenance, pairing, and Bench metadata. | Check required fields, types, values, and consistency with arrays and linked records. |
| Storage | Zarr v3 profile: codecs, chunking, sharding, fill, and layout constraints. | Check Zarr readability and encoding rules; measure I/O and object/inode counts separately. |
| Discovery and access | STAC extension-style documentation, JSON Schema, and examples; subset and reader contracts. | Validate STAC and declared extensions; test item-to-array resolution and data access. |

JSON Schema alone cannot verify the contents of a Zarr store, correct pairing, or AI
performance. The contracts and validator still need to be designed and implemented.

### 1. Raw Data Structure

- **What we have:** multidimensional, potentially sparse EO cubes with temporal and 
  spatial dimensions. Support UTM and HEALPix, different resolutions,
  and quality and uncertainty data. Preserve acquisition times and distinguish missing,
  invalid, and quality-flagged data. [Proposal, pp. 56–57]
- **Approach:** define common cube rules and dataset-specific profiles, drawing on
  [EOPF product structure][eopf-structure] and CPM product-model patterns. Assess the
  [DGGS Zarr convention][dggs] and [xdggs][xdggs] for HEALPix coordinates and indexing.
- **Partner input:** BRC coordinates the model; OHB brings Forge data and production
  needs; UTA defines HEALPix/DGGS representation and transformations; TUM provides
  training, sampling, and Bench requirements.
- **Still needed:** agree array and coordinate layouts, multi-resolution and sparse
  indexing, time semantics, grids, missing data, and paired-representation
  correspondence. Define Bench label structures and their association with EO inputs.

### 2. Metadata, Identifier and Versioning

- **What we have:** scientific, structural, provenance, and governance metadata are
  needed for datasets, variables, versions, and paired representations. Document
  source products, transformations, quality, licences, and known differences.
- **Approach:** assess EOPF attributes and [CPM validation models][cpm-validation]; use
  JSON Schema or Pydantic models for EOPF4AI-specific metadata. Assess CF for units,
  coordinates and flags; [GeoZarr][geozarr] for UTM spatial metadata.
- **Partner input:** BRC leads the common metadata and identifier model; OHB supplies
  Forge lineage and source needs; UTA supplies HEALPix metadata; TUM defines Bench and
  model-facing requirements. All partners review field semantics and versions.
- **Still needed:** agree schemas, namespaces, version rules, where metadata lives,
  inheritance, pairing and transformation records, and STAC/Zarr consistency. Define
  Bench task, label, split, metric, and configuration metadata and dataset links.

### 3. Physical Storage

- **What we have:** **Zarr v3** is the project storage format. storage must also 
  address object fragmentation and HPC inode limits. [Proposal, pp. 28–29, 57–58; ITT, p. 10]
- **Approach:** build on [Zarr v3][zarr-v3] and evaluate GeoZarr and DGGS conventions. 
  Benchmark chunking, sharding, codecs, grouping.
- **Partner input:** BRC coordinates the storage profile; OHB leads input on Forge
  production, object stores, and HPC; UTA addresses HEALPix layout and hierarchy; TUM
  supplies training and inference workloads and reader requirements.
- **Still needed:** select interoperable encodings, chunk and shard strategies, safe
  write patterns, and versioned reader support. Measure throughput, read amplification,
  object/inode counts, and costs on representative infrastructure.

### 4. Discovery and Data Access

- **What we have:** catalogue-first discovery, STAC-compatible records, Zarr assets, and
  spatial, temporal, band, patch, and sequence selection. Access should preserve
  geometry, provenance, and quality information. [Proposal, pp. 58–59]
- **Approach:** reuse [STAC][stac] and align with EOPF STAC conventions; add an EOPF4AI
  extension only for missing concepts. Assess [PySTAC validation][pystac] for validation.
- **Partner input:** BRC leads discovery, access contracts, and Forge-LINKS alignment;
  OHB provides Forge catalogue and production requirements; UTA defines HEALPix
  selection and conversion; TUM provides sampling and Bench loader requirements.
- **Still needed:** define catalogue granularity, and access operations. 

## Proposed sub-work packages

These are a working split for discussion, aligned with the proposal's partner expertise.

- **1. Core structure and contracts:** Proposed lead: BRC; Supporting partners: OHB, UTA,
  TUM; Main result: Common model, EOPF-CPM data model reuse assessment.
- **2. UTM and Forge profile:** Proposed lead: OHB; Supporting partners: BRC, TUM, UTA;
  Main result: Source-specific grids, variables, production rules.
- **3. HEALPix profile and pairing:** Proposed lead: UTA; Supporting partners: BRC, OHB,
  TUM; Main result: DGGS conventions, transformation recipes and pairing.
- **4. Metadata and discovery:** Proposed lead: BRC; Supporting partners: OHB, UTA, TUM;
  Main result: Metadata schemas, identifiers, provenance, STAC extension, and access
  rules.
- **5. Storage and access performance:** Proposed lead: OHB; Supporting partners: BRC,
  TUM, UTA; Main result: Zarr v3 layouts, readers, workload benchmarks, and
  infrastructure evidence.
- **6. Bench data model:** Proposed lead: TUM; Supporting partners: OHB, UTA, BRC; Main
  result: Benchmark profiles, labels, tasks, splits, metrics, and paired data links.
- **7. Integration and validation:** Proposed lead: BRC; Supporting partners: OHB, TUM,
  UTA; Main result: Validation tool and tests, conformance suite, cross-layer tests.

## Sources

- [Consolidated proposal][proposal]: EOPF4AI and Forge, pp. 55–66; partner WPs,
  pp. 110–117.
- [Kickoff slides][kickoff]: slides 15–16 and the HEALPix model slide.
- [Call for proposals][itt]: EOPF4AI, HPC constraints, Forge and representations,
  pp. 10–11.
- [Negotiation responses][negotiations]: §2.4, pp. 5–6, on the common baseline,
  representation details, validation, and EOPF/Grid4Earth reuse.
- [Interface control baseline][icb]: interface register and validation/evidence package.

[proposal]: ../docs/HyperSphere%20Activity%201-3%20Consolidated%20Proposal.pdf
[kickoff]: ../docs/HSP-OHBDC-HO-0001_01_EO_HyperSphere_KickOff_Presentation.pdf
[itt]: ../docs/001.5-50176%20eli.pdf
[negotiations]:
  ../docs/Annex%20A%20-%20Answers%20to%20the%20points%20of%20negotiations.pdf
[icb]: ../docs/EO%20HyperSphere%20-%20Interface%20Control%20Baseline.pdf
[eopf-structure]: https://cpm.pages.eopf.copernicus.eu/eopf-cpm/main/PSFD/
[cpm-validation]:
  https://cpm.pages.eopf.copernicus.eu/eopf-cpm/v3.X.Y/v3/validation_migration.html
[zarr-v3]: https://zarr-specs.readthedocs.io/en/latest/v3/core/
[dggs]: https://github.com/zarr-conventions/dggs
[xdggs]: https://github.com/xarray-contrib/xdggs
[resample]: https://grid4earth.eu/healpix-resample/
[convert]: https://grid4earth.eu/healpix-convert/
[stac]: https://docs.ogc.org/cs/25-004/25-004.html
[pystac]: https://pystac.readthedocs.io/en/stable/concepts.html#validation
[geozarr]: https://geozarr.org/conventions.html
[earthcode]: https://esa-earthcode.github.io/documentation/
