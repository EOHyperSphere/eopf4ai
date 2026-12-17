"""Load packaged EOPF4AI definitions."""

import json
from importlib.resources import files

PRODUCT_PROFILES = {"sen2l1c": "sen2l1c.json", "sen2l1c-healpix": "sen2l1c-healpix.json"}
GRID_CATALOGS = {"utm-10m": "utm-10m.json", "healpix": "healpix.json"}
LABEL_PROFILES = {"classification": "classification.json", "split": "split.json"}


def load_packaged_product_profile(name: str) -> dict:
    """Load a registered product profile by name."""
    try:
        filename = PRODUCT_PROFILES[name]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"unknown product profile: {name!r}") from exc
    filepath = files("eopf4ai").joinpath("profiles", "products", filename)
    return json.loads(filepath.read_text(encoding="utf-8"))


def load_packaged_grid_catalog(name: str) -> dict:
    """Load a registered grid catalog by name."""
    try:
        filename = GRID_CATALOGS[name]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"unknown grid catalog: {name!r}") from exc
    filepath = files("eopf4ai").joinpath("profiles", "grids", filename)
    return json.loads(filepath.read_text(encoding="utf-8"))


def load_packaged_label_profile(name: str) -> dict:
    """Load a reusable label profile by task name."""
    try:
        filename = LABEL_PROFILES[name]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"unknown label profile: {name!r}") from exc
    filepath = files("eopf4ai").joinpath("profiles", "labels", filename)
    return json.loads(filepath.read_text(encoding="utf-8"))
