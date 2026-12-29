"""Tests for python_version.py, with made-up version numbers."""

import unittest
from contextlib import redirect_stderr
from io import StringIO

import support  # noqa: F401 -- puts the skill's scripts on sys.path
import python_version


class CheckTest(unittest.TestCase):
    def test_exits_with_status_1_and_names_the_version_needed_on_python_3_10(self):
        stderr = StringIO()

        with redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
            python_version.check("review", (3, 10, 14, "final", 0))

        self.assertEqual(caught.exception.code, 1)
        self.assertIn("review: needs Python 3.11 or later", stderr.getvalue())
        self.assertIn("Python 3.10.14", stderr.getvalue())

    def test_returns_quietly_on_python_3_11(self):
        stderr = StringIO()

        with redirect_stderr(stderr):
            python_version.check("review", (3, 11, 0, "final", 0))

        self.assertEqual(stderr.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
