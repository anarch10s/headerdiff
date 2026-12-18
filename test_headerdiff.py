import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class HeaderdiffTests(unittest.TestCase):
    def invoke(self, old, new, *options):
        with tempfile.TemporaryDirectory() as root:
            paths = [Path(root) / name for name in ("before", "after")]
            paths[0].write_bytes(old)
            paths[1].write_bytes(new)
            return subprocess.run([sys.executable, str(ROOT / "headerdiff.py"), *map(str, paths),
                                   *options], capture_output=True, text=True)

    def test_case_insensitive_and_repeated_values(self):
        a = b"HTTP/2 200\r\nVary: A\r\nVary: B\r\n\r\n"
        b = b"HTTP/2 200\nvary: A\nvary: B\n\nbody not parsed"
        self.assertEqual(self.invoke(a, b).returncode, 0)
        r = self.invoke(a, b.replace(b"vary: B", b"vary: C"), "--json")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["headers"][0]["after_count"], 2)

    def test_values_do_not_include_cookies(self):
        a = b"Cache-Control: private\nSet-Cookie: secret-one\nX-Other: hidden-one"
        b = b"Cache-Control: public\nSet-Cookie: secret-two\nX-Other: hidden-two"
        masked = self.invoke(a, b)
        self.assertNotIn("private", masked.stdout)
        shown = self.invoke(a, b, "--json", "--values")
        self.assertEqual(shown.returncode, 1)
        self.assertNotIn("secret", shown.stdout)
        self.assertNotIn("hidden", shown.stdout)
        self.assertEqual(json.loads(shown.stdout)["headers"][0]["after"], ["public"])

    def test_status_change(self):
        result = self.invoke(b"HTTP/1.1 200 OK\n", b"HTTP/1.1 503 Down\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("status: 200 -> 503", result.stdout)

    def test_invalid_input_is_not_echoed(self):
        for data in (b"invalid-hidden-line", b"X: value\n continuation-hidden", b"X:\x00", b"x" * 262145):
            with self.subTest(size=len(data)):
                result = self.invoke(b"X: 1", data)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("hidden", result.stderr)
                self.assertFalse(result.stdout)
