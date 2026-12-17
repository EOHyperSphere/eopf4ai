"""Validate STAC Items and local Zarr stores."""

import argparse
import sys
from pathlib import Path

import pystac

from .healpix_store import load_healpix_cube_profile
from .store import load_cube_profile
from .validation import validate_stac, validate_store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    stac = sub.add_parser(
        "stac", help="validate a STAC Item and EOPF4AI subset extension"
    )
    stac.add_argument("file", type=Path)
    stac.add_argument(
        "--healpix",
        action="store_true",
        help="validate as a HEALPix item (without this flag, validate as UTM)",
    )
    store = sub.add_parser(
        "zarr", help="validate a local Zarr v3 store against a cube profile"
    )
    store.add_argument(
        "--healpix",
        action="store_true",
        help="use a HEALPix store (without this flag, use a UTM store)",
    )
    store.add_argument("store", type=Path)
    store.add_argument("--product-profile", required=True, help="product profile name")
    store.add_argument("--utm-zone", required=False, help="UTM zone, for example 32N")
    args = parser.parse_args()
    if args.command == "zarr" and not args.healpix and not args.utm_zone:
        parser.error("--utm-zone is required for UTM stores")
    try:
        if args.command == "stac":
            item = pystac.read_file(str(args.file.resolve()))
            validate_stac(item, variant="healpix" if args.healpix else "utm")
        else:
            if args.healpix:
                profile = load_healpix_cube_profile(args.mission_profile)
            else:
                profile = load_cube_profile(args.mission_profile, args.utm_zone)
            validate_store(args.store, profile)
        print(f"{args.command}: valid")
    except Exception as exc:
        print(f"{args.command}: validation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
