# Layer 3 — Physical Storage

## Objective and scope

Specify interoperable [Zarr v3](https://zarr-specs.readthedocs.io/en/latest/v3/core/) storage for the common model and its profiles. Support AI workloads and production environments, including object stores and HPC filesystems. Example chunk and shard sizes are illustrative, not defaults.

## Decisions and deliverables

- **Storage profile:** Define codecs, data types, fill values, chunking, sharding and metadata encoding. Select interoperable reader/writer versions through testing.
- **Layout:** Evaluate storage layouts for UTM, HEALPix, sparse cells, multiple resolutions and Bench labels.
- **Benchmarking:** Establish reproducible tests covering ingestion, spatial patches, temporal sequences and Bench loading.
- **Performance metrics:** Measure throughput, latency, read amplification, object/inode counts and write behavior. Agree on acceptance thresholds with partners.
- **Deliverables:** Versioned storage profile, readable examples, validation checks and benchmark evidence. Separate storage correctness from performance evaluation.

## Input requested from partners

- **BRC:** Coordinate the storage profile, validation and interoperability checks.
- **OHB:** Provide Forge samples, production pipeline details, infrastructure constraints, expected data volumes and write patterns.
- **UTA:** Provide HEALPix samples, hierarchy and access patterns; test cell-based and multiresolution layouts.
- **TUM:** Provide Bench samples, loaders and representative training/inference workloads, including patches, sequences and concurrency.

Use the shared [Layer 1](01-raw-data-structure.md) sample inventory. Small samples establish correctness but are insufficient to demonstrate production performance.

## Proposed roadmap

1. **Baseline:** Inspect samples, readers, infrastructure constraints and representative workloads.
2. **Candidate profiles:** Select chunk, shard and codec configurations for each representation and label case. Agree on benchmark methods and scale.
3. **Implement and measure:** Build candidate stores and run correctness and performance tests; record environments and measurements.
4. **Select and validate:** Compare results against agreed criteria, document trade-offs and publish the storage profile and conformance examples. Repeat tests at representative scale before claiming production readiness. Feed reader constraints into [Layer 4](04-discovery-data-access.md).