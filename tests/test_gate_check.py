"""Pruebas de la interfaz pública en procesos independientes."""

import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "gate_check.py"
BASE = ("margin", "--price", "100", "--tasks", "100", "--drafts", "2", "--draft-cost", ".2")


def png(width=1200, height=630):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, height)


def jpeg(width=1200, height=630, marker=0xC0):
    return b"\xff\xd8\xff" + struct.pack(">BHBHHBBBB", marker, 11, 8, height, width, 1, 1, 17, 0)


class CommandTest(unittest.TestCase):
    def cli(self, code, *args):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *map(str, args)],
            capture_output=True, encoding="utf-8",
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )
        self.assertEqual(result.returncode, code, (args, result.stdout, result.stderr))
        self.assertNotIn("Traceback", result.stderr)
        if code == 2:
            self.assertTrue(result.stderr.strip())
            self.assertFalse(result.stdout)
        else:
            self.assertFalse(result.stderr)
        return result.stdout


class Calculations(CommandTest):
    def test_version(self):
        for flag in ("-V", "--version"):
            self.assertEqual(self.cli(0, flag).strip(), "gate-check 1.0.0")

    def test_required(self):
        for args in [(), ("chain",), ("margin",), ("og",)]:
            with self.subTest(args=args):
                self.cli(2, *args)

    def test_chain_defaults(self):
        out = self.cli(0, "chain", "--p", ".9")
        for line in ("p = 90.00%", "raw_chain = 34.87%", "p_eff = 98.83%",
                     "rescued_chain = 88.89%", "expected_calls = 1.0981x"):
            self.assertIn(line, out)

    def test_chain_at_threshold_and_below(self):
        for p, code in [(".8", 0), (".79999", 1)]:
            self.cli(code, "chain", "--p", p, "--steps", 1, "--retries", 0)

    def test_chain_no_detection(self):
        out = self.cli(1, "chain", "--p", ".9", "--catch", 0)
        self.assertIn("rescued_chain = 34.87%", out)
        self.assertIn("expected_calls = 1.0000x", out)

    def test_chain_perfect(self):
        self.assertIn("100.00%", self.cli(0, "chain", "--p", 1))

    def test_chain_retries(self):
        out = self.cli(1, "chain", "--p", ".5", "--steps", 1, "--catch", 1, "--retries", 1)
        self.assertIn("p_eff = 75.00%", out)
        self.assertIn("expected_calls = 1.5000x", out)
        self.assertIn("2.0000x", self.cli(0, "chain", "--p", ".5", "--catch", 1, "--retries", 10000))

    def test_chain_invalid(self):
        for flag, values in [("--p", [0, -1, 1.01, "nan"]), ("--steps", [0, -1, ".5"]),
                             ("--catch", [-.1, 1.1]), ("--retries", [-1, "1.2"])]:
            for value in values:
                with self.subTest(flag=flag, value=value):
                    self.cli(2, "chain", "--p", ".9", flag, value)

    def test_margin_defaults(self):
        out = self.cli(0, *BASE, "--drafts", 2.5, "--draft-cost", .12)
        for part in ("(rev_per_task) = 1.0000", "(cost_per_task) = 0.3400",
                     "(margin) = 66.00%", "(max_drafts) = 3.8333"):
            self.assertIn(part, out)

    def test_margin_threshold(self):
        self.cli(0, *BASE, "--fixed-cost", ".1")
        self.cli(1, *BASE, "--fixed-cost", ".10001")
        self.cli(1, *BASE, "--target", ".6")
        self.cli(0, *BASE, "--target", 0, "--fixed-cost", ".6")

    def test_margin_free_drafts(self):
        self.assertIn("sin límite", self.cli(0, *BASE, "--draft-cost", 0))
        self.assertIn("inviable", self.cli(1, *BASE, "--draft-cost", 0, "--fixed-cost", 2))

    def test_margin_invalid(self):
        for flag, values in [("--price", [0, -1, "inf"]), ("--tasks", [0, -1, "1.2"]),
                             ("--drafts", [.99, "nan"]), ("--draft-cost", [-.01]),
                             ("--fixed-cost", [-.01]), ("--target", [-.01, 1])]:
            for value in values:
                with self.subTest(flag=flag, value=value):
                    self.cli(2, *BASE, flag, value)


class Images(CommandTest):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def image(self, code, data, name="portada.png"):
        path = self.root / name
        path.write_bytes(data)
        return self.cli(code, "og", path)

    def test_png(self):
        for height in (630, 627):
            self.assertIn(f"1200x{height}", self.image(0, png(height=height)))

    def test_jpeg(self):
        self.assertIn("1200x630", self.image(0, jpeg(), "foto.jpg"))
        progressive = jpeg(height=627, marker=0xC2)
        # APP1 contiene un falso marcador SOF. Se debe saltar el segmento completo.
        data = progressive[:2] + b"\xff\xe1\x00\x06\xff\xc0xx\xff" + progressive[2:]
        self.assertIn("1200x627", self.image(0, data, "foto.jpeg"))

    def test_dimensions(self):
        for data in (png(630, 1200), jpeg(1200, 628), png(1199, 627)):
            self.image(1, data)

    def test_size(self):
        self.image(0, png().ljust(300 * 1024 - 1, b"\0"))
        self.image(1, png().ljust(300 * 1024, b"\0"))
        self.image(1, jpeg().ljust(300 * 1024 + 1, b"\0"))

    def test_svg(self):
        self.image(1, png(), "foto.SVG")
        self.image(1, b"  <svg/>")
        self.image(1, b"\xef\xbb\xbf\n<?xml version='1.0'?><svg/>", "foto.jpg")

    def test_missing_or_directory(self):
        self.cli(2, "og", self.root / "inexistente.png")
        self.cli(2, "og", self.root)

    def test_bad_headers(self):
        for data in (b"", b"GIF89a", png()[:23], png().replace(b"IHDR", b"IDAT"),
                     b"\xff\xd8\xff", b"\xff\xd8\xff\xe0\x00\x00", jpeg()[:8],
                     jpeg(marker=0xC4), b"\xff\xd8\xff\xda" + jpeg()[2:]):
            self.image(2, data)


if __name__ == "__main__":
    unittest.main()
