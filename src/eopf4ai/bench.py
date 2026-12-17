"""Reusable label profile descriptions."""

from typing import Literal

from pydantic import Field

from .base import StrictModel


class LabelLayout(StrictModel):
    dimensions: tuple[str, ...] = Field(min_length=1)
    meaning: str = Field(min_length=1)


class LabelProfile(StrictModel):
    model_version: Literal["0.1.0"]
    profile: Literal["classification"]
    name: Literal["class"]
    task: Literal["classification"]
    value_kind: Literal["categorical"]
    layouts: dict[str, LabelLayout] = Field(min_length=1)
    attributes: dict[str, dict] = Field(default_factory=dict)


class SplitProfile(StrictModel):
    model_version: Literal["0.1.0"]
    profile: Literal["split"]
    name: Literal["split"]
    dimensions: tuple[Literal["sample_id"]]
    dtype: Literal["string"]
    required: Literal[False]
    description: str = Field(min_length=1)
    examples: list[str] = Field(min_length=1)
