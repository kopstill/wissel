"""Stop a command with a clear message when the Python running it is too old for the scripts.

The commands call this before they import anything else from this directory. So that an old
Python reaches the message instead of a syntax error or a missing module, this file imports
only sys and uses only syntax that Python 3.9 can parse.
"""

import sys

REQUIRED = (3, 11)  # tomllib, which reads the configuration, arrived in 3.11


def check(program, version=None):
    """Exit with status 1, saying which version is needed, if `version` is older than REQUIRED.

    `version` defaults to the running interpreter's sys.version_info.
    """
    if version is None:
        version = sys.version_info
    if tuple(version[:2]) >= REQUIRED:
        return
    needed = ".".join(str(part) for part in REQUIRED)
    running = ".".join(str(part) for part in version[:3])
    sys.stderr.write(f"{program}: needs Python {needed} or later, but {sys.executable} is Python {running}\n")
    sys.exit(1)
