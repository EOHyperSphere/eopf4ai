"""First draft of a data model description."""

from typing import Literal

from pydantic import Field, model_validator

from .base import StrictModel
from .bench import LabelProfile, SplitProfile


class Grid(StrictModel):
    zone: int = Field(ge=1, le=60)
    hemisphere: Literal["north", "south"]
    epsg: int
    resolution_m: Literal[10] = 10
    # Pixel corner of the upper left cell; x grows east, y grows south.
    origin_x: float
    origin_y: float
    width: int = Field(gt=0)
    height: int = Field(gt=0)

    @model_validator(mode="after")
    def check_crs(self):
        expected = (32600 if self.hemisphere == "north" else 32700) + self.zone
        if self.epsg != expected:
            raise ValueError(
                f"expected WGS 84 UTM EPSG:{expected} for zone and hemisphere"
            )
        return self


class ArrayEncoding(StrictModel):
    dtype: Literal["uint16", "int16", "int8"] = Field(
        description="Stored Zarr array dtype"
    )
    scale_factor: float | None = None
    add_offset: float | None = None
    fill_value: int | float | None = None


class Variable(StrictModel):
    name: str = Field(min_length=1)
    kind: Literal["reflectance", "categorical", "quality"]
    dimensions: tuple[Literal["sample_id"], Literal["x"], Literal["y"]] = (
        "sample_id",
        "x",
        "y",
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
    chunks: tuple[int, int, int] | None = None
    shards: tuple[int, int, int] | None = None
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


class Coordinate(StrictModel):
    dimensions: tuple[Literal["sample_id", "x", "y"]]
    dtype: Literal["datetime", "string", "float32"]
    units: str = ""
    required: bool = True


class Coordinates(StrictModel):
    time: Coordinate
    sample_id: Coordinate
    split: Coordinate
    x: Coordinate
    y: Coordinate

    @model_validator(mode="after")
    def check_types(self):
        expected = {
            "time": (("sample_id",), "datetime"),
            "sample_id": (("sample_id",), "string"),
            "split": (("sample_id",), "string"),
            "x": (("x",), "float32"),
            "y": (("y",), "float32"),
        }
        for name, (dimensions, dtype) in expected.items():
            coordinate = getattr(self, name)
            if coordinate.dimensions != dimensions or coordinate.dtype != dtype:
                raise ValueError(
                    f"{name} must have dimensions {dimensions} and dtype {dtype}"
                )
            if coordinate.required != (name not in {"time", "split"}):
                raise ValueError(f"{name} has an incorrect required setting")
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


class Cube(StrictModel):
    model_version: Literal["0.1.0"] = "0.1.0"
    profile: Literal["sen2l1c-utm-10m"] = "sen2l1c-utm-10m"
    grid_catalog: Literal["utm-10m"]
    grid_resolution_m: Literal[10]
    id: str = Field(min_length=1)
    grid: Grid
    geozarr: GeoZarr
    time_semantics: str = ""
    coordinates: Coordinates
    variables: list[Variable] = Field(min_length=1)
    provenance: Provenance
    storage: Storage
    license: str = ""
    label_profiles: dict[str, LabelProfile | SplitProfile] = Field(default_factory=dict)

    @model_validator(mode="after")
    def unique_variables(self):
        names = [v.name for v in self.variables]
        if len(set(names)) != len(names) or set(names) & {
            "sample_id",
            "time",
            "split",
            "class",
            "x",
            "y",
        }:
            raise ValueError("variable and coordinate names must be unique")
        if any("/" in name or name in (".", "..") for name in names):
            raise ValueError("variable names must be root-level array names")
        for key, component in self.label_profiles.items():
            if key != component.profile:
                raise ValueError("label profile key must match its profile name")
            if isinstance(component, LabelProfile) and (
                "single-label" not in component.layouts
                or component.layouts["single-label"].dimensions
                != self.coordinates.sample_id.dimensions
            ):
                raise ValueError("classification profile must align with sample_id")
        return self
