# Layer 1 — Raw Data Structure

## Objective and scope

Define a common, testable structure for EO data and labels used by Forge and Bench, with UTM and HEALPix profiles. Support training, inference and benchmarking while preserving scientific meaning, sparse coverage and multiple resolutions without imposing a fixed Zarr hierarchy.

## Decisions and deliverables

- **Common data model:** Define datasets, cubes, variables, dimensions, coordinates, observations and their relationships. Separate common rules from profile-specific requirements.
- **Time semantics:** Specify acquisition times, intervals, ordering, duplicates and gaps; distinguish missing, invalid and quality-flagged values.
- **UTM profile:** Define CRS, coordinates, extent, resolution and tile boundaries, including relationships between multi-resolution variables.
- **HEALPix profile:** Define cell identifiers, ordering, resolution, hierarchy, coordinates and sparse coverage. Assess [DGGS Zarr](https://github.com/zarr-conventions/dggs) and [xdggs](https://github.com/xarray-contrib/xdggs).
- **UTM–HEALPix pairing:** Define input coverage, transformation and expected differences. Pairing does not imply identical pixel values.
- **Bench alignment:** Specify how labels, masks and splits align with EO inputs in space and time, including categorical/continuous labels and missing values.
- **Structure profile:** Deliver a versioned specification, examples and conformance checks for dimensions, coordinates, types, cross-array relations and label alignment. Assess [EOPF product models](https://cpm.pages.eopf.copernicus.eu/eopf-cpm/main/PSFD/) for reuse.

## Input requested from partners

- **BRC:** Coordinate the common model, collect decisions, define common/profile boundaries and implement structural conformance checks.
- **OHB:** Provide a representative Forge UTM sample with array descriptions, coordinates, quality data and production constraints. Include a second resolution or sparse case if available.
- **UTA:** Provide a HEALPix sample, preferably from the same source and area as the Forge sample, including cell ordering, resolution, transformation and known differences. Otherwise, provide an independent example and identify the gap.
- **TUM:** Provide a Bench sample with labels, task, split and loader expectations. Explain input–label alignment and provide representative training patches or sequences.

For each sample, specify source and version, area and time, licence/sharing conditions, format, reader instructions and known limitations. Existing formats are acceptable initially; conversion to the proposed profile comes later. Partners should agree on a common area and time for paired examples, subject to availability.

## Proposed roadmap

1. **Collect and inspect:** OHB, UTA and TUM provide samples; BRC inventories dimensions, coordinates and gaps. Output: sample inventory and inspection notes.
2. **Agree on model:** BRC reviews common concepts and UTM, HEALPix and Bench profiles. Record open questions and owners.
3. **Build examples:** OHB and UTA prepare a feasible paired case; TUM provides aligned labels or documents limitations; BRC documents layouts.
4. **Validate and revise:** BRC coordinates structural, alignment and edge-case checks. Partners agree on acceptance criteria. Output: versioned examples, test results and outstanding issues.

**Dependencies:** Layer 2 provides identifiers and provenance; Layers 3 and 4 build on the agreed structure.