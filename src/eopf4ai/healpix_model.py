"""First draft of a HEALPix data model description."""

from typing import Literal

from pydantic import Field, model_validator

from .bench import LabelProfile, SplitProfile
from .model import StrictModel


class HealpixGrid(StrictModel):
    level: Literal[19, 20] = Field(description="Refinement level")
    indexing: Literal["zuniq"] = "zuniq"  # level-independent indexing
    resolution_m: Literal[6, 12] = Field(description="Approximate cell size in metres")
    n_cells: Literal[3298534883328, 13194139533312] = Field(description="Cell count")

    @model_validator(mode="after")
    def check_resolution(self):
        if self.resolution_m != (expected := {19: 12, 20: 6}[self.level]):
            raise ValueError(f"expected {expected}m resolution for level {self.level}")
        if self.n_cells != (expected := 12 * 4**self.level):
            raise ValueError(
                f"Level {self.level} should have {expected} cells, not {self.n_cells}"
            )

        return self


class ArrayEncoding(StrictModel):
    dtype: Literal["uint16", "int16", "int8"] = Field(
        description="Stored Zarr array dtype"
    )
    scale_factor: float | None = None
    add_offset: float | None = None
    fill_value: int | float | None = None


class HealpixVariable(StrictModel):
    name: str = Field(min_length=1)
    kind: Literal["reflectance", "categorical", "quality"]
    dimensions: tuple[Literal["sample_id"], Literal["cell_id"]] = (
        "sample_id",
        "cell_id",
    )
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
        if self.kind == "reflectance" and self.encoding.dtype != "uint16":
            raise ValueError("reflectance must use uint16 storage")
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
    dimensions: tuple[Literal["sample_id"]]
    dtype: Literal["datetime", "string", "float32"]
    units: str = ""


class Coordinates(StrictModel):
    sample_id: HealpixCoordinate
    time: HealpixCoordinate | None = None

    @model_validator(mode="after")
    def check_types(self):
        expected = {
            "time": (("sample_id",), "datetime"),
            "sample_id": (("sample_id",), "string"),
        }
        for name, (dimensions, dtype) in expected.items():
            coordinate = getattr(self, name)
            if coordinate is not None and (
                coordinate.dimensions != dimensions or coordinate.dtype != dtype
            ):
                raise ValueError(
                    f"{name} must have dimensions {dimensions} and dtype {dtype}"
                )
        return self


class HealpixGeoZarrConvention(StrictModel):
    name: Literal["dggs"]
    version: Literal["0.1", "1"]


class HealpixGeoZarr(StrictModel):
    conventions: list[HealpixGeoZarrConvention]
    required_attributes: list[
        Literal[
            "dggs",
            "eopf4ai:cell_id_start",
            "eopf4ai:cell_id_step",
            "eopf4ai:bbox",
        ]
    ]

    @model_validator(mode="after")
    def check_requirements(self):
        names = [entry.name for entry in self.conventions]
        if names != ["dggs"]:
            raise ValueError("geozarr requires dggs exactly once")
        required = {
            "dggs",
            "eopf4ai:cell_id_start",
            "eopf4ai:cell_id_step",
            "eopf4ai:bbox",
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
    geozarr: HealpixGeoZarr
    time_semantics: str = ""
    coordinates: Coordinates
    variables: list[HealpixVariable] = Field(min_length=1)
    provenance: Provenance
    storage: Storage
    license: str = ""
    label_profiles: dict[str, LabelProfile | SplitProfile] = Field(default_factory=dict)

    @model_validator(mode="after")
    def unique_variables(self):
        if self.grid.level != 19 or self.grid_resolution_m != self.grid.resolution_m:
            raise ValueError("Sentinel-2 L1C requires the level 19 HEALPix grid")
        names = [v.name for v in self.variables]
        if len(set(names)) != len(names) or set(names) & {
            "sample_id",
            "time",
            "split",
            "class",
            "cell_id",
        }:
            raise ValueError("variable and coordinate names must be unique")
        if any("/" in name or name in (".", "..") for name in names):
            raise ValueError("variable names must be root-level array names")
        for key, component in self.label_profiles.items():
            if key != component.profile:
                raise ValueError("label profile key must match its profile name")
            if isinstance(component, LabelProfile) and (
                "single-label" not in component.layouts
                or component.layouts["single-label"].dimensions != ("sample_id",)
            ):
                raise ValueError("classification profile must align with sample_id")
        return self
