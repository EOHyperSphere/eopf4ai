"""Tests for the command-line interface."""

import io
import json
import runpy
import tempfile
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from eopf4ai.cli import main
from tests.support import item_data


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.store = self.directory / "cube.zarr"
        self.item = self.directory / "item.json"
        self.item.write_text(json.dumps(item_data()), encoding="utf-8")

    def run_cli(self, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch("sys.argv", ["eopf4ai", *map(str, args)]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = main()
        return status, stdout.getvalue() + stderr.getvalue()

    def test_validate_store_resolves_profile_and_zone(self):
        with patch("eopf4ai.cli.validate_store") as validate:
            status, output = self.run_cli(
                ["zarr", self.store, "--product-profile", "sen2l1c", "--utm-zone", "32N"]
            )
        self.assertEqual(status, 0)
        self.assertIn("zarr: valid", output)
        path, profile = validate.call_args.args
        self.assertEqual(path, self.store)
        self.assertEqual(profile.profile, "sen2l1c-utm-10m")
        self.assertEqual(profile.grid.epsg, 32632)

    def test_stac_passes_item_with_self_href_to_validator(self):
        with patch("eopf4ai.cli.validate_stac") as validate:
            status, output = self.run_cli(["stac", self.item])
        self.assertEqual(status, 0)
        self.assertIn("stac: valid", output)
        item = validate.call_args.args[0]
        self.assertEqual(item.get_self_href(), str(self.item.resolve()))
        self.assertEqual(validate.call_args.kwargs["variant"], "utm")
        self.assertEqual(
            item.assets["zarr"].get_absolute_href(),
            str(self.directory / "data" / "sen2l1c_utm32n.zarr"),
        )

    def test_healpix_flag_selects_variant(self):
        with patch("eopf4ai.cli.validate_stac") as validate:
            status, _ = self.run_cli(["stac", self.item, "--healpix"])
        self.assertEqual(status, 0)
        self.assertEqual(validate.call_args.kwargs["variant"], "healpix")

    def test_healpix_store_uses_level_19(self):
        with patch("eopf4ai.cli.validate_store") as validate:
            status, _ = self.run_cli(
                ["zarr", self.store, "--product-profile", "sen2l1c-healpix", "--healpix"]
            )
        self.assertEqual(status, 0)
        self.assertEqual(validate.call_args.args[1].grid.level, 19)

    def test_stac_reports_validation_failure(self):
        with patch(
            "eopf4ai.cli.validate_stac", side_effect=ValueError("subset exceeds")
        ):
            status, output = self.run_cli(["stac", self.item])
        self.assertEqual(status, 1)
        self.assertIn("subset exceeds", output)

    def test_store_requires_product_and_zone(self):
        for options in (
            [],
            ["--product-profile", "sen2l1c"],
            ["--utm-zone", "32N"],
        ):
            with self.subTest(options=options), self.assertRaises(SystemExit) as error:
                self.run_cli(["zarr", self.store, *options])
            self.assertEqual(error.exception.code, 2)

    def test_invalid_product_or_zone_is_reported(self):
        for product, zone, message in (
            ("invalid", "32N", "unknown product profile"),
            ("sen2l1c", "99N", "UTM zone"),
        ):
            with self.subTest(product=product, zone=zone):
                status, output = self.run_cli(
                    [
                        "zarr",
                        self.store,
                        "--product-profile",
                        product,
                        "--utm-zone",
                        zone,
                    ]
                )
                self.assertEqual(status, 1)
                self.assertIn(message, output)

    def test_module_entrypoint_returns_failure_status(self):
        args = [
            "eopf4ai",
            "zarr",
            str(self.store),
            "--product-profile",
            "invalid",
            "--utm-zone",
            "32N",
        ]
        with (
            patch("sys.argv", args),
            redirect_stderr(io.StringIO()) as stderr,
            warnings.catch_warnings(),
            self.assertRaises(SystemExit) as result,
        ):
            warnings.filterwarnings("ignore", category=RuntimeWarning, module="runpy")
            runpy.run_module("eopf4ai.cli", run_name="__main__")
        self.assertEqual(result.exception.code, 1)
        self.assertIn("unknown product profile", stderr.getvalue())
