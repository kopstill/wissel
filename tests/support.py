"""Shared setup for the tests: importing this module makes the skill's scripts importable."""

import os
import sys

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "wissel-review", "scripts")

if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
