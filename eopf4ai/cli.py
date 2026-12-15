"""Validate STAC Items and local Zarr stores."""

import argparse
import json
import sys
from pathlib import Path

from .model import Cube
from .validation import validate_stac, validate_store, validate_subset_bounds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    stac = sub.add_parser(
        "stac", help="validate a STAC Item and EOPF4AI subset extension"
    )
    stac.add_argument("file", type=Path)
    stac.add_argument(
        "--extensions",
        action="store_true",
        help="also validate other declared extensions (network required)",
    )
    stac.add_argument(
        "--healpix",
        action="store_true",
        help="validate as a HEALPix item (without this flag, validate as UTM)",
    )
    stac.add_argument("--store", type=Path, help="local store to check subset bounds")
    stac.add_argument(
        "--profile", type=Path, help="cube profile, required with --store"
    )
    store = sub.add_parser(
        "zarr", help="validate a local Zarr v3 store against a cube profile"
    )
    store.add_argument("store", type=Path)
    store.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "stac":
            data = json.loads(args.file.read_text())
            validate_stac(data, args.extensions, args.healpix)
            if bool(args.store) != bool(args.profile):
                raise ValueError("--store and --profile must be supplied together")
            if args.store:
                profile = Cube.model_validate_json(args.profile.read_text())
                validate_store(args.store, profile)
                validate_subset_bounds(data, args.store, profile)
        else:
            profile = Cube.model_validate_json(args.profile.read_text())
            validate_store(args.store, profile)
        print(f"{args.command}: valid")
    except Exception as exc:
        print(f"{args.command}: validation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
