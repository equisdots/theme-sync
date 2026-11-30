from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from themesync.core import Env
from themesync.targets import nvim


BASE16 = {"color%d" % i: "#%02x%02x%02x" % (i * 16, i * 16, i * 16) for i in range(16)}


def palette(slug: str) -> dict:
    return {
        "name": slug,
        "slug": slug,
        "background": "#000000",
        "foreground": "#ffffff",
        "base16": BASE16,
    }


class NvimTargetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.nvim = self.root / nvim.NVIM_REL
        (self.nvim / "lua/themes").mkdir(parents=True)
        (self.nvim / "lua/config").mkdir(parents=True)

    def make_env(self, palettes=None) -> Env:
        palettes = palettes or [palette("x")]
        return Env(
            home=self.root,
            palettes_dir=self.root / "palettes",
            settings_path=self.root / "settings.json",
            slug=palettes[0]["slug"],
            palettes=palettes,
            palette=palettes[0],
        )

    def lua_files(self) -> list:
        return [
            self.nvim / "lua/themes/palettes.lua",
            self.nvim / "lua/config/theme.lua",
        ]

    def assert_valid_lua(self) -> None:
        luac = shutil.which("luac")
        if not luac:
            self.skipTest("luac not installed")
        for path in self.lua_files():
            result = subprocess.run(
                [luac, "-p", str(path)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, "%s: %s" % (path, result.stderr))

    def test_not_available_without_nvim_dirs(self) -> None:
        empty = Env(
            home=self.root / "empty",
            palettes_dir=self.root / "palettes",
            settings_path=self.root / "settings.json",
            slug="x",
            palettes=[],
            palette={},
        )
        self.assertFalse(nvim.available(empty))

    def test_numeric_and_hyphenated_slugs_are_quoted_lua_keys(self) -> None:
        env = self.make_env([palette("3024"), palette("atelier-dune")])

        nvim.apply(env)

        palettes_lua = (self.nvim / "lua/themes/palettes.lua").read_text()
        self.assertIn('  ["3024"] = {', palettes_lua)
        self.assertIn('  ["atelier-dune"] = {', palettes_lua)
        self.assertNotIn("  3024 = {", palettes_lua)
        self.assert_valid_lua()

    def test_slug_and_colour_values_are_escaped(self) -> None:
        pal = palette('weird"slug')
        pal["base16"] = dict(BASE16, color0='#000000"; os.exit() --')
        env = self.make_env([pal])

        nvim.apply(env)

        palettes_lua = (self.nvim / "lua/themes/palettes.lua").read_text()
        self.assertIn('["weird\\"slug"]', palettes_lua)
        self.assertIn('color0 = "#000000\\"; os.exit() --"', palettes_lua)
        self.assert_valid_lua()

    def test_theme_bootstrap_is_generated_and_valid(self) -> None:
        nvim.apply(self.make_env())

        theme_lua = (self.nvim / "lua/config/theme.lua").read_text()
        self.assertIn("require(\"themes\").apply(vim.g.theme)", theme_lua)
        self.assert_valid_lua()


if __name__ == "__main__":
    unittest.main()
