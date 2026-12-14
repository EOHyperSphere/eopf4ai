"""Load packaged EOPF4AI definitions or user-supplied JSON files."""

import json
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path

MISSION_PROFILES = {"sen2l1c": "sen2l1c.json"}
GRID_CATALOGS = {"utm-10m": "utm-10m.json"}


def load_packaged_profile(name: str) -> dict:
    """Load a registered mission profile by name."""
    try:
        filename = MISSION_PROFILES[name]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"unknown mission profile: {name!r}") from exc
    return load_mission_profile(files("eopf4ai").joinpath("profiles", filename))


def load_packaged_grid_catalog(name: str) -> dict:
    """Load a registered grid catalog by name."""
    try:
        filename = GRID_CATALOGS[name]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"unknown grid catalog: {name!r}") from exc
    return load_grid_catalog(files("eopf4ai").joinpath("grids", filename))


def load_mission_profile(path: str | Traversable | None = None) -> dict:
    """Load the built-in Sentinel-2 L1C profile, or a supplied profile file."""
    source = (
        (Path(path) if isinstance(path, str) else path)
        if path is not None
        else files("eopf4ai").joinpath("profiles", "sen2l1c.json")
    )
    return json.loads(source.read_text(encoding="utf-8"))


def load_grid_catalog(path: str | Traversable | None = None) -> dict:
    """Load the built-in 10 m UTM catalog, or a supplied catalog file."""
    source = (
        (Path(path) if isinstance(path, str) else path)
        if path is not None
        else files("eopf4ai").joinpath("grids", "utm-10m.json")
    )
    return json.loads(source.read_text(encoding="utf-8"))
