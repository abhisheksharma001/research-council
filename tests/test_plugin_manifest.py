"""S-92: plugin.json carries what the plugin directory reads, and the listing icon is real.

`claude plugin validate` is the authoritative check and CI installs nothing, so these tests pin
the parts of its verdict that a file can show: only keys Claude Code reads, links that parse,
and a square PNG of the accepted size that the mascot source still produces.
"""
import json
import shutil
import struct
import sys
import unittest
import zlib
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mascot_gif  # noqa: E402
import mascot_icon  # noqa: E402

PLUGIN = ROOT / ".claude-plugin" / "plugin.json"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
# Top-level keys Claude Code reads (plugin manifest reference, read 2026-12-27). An unrecognised
# key is stripped at load time without an error, so a typo here would ship as a missing field.
MANIFEST_KEYS = {
    "$schema", "name", "displayName", "version", "description", "author", "homepage",
    "repository", "license", "keywords", "metadata", "icon", "documentationUrl", "supportUrl",
    "privacyPolicyUrl", "termsOfServiceUrl", "defaultEnabled", "engines", "dependencies",
    "network", "userConfig", "types", "channels", "skills", "commands", "agents", "hooks",
    "mcpServers", "lspServers", "outputStyles", "workflows", "experimental"}
LISTING_ONLY = {"icon", "documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl"}


def png_header(data):
    """(width, height, bit depth, colour type) of a PNG, or raise."""
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    return struct.unpack(">IIBB", data[16:26])


def png_rows(data):
    """Unfiltered RGB rows of a PNG written by mascot_icon (filter 0 on every line)."""
    width, height, _, _ = png_header(data)
    pos, idat = 8, b""
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        if kind == b"IDAT":
            idat += data[pos + 8:pos + 8 + length]
        pos += 12 + length
    raw = zlib.decompress(idat)
    stride = 1 + width * 3
    return [raw[i * stride + 1:(i + 1) * stride] for i in range(height)]


def frames(phase="found"):
    """A 64x48 dump with one frame: colour 1 everywhere except colour 2 in the top-left cell."""
    rows = [",".join(["2" if (x, y) == (0, 0) else "1" for x in range(64)]) for y in range(48)]
    return {"w": 64, "h": 48, "step_ms": 105, "palette": ["#101010", "#aabbcc", "#ff0000"],
            "frames": [{"phase": "idle", "rows": [",".join(["0"] * 64)] * 48},
                       {"phase": phase, "rows": rows}]}


class Manifest(unittest.TestCase):
    def setUp(self):
        self.plugin = json.loads(PLUGIN.read_text())

    def test_every_top_level_key_is_one_claude_code_reads(self):
        self.assertEqual(set(self.plugin) - MANIFEST_KEYS, set())

    def test_listing_links_parse_and_point_at_this_repository(self):
        for key in ("homepage", "repository"):
            url = urlparse(self.plugin[key])
            self.assertEqual((url.scheme, url.netloc), ("https", "github.com"), key)
            self.assertTrue(url.path.startswith("/abhisheksharma001/research-council"), key)

    def test_keywords_are_distinct_lowercase_tags(self):
        words = self.plugin["keywords"]
        self.assertGreaterEqual(len(words), 3)
        self.assertEqual(len(words), len(set(words)))
        for word in words:
            self.assertRegex(word, r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_icon_is_a_relative_path_to_a_file_inside_the_plugin(self):
        icon = self.plugin["icon"]
        self.assertTrue(icon.startswith("./"), icon)
        self.assertNotIn("..", icon)
        self.assertTrue((ROOT / icon).is_file(), icon)

    def test_listing_fields_stay_out_of_the_marketplace_entry(self):
        """The directory reads them from plugin.json only; in an entry they are unknown fields."""
        entry = json.loads(MARKETPLACE.read_text())["plugins"][0]
        self.assertEqual(set(entry) & LISTING_ONLY, set())


class Release(unittest.TestCase):
    """S-95: Claude Code keeps an install on its cached copy until the version string changes,
    so the string, the README's Status line and the update commands have to agree."""

    def setUp(self):
        self.version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"]
        self.readme = (ROOT / "README.md").read_text(encoding="utf-8")

    def test_version_is_three_numbers_and_past_the_september_pin(self):
        parts = self.version.split(".")
        self.assertEqual(len(parts), 3, self.version)
        self.assertTrue(all(part.isdigit() for part in parts), self.version)
        self.assertGreater(tuple(int(part) for part in parts), (0, 2, 0))

    def test_readme_status_names_the_manifest_version(self):
        status = [line for line in self.readme.splitlines() if line.startswith("Status:")]
        self.assertEqual(len(status), 1, status)
        self.assertIn(f"version {self.version},", status[0])

    def test_readme_tells_an_installed_user_how_to_update(self):
        self.assertIn("claude plugin marketplace update research-council\n", self.readme)
        self.assertIn("claude plugin update research-council@research-council\n", self.readme)


class Icon(unittest.TestCase):
    def setUp(self):
        self.data = (ROOT / json.loads(PLUGIN.read_text())["icon"]).read_bytes()

    def test_committed_icon_is_a_square_png_the_directory_accepts(self):
        width, height, depth, colour = png_header(self.data)
        self.assertEqual(width, height)
        self.assertTrue(512 <= width <= 2048, width)
        self.assertEqual((depth, colour), (8, 2))
        self.assertLess(len(self.data), 2 * 1024 * 1024)

    def test_frame_is_scaled_eight_times_and_centred_on_its_background(self):
        rows = png_rows(mascot_icon.icon_png(frames()))
        self.assertEqual((len(rows), {len(r) for r in rows}), (512, {512 * 3}))
        background, body, corner = bytes.fromhex("101010"), bytes.fromhex("aabbcc"), bytes.fromhex("ff0000")
        self.assertEqual(rows[63], background * 512)
        self.assertEqual(rows[64], corner * 8 + body * 504)
        self.assertEqual(rows[71], corner * 8 + body * 504)
        self.assertEqual(rows[72], body * 512)
        self.assertEqual(rows[447], body * 512)
        self.assertEqual(rows[448], background * 512)

    def test_same_frames_give_the_same_bytes(self):
        self.assertEqual(mascot_icon.icon_png(frames()), mascot_icon.icon_png(frames()))

    def test_a_dump_without_the_key_phase_is_refused(self):
        with self.assertRaises(RuntimeError):
            mascot_icon.icon_png(frames(phase="dig"))

    def test_a_grid_that_does_not_fit_the_square_is_refused(self):
        data = frames()
        data["w"] = 60
        with self.assertRaises(RuntimeError):
            mascot_icon.icon_png(data)

    @unittest.skipUnless(shutil.which("node"), "node is only needed to regenerate the icon")
    def test_committed_icon_is_what_the_mascot_source_draws(self):
        self.assertEqual(mascot_icon.icon_png(mascot_gif.frames_from_node()), self.data)


if __name__ == "__main__":
    unittest.main()
