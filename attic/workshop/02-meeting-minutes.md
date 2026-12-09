# EOPF4AI workshop — meeting minutes

**Dates:** 7–8 December 2026  
**Purpose:** Develop a shared direction for the EOPF4AI data model, its first deliverables, and the Forge, Bench and Forge-LINKS interfaces.  

## Participants and sessions

- **Monday, internal:** Konstantin Ntokas, Pontus Lurcock, Adrian Fessel, Andreas Weihusen, Malte Rethwisch and Lara (surname not recorded).
- **Tuesday, internal:** AF, AW, KN and PL, as recorded in the notes.
- **Tuesday, consortium presentation:** MR, AW, AF, KN and PL in person; NF, Holger Virro, Wai Tik Chan, Alexander Kmoch, Adam Stewart and Sinui Wang remotely. NF's full name is not recorded.
- **Tuesday, TUM Bench session:** discussion with Adam Stewart; the notes do not provide a complete attendance list.
- **Tuesday, Tartu session:** Holger Virro, Wai Tik Chan, Alexander Kmoch, Malte, Adrian Fessel, Konstantin Ntokas and Pontus Lurcock.

- These are session-specific lists, not a confirmed attendance register for the entire workshop.

## Project coordination and deliverables

- The group reviewed the first six months and the relationship between the EOPF4AI data profile, Forge, Bench and Forge-LINKS.
- GitHub will be the central collaboration and task-tracking channel. OHB GitLab had initially been considered, but access restrictions made it difficult.
- Milestones, issues and reviews will be used. GitHub is also intended as a medium for ESA reviews, subject to ESA agreement. Teams was identified in the preparation material for verbal discussions.

- The first two weeks should produce a structure for discussion with ESA and a deeper example or detailed UTM cube plan for one product.
- The first EOPF4AI deliverable should explain major design choices and their rationale without justifying every individual field. A high-level Bench description is also intended.
- EOPF-CPM is a model to examine, including JSON schemas and Pydantic models; Markdown documentation and Zensical were discussed.
- The exact deliverable contents, submission process and review arrangements still need confirmation.

- Monday’s discussion described **A1-D1** as the data model deliverable and **A1-D4** as covering architecture and what needs to be developed, including processor responsibilities and a roadmap.
- The interface control baseline (ICB) distinguishes the EOPF4AI data profile and its validation/evidence package under A1-D1, and the Forge-LINKS translation framework and service/API specification under A1-D4. The architecture discussion should be reconciled with those interface products and the actual deliverable requirements.

- The notes discuss PR1 at approximately three months and PR2 at six months, with Forge and Bench specifications at PR1 and validation/evidence at PR2.
- Early Forge samples were discussed as a soft goal; their date was uncertain. Tuesday’s presentation mentioned an early Forge-LINKS translation framework at KO+1.
- Confirm dates, review types and required content against the current schedule and ESA expectations. The ICB dependency table uses M1 and PR milestones and gives different interface versions for different consumers.

- Interface versions describe the maturity and completeness of interface products and are distinct from software version tags.
- The ICB lists, for example, the EOPF4AI profile at v0.3 for relevant M1 dependencies, v0.8 at PR1 and v1.0 at PR2; this is not by itself a definition of every deliverable’s content.

## EOPF4AI model and Forge

- The four-layer working model covers structure; metadata, identifiers and versioning; physical storage; and discovery and access. It is intended to support Forge and Bench for AI training, inference and benchmarking across UTM and HEALPix.
- The [specification overview](../specification_overview/00-eopf4ai-overview.md) and its four linked layer drafts provide background, not automatically approved workshop decisions.

- EOPF examples and CPM patterns were discussed as a starting point. Metadata fields still need definition, and the way to document Zarr encoding choices remains open.
- Deriving catalogue metadata from Zarr, with Zarr as the source of truth, was suggested; its scope and consistency rules need agreement.
- Metadata and traceability need partner input, especially for HEALPix and Bench.

- A sparse Forge UTM cube spanning a full-latitude UTM zone was presented as an idea, with data populated incrementally and sharding to control storage.
- Design questions included acquisition time, handling swaths across zones, mosaicing and maintaining different spatial resolutions.
- A DataTree-style structure was discussed for Sentinel-2 so 20 m and 60 m data would not have to be upsampled to 10 m. These are candidate designs, not a settled layout.
- ESA had suggested starting from UTM-projected data. The group discussed selecting useful content for AI users, but did not settle losslessness or which source fields may be omitted.

- STAC discovery of sparse data was discussed. Candidate item units included a granule, tile, nonempty shard and, for Bench, a patch.
- Separate linked UTM and HEALPix items appeared attractive because their extents and metadata differ, but collection structure, extensions and item granularity remain open.
- Links between Forge and Bench records and the relationship between their underlying data also need design.
- The source of a suitable terrain-corrected Sentinel-1 GRD product remains to be investigated.

## Bench and AI loading — TUM

- Adam Stewart described Copernicus Bench as a starting point and pointed to [the paper](https://arxiv.org/abs/2503.11849), a [TorchGeo contribution](https://github.com/torchgeo/torchgeo/pull/4277) and [EuroSAT](https://github.com/phelber/EuroSAT) as examples.
- Bench datasets vary in location, time coverage, patch size and labels.
- Predefined train/validation/test splits aid reproducibility; a uniform representation could reduce dataset-specific loader work. Whether and how splits belong in STAC remains open.

- Sampling and training throughput are central requirements. Data aligned to blocks can improve I/O, but snapping an existing labelled patch to another grid may shift its area and invalidate its label.
- Some users need aligned multimodal inputs, while others do not.
- Spatial access was described as a high priority, followed by time and then bands for typical Forge use; band subsetting remains relevant. The band-as-dimension versus band-as-variable question was not resolved.

- Existing Bench workflows commonly use pre-cut samples and index-based loading, while spatial and temporal samplers can select by bounding box and time.
- One cube per Bench dataset was discussed, with possible exceptions for Sentinel-1, Sentinel-2 and labels; no final profile was agreed.
- Sentinel-2 resampling to a common 10 m grid was suggested from an AI workflow perspective, alongside the Forge discussion of preserving native resolutions.
- Compression, CPU and storage bandwidth, and reader/reprojection choices should be benchmarked on representative hardware.
- A practical goal raised was to load data fast enough to keep the GPU supplied; hundreds of patches per second were mentioned as an example, not an accepted threshold.

## HEALPix — University of Tartu

- Nested HEALPix ordering has a hierarchy that can support spatially local storage. Time can be a second dimension, and chunks and shards can be associated with parent cells at different levels.
- UTM and HEALPix boundaries cannot generally coincide, though approximate sizes can be compared. A common approach to storage efficiency is desirable; identical chunk boundaries or layouts were not established.

- For sparse coverage, cell IDs need not all be materialized: ranges and parent-cell representations can reduce index size.
- The group noted trade-offs when modifying indexed datasets, possible no-data padding and the value of aligning ranges to chunk boundaries.
- Spatial coordinate-to-cell calculations may be expensive, making caching useful. These design and performance considerations need verification with representative workloads.

- Separate linked STAC items for UTM and DGGS representations were suggested, along with examining the [STAC DGGS extension](https://github.com/stac-extensions/dggs/) and [Zarr DGGS convention](https://github.com/zarr-conventions/dggs).
- Bounding boxes used to select data may include partially intersecting cells, while a bounding box describing an asset must encompass its represented cells. The precise selection and catalogue semantics remain to be specified.
- Existing Grid4Earth work was described as mostly tile/scene based; the relationship to a large EOPF4AI cube and paired examples needs further work.
