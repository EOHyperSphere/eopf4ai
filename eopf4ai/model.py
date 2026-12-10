"""First draft of a Sentinel-2 L1C, 10 m UTM cube description."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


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
    dtype: Literal["int16", "int8"] = Field(description="Stored Zarr array dtype")
    scale_factor: float | None = None
    add_offset: float | None = None
    nodata: int | float | None = None


class Variable(StrictModel):
    name: str = Field(min_length=1)
    path: str = Field(min_length=1, description="Relative Zarr array path")
    kind: Literal["reflectance", "categorical", "quality"]
    dimensions: tuple[Literal["time"], Literal["y"], Literal["x"]] = ("time", "y", "x")
    encoding: ArrayEncoding
    source_resolution_m: Literal[10, 20, 60] | None
    resampling_method: Literal["none", "bilinear", "nearest", ""]
    units: str = ""
    description: str = ""

    @model_validator(mode="after")
    def check_resampling(self):
        if self.source_resolution_m == 10 and self.resampling_method not in (
            "none",
            "",
        ):
            raise ValueError("10 m variables must not declare upsampling")
        if self.source_resolution_m in (20, 60) and self.resampling_method == "none":
            raise ValueError(
                "coarser variables require resampling or an unknown method"
            )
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
            and self.source_resolution_m in (20, 60)
            and self.resampling_method != "bilinear"
        ):
            raise ValueError("coarser reflectance must use bilinear interpolation")
        if self.kind == "categorical" and self.encoding.dtype != "int8":
            raise ValueError("classification must use int8 storage")
        if (
            self.kind == "categorical"
            and self.source_resolution_m != 10
            and self.resampling_method != "nearest"
        ):
            raise ValueError("classification must use nearest-neighbour interpolation")
        return self


class Storage(StrictModel):
    format: Literal["zarr"] = "zarr"
    zarr_format: Literal[3] = 3
    # Empty values are deliberately undecided; this is not a Zarr metadata object.
    chunks: tuple[int, int, int] | None = None
    shards: tuple[int, int, int] | None = None
    codecs: list[dict] = Field(default_factory=list)
    fill_policy: str = ""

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
    source_products: list[str] = Field(default_factory=list)
    processing_software: str = ""
    processing_version: str = ""
    overlap_policy: str = ""
    nodata_handling: str = ""


class Coordinate(StrictModel):
    path: str = Field(min_length=1, description="Relative Zarr array path")
    dimensions: tuple[Literal["time"]] = ("time",)
    dtype: Literal["datetime", "string"]


class Coordinates(StrictModel):
    time: Coordinate
    tile_id: Coordinate

    @model_validator(mode="after")
    def check_types(self):
        if self.time.dtype != "datetime" or self.tile_id.dtype != "string":
            raise ValueError("time must be datetime and tile_id must be string")
        return self


class Cube(StrictModel):
    model_version: Literal["0.1.0"] = "0.1.0"
    profile: Literal["sen2l1c-utm-10m"] = "sen2l1c-utm-10m"
    id: str = Field(min_length=1)
    title: str = ""
    grid: Grid
    time_semantics: str = ""
    coordinates: Coordinates
    variables: list[Variable] = Field(min_length=1)
    provenance: Provenance
    storage: Storage
    license: str = ""

    @model_validator(mode="after")
    def unique_variables(self):
        names = [v.name for v in self.variables]
        paths = [v.path for v in self.variables] + [
            self.coordinates.time.path,
            self.coordinates.tile_id.path,
        ]
        if len(set(names)) != len(names) or len(set(paths)) != len(paths):
            raise ValueError("variable names and all array paths must be unique")
        for path in paths:
            if path.startswith("/") or any(
                p in ("", ".", "..") for p in path.split("/")
            ):
                raise ValueError(
                    "array paths must be relative and contain no empty, . or .. segments"
                )
        return self
