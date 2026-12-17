"""First draft of a HEALPix data model description."""

from typing import Literal

from pydantic import Field, model_validator
from .model import StrictModel

class HealpixGrid(StrictModel):
    level: Literal[19, 20] = Field(description="Refinement level")
    indexing: Literal["zuniq"] = "zuniq"  # level-independent indexing
    resolution_m: Literal[6, 12] = Field(description="Cell edge length rounded to nearest int")
    n_cells: Literal[3298534883328, 13194139533312] = Field(description="Number of cells")

    @model_validator(mode="after")
    def check_resolution(self):
        if self.resolution_m != (expected := {19: 12, 20: 6}[self.level]):
            raise ValueError(
                f"expected {expected}m resolution for level {self.level}"
            )
        if self.n_cells != (expected := 12 * 4**self.level):
            raise ValueError(
                f"Level {self.level} should have {expected} cells, not {self.n_cells}"
            )

        return self


class ArrayEncoding(StrictModel):
    dtype: Literal["int16", "int8"] = Field(description="Stored Zarr array dtype")
    scale_factor: float | None = None
    add_offset: float | None = None
    fill_value: int | float | None = None


class HealpixVariable(StrictModel):
    name: str = Field(min_length=1)
    kind: Literal["reflectance", "categorical", "quality"]
    dimensions: tuple[Literal["time"], Literal["cell_id"]] = ("time", "cell_id")
    encoding: ArrayEncoding
    source_resolution_m: int | None
    resampling_method: Literal["bilinear", "nearest"] | None = None
    units: str = ""
    description: str = ""

    @model_validator(mode="after")
    def check_resampling(self):
        if (
            self.kind in ("categorical", "quality")
            and self.resampling_method == "bilinear"
        ):
            raise ValueError(
                "categorical and quality variables cannot use bilinear interpolation"
            )
        if self.kind == "reflectance" and self.encoding.dtype != "int16":
            raise ValueError("reflectance must use int16 storage")
        if (
            self.kind == "reflectance"
            and self.resampling_method is not None
            and self.resampling_method != "bilinear"
        ):
            raise ValueError("coarser reflectance must use bilinear interpolation")
        return self


class Storage(StrictModel):
    format: Literal["zarr"] = "zarr"
    zarr_format: Literal[3] = 3
    # Empty values are deliberately undecided; this is not a Zarr metadata object.
    chunks: tuple[int, int] | None = None
    shards: tuple[int, int] | None = None
    codecs: list[dict] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_shapes(self):
        for name in ("chunks", "shards"):
            shape = getattr(self, name)
            if shape is not None and any(n <= 0 for n in shape):
                raise ValueError(f"{name} must contain positive integers")
        if (
            self.chunks
            and self.shards
            and any(s % c for s, c in zip(self.shards, self.chunks))
        ):
            raise ValueError("shard dimensions must be multiples of chunk dimensions")
        return self


class Provenance(StrictModel):
    source_product_type: Literal["S02MSIL1C"] = "S02MSIL1C"
    processing_software: str = ""
    processing_version: str = ""


class HealpixCoordinate(StrictModel):
    dimensions: tuple[Literal["time", "cell_id"]]
    dtype: Literal["datetime", "string", "float32"]
    units: str = ""


class Coordinates(StrictModel):
    time: HealpixCoordinate
    tile_id: HealpixCoordinate

    @model_validator(mode="after")
    def check_types(self):
        expected = {
            "time": (("time",), "datetime"),
            "tile_id": (("time",), "string")
        }
        for name, (dimensions, dtype) in expected.items():
            coordinate = getattr(self, name)
            if coordinate.dimensions != dimensions or coordinate.dtype != dtype:
                raise ValueError(
                    f"{name} must have dimensions {dimensions} and dtype {dtype}"
                )
        return self


class GeoZarrConvention(StrictModel):
    name: Literal["proj", "spatial"]
    version: Literal["0.1"]


class GeoZarr(StrictModel):
    conventions: list[GeoZarrConvention]
    required_attributes: list[
        Literal[
            "proj:code",
            "spatial:dimensions",
            "spatial:transform_type",
            "spatial:transform",
            "spatial:shape",
            "spatial:bbox",
            "spatial:registration",
        ]
    ]

    @model_validator(mode="after")
    def check_requirements(self):
        names = [entry.name for entry in self.conventions]
        if len(names) != 2 or set(names) != {"proj", "spatial"}:
            raise ValueError("geozarr requires proj and spatial exactly once")
        required = {
            "proj:code",
            "spatial:dimensions",
            "spatial:transform_type",
            "spatial:transform",
            "spatial:shape",
            "spatial:bbox",
            "spatial:registration",
        }
        if set(self.required_attributes) != required or len(
            self.required_attributes
        ) != len(required):
            raise ValueError(
                "geozarr must declare each supported required attribute exactly once"
            )
        return self


class HealpixCube(StrictModel):
    model_version: Literal["0.1.0"] = "0.1.0"
    profile: Literal["sen2l1c-healpix"] = "sen2l1c-healpix"
    grid_catalog: Literal["healpix"]
    grid_resolution_m: Literal[12]
    id: str = Field(min_length=1)
    grid: HealpixGrid
    geozarr: GeoZarr
    time_semantics: str = ""
    coordinates: Coordinates
    variables: list[HealpixVariable] = Field(min_length=1)
    provenance: Provenance
    storage: Storage
    license: str = ""

    @model_validator(mode="after")
    def unique_variables(self):
        names = [v.name for v in self.variables]
        if len(set(names)) != len(names) or set(names) & {"time", "tile_id", "cell_id"}:
            raise ValueError("variable and coordinate names must be unique")
        if any("/" in name or name in (".", "..") for name in names):
            raise ValueError("variable names must be root-level array names")
        return self
