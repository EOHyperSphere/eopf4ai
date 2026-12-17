"""Load packaged EOPF4AI definitions."""

import json
from importlib.resources import files

MISSION_PROFILES = {"sen2l1c": "sen2l1c.json", "sen2l1c-healpix": "sen2l1c-healpix.json"}
GRID_CATALOGS = {"utm-10m": "utm-10m.json", "healpix": "healpix.json"}


def load_packaged_profile(name: str) -> dict:
    """Load a registered mission profile by name."""
    try:
        filename = MISSION_PROFILES[name]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"unknown mission profile: {name!r}") from exc
    filepath = files("eopf4ai").joinpath("profiles", filename)
    return json.loads(filepath.read_text(encoding="utf-8"))


def load_packaged_grid_catalog(name: str) -> dict:
    """Load a registered grid catalog by name."""
    try:
        filename = GRID_CATALOGS[name]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"unknown grid catalog: {name!r}") from exc
    filepath = files("eopf4ai").joinpath("grids", filename)
    return json.loads(filepath.read_text(encoding="utf-8"))
