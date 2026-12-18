## Changes in 0.1.0.dev0 (in progress)

* Store Sentinel-2 L1C reflectance as `uint16` in UTM and HEALPix profiles,
  aligning with EOPF Sentinel-2 source products.

* Reserve packed value 0 for Sentinel-2 L1C nodata and unpopulated cells.

* Package the Sentinel-2 L1C profile and 10 m WGS 84 UTM grid catalog, allowing
  a cube to be resolved from a mission profile and UTM zone.
* Add sparse Zarr v3 store creation with time, tile ID and spatial coordinates,
  profile-defined encoding and storage layout, and GeoZarr projection and spatial
  metadata. Tile IDs start empty and can be populated during ingestion.
* Add a draft STAC subset schema and an example STAC Item.
* Add an example that creates an empty EOPF4AI Zarr store, validates it against
  the cube profile, and validates the STAC Item against its declared extensions
  and the draft EOPF4AI subset schema.
