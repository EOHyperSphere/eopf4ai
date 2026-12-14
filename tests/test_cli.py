"""Tests for the command-line interface."""

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from eopf4ai.cli import main
from tests.support import StoreFixture, item_data


class CliTests(StoreFixture):
    def test_cli_validates_store_and_stac_and_reports_missing_profile(self):
        profile_path = self.path.parent / "profile.json"
        profile_path.write_text(self.profile.model_dump_json())
        item_path = self.path.parent / "item.json"
        item_path.write_text(json.dumps(item_data()))
        commands = [
            (
                ["zarr", str(self.path), "--profile", str(profile_path)],
                0,
                "zarr: valid",
            ),
            (
                [
                    "stac",
                    str(item_path),
                    "--store",
                    str(self.path),
                    "--profile",
                    str(profile_path),
                ],
                0,
                "stac: valid",
            ),
            (
                ["stac", str(item_path), "--store", str(self.path)],
                1,
                "must be supplied together",
            ),
            (
                [
                    "zarr",
                    str(self.path),
                    "--profile",
                    str(profile_path.parent / "missing.json"),
                ],
                1,
                "validation failed",
            ),
        ]
        for args, code, message in commands:
            with self.subTest(args=args):
                stdout, stderr = io.StringIO(), io.StringIO()
                with (
                    patch("sys.argv", ["eopf4ai", *args]),
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    self.assertEqual(main(), code)
                self.assertIn(message, stdout.getvalue() + stderr.getvalue())
