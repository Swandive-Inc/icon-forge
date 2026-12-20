"""Offline regression tests. Run with python3 -B scripts/test_styles.py."""
import contextlib
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import icon_forge as forge


class Styles(unittest.TestCase):
    def setUp(self):
        self.messages = io.StringIO()
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(contextlib.redirect_stderr(self.messages))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def convert(self, elements, style="solid"):
        svg = forge.styled(forge.build("test", elements), style, "test")
        root = forge.safe_tree(svg)
        errors, warnings = forge.inspect_svg(root)
        self.assertFalse(errors)
        self.assertLessEqual(warnings, {"ink outside 2..22 safe area"})
        self.assertEqual(forge.styled(svg, style, "test"), svg)
        return root

    def test_preserve_line(self):
        svg = forge.show("map-pin-check")
        self.assertEqual(forge.styled(svg, "line", "pin"), svg)

    def test_details_and_transforms(self):
        elements = [{"icon": "check", "scale": .5, "translate": [6, 6]},
                    {"circle": [12, 12, 9]}]
        root = self.convert(elements)
        self.assertEqual(root.find("mask")[0].tag, "circle")
        self.assertEqual(root.find("mask/g/path").get("stroke"), "black")
        self.assertEqual(root.find("mask/g").get("stroke-width"), "4")
        for style in ("duotone", "solid-duotone"):
            root = self.convert(elements, style)
            self.assertEqual(root.find("circle").get("fill"), "currentColor")
            self.assertIsNone(root.find("g/path").get("fill"))

    def test_no_chords(self):
        for style in forge.STYLES[1:]:
            for icon in ("nfc", "check", "loader-circle"):
                root = self.convert([{"icon": icon}], style)
                self.assertTrue(all(n.get("fill", "none") == "none" for n in root.iter()))
        self.assertIn("no closed area", self.messages.getvalue())
        self.assertIn("using strokes only", self.messages.getvalue())

    def test_interrupted_bodies(self):
        spec = Path(__file__).resolve().parents[1] / "examples/specs/cat-check-a.json"
        for elements, detail in ((json.loads(spec.read_text())["elements"], "line"),
                                 ([{"icon": "map-pin-check"}], "circle")):
            duo = self.convert(elements, "duotone")
            self.assertEqual(duo.find(".//path").get("fill-opacity"), ".34")
            solid = self.convert(elements)
            mask = solid.find("mask")
            self.assertEqual(mask.find(".//path").get("fill"), "white")
            self.assertEqual(mask.find(".//" + detail).get("stroke"), "black")
            halo, check = list(mask.iter("path"))[-2:]
            self.assertEqual(halo.get("d"), check.get("d"))
            self.assertEqual((halo.get("stroke"), check.get("stroke")), ("black", "white"))
            self.assertGreater(float(halo.get("stroke-width")), float(check.get("stroke-width")))
            muted = self.convert(elements, "solid-duotone")
            body, check = muted.iter("path")
            self.assertEqual(body.get("fill"), "currentColor")
            self.assertEqual(body.get("opacity"), ".46")
            for mark in (check, muted.find(".//" + detail)):
                self.assertIsNone(mark.get("opacity"))
                self.assertEqual(mark.get("stroke"), "currentColor")
        self.assertIn("filling across a gap", self.messages.getvalue())

    def test_small_gap_in_single_outline(self):
        root = self.convert([{"path": "M4 4H20V20H4V5"}])
        self.assertEqual(root.find("path").get("fill"), "currentColor")

    def test_overlaps_and_compound(self):
        root = self.convert([{"circle": [9, 12, 6]}, {"circle": [15, 12, 6]}])
        self.assertIsNone(root.find("circle").get("fill"))
        self.assertIn("overlapping", self.messages.getvalue())
        self.convert([{"path": "M4 4h5v5zM12 12l5 5"}])
        self.assertIn("compound path", self.messages.getvalue())

    def test_grouped_fallback(self):
        for mode in ("duotone", "solid-duotone"):
            for name, tag, count in (("hash", "line", 4), ("banknote", "rect", 1)):
                root = forge.safe_tree(forge.styled(forge.show(name), mode, name))
                rim, = root.findall(".//*[@opacity]")
                self.assertEqual((rim.tag, rim.get("opacity")), ("g", ".24"))
                self.assertEqual(len(rim.findall(tag)), count)
                self.assertEqual(len(root.findall(tag)), count)
                self.assertGreater(float(rim.find(tag).get("stroke-width")),
                                   float(root.find(tag).get("stroke-width", "2")))

    def test_export_mask_suffix(self):
        with tempfile.TemporaryDirectory() as folder:
            ids = []
            for suffix in ("left", "right", "left"):
                with patch("sys.argv", ["forge", "export", "camera", "--style", "solid",
                                        "--mask-suffix", suffix, "--to", folder, "--force"]):
                    self.assertIsNone(forge.main())
                svg = (Path(folder) / "camera.svg").read_text()
                root = forge.safe_tree(svg)
                ids.append(root.find("mask").get("id"))
                self.assertEqual(root.find("rect").get("mask"), f"url(#{ids[-1]})")
                self.assertNotIn(ids[-1], forge.react(svg, "Camera"))
            self.assertNotEqual(ids[0], ids[1])
            self.assertEqual(ids[0], ids[2])

    def test_skip_unconvertible_comparison(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "already-styled.svg"
            source.write_text(forge.styled(forge.show("camera"), "solid", "camera"))
            target = Path(folder) / "sheet.html"
            args = ["forge", "sheet", "--styles", "all", "--out", str(target), str(source)]
            with patch("sys.argv", args):
                self.assertEqual(forge.main(), 1)
            self.assertFalse(target.exists())
            self.messages.truncate(0)
            self.messages.seek(0)
            with patch("sys.argv", args + ["hash"]):
                self.assertIsNone(forge.main())
            self.assertIn("warning: skipping", self.messages.getvalue())
            self.assertIn("hash", target.read_text())
            self.assertNotIn(source.stem, target.read_text())

    def test_mask_scope(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            target = Path(folder) / "review.html"
            with patch("sys.argv", ["forge", "sheet", "camera", "camera", "--style", "solid",
                                    "--out", str(target)]):
                self.assertIsNone(forge.main())
            page = target.read_text()
            ids = re.findall('id="(forge-[^"]+)"', page)
            self.assertEqual(len(set(ids)), 12)
            self.assertEqual(ids, re.findall(r'mask="url\(#([^)]+)\)"', page))

    def test_invalid_inputs(self):
        solid = forge.styled(forge.show("camera"), "solid", "camera")
        with self.assertRaisesRegex(ValueError, "original line"):
            forge.styled(solid, "duotone", "camera")
        with self.assertRaisesRegex(ValueError, "unsupported SVG attribute"):
            forge.safe_tree(solid.replace("url(#", "url(https://example.invalid/#"))
        root = self.convert([{"rect": [4, 4, 16, 16, 2]}], "duotone")
        root.find("rect").set("fill-opacity", "2")
        self.assertIn("invalid fill-opacity", forge.inspect_svg(root)[0])


if __name__ == "__main__":
    unittest.main()
