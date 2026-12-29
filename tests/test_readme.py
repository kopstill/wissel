"""Checks that the examples in the README work with the scripts."""

import os
import re
import tempfile
import unittest
from unittest import mock

import support  # noqa: F401 -- puts the skill's scripts on sys.path
import agents
import config

README = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md")


def toml_block(section):
    """Return the first TOML code block under the README's level-2 heading `section`."""
    with open(README, encoding="utf-8") as f:
        text = f.read()
    _, found, rest = text.partition(f"\n## {section}\n")
    if not found:
        raise AssertionError(f"README.md has no section '## {section}'")
    body = rest.split("\n## ", 1)[0]
    match = re.search(r"^```toml\n(.*?)^```$", body, re.DOTALL | re.MULTILINE)
    if not match:
        raise AssertionError(f"README.md has no TOML block under '## {section}'")
    return match.group(1)


class ConfigurationExampleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = os.path.realpath(tmp.name)
        environment = mock.patch.dict(os.environ, {"HOME": self.home})
        environment.start()
        self.addCleanup(environment.stop)

    def test_config_reads_every_setting_in_the_example(self):
        path = os.path.join(self.home, "config.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(toml_block("Configuration"))

        loaded = config.load(path, {name: agent.efforts for name, agent in agents.AGENTS.items()})

        self.assertEqual(loaded.reviewers, ("agy", "claude"))
        self.assertEqual(loaded.model_and_effort("claude", "regular"), ("opus", "high"))
        self.assertEqual(loaded.model_and_effort("claude", "high-risk"), ("fable", "xhigh"))
        self.assertEqual(loaded.model_and_effort("agy", "regular"), ("gemini-4-neon-high", None))
        self.assertEqual(loaded.model_and_effort("agy", "high-risk"), ("gemini-4-neon-xhigh", None))
        self.assertEqual(loaded.reviewer_rules, (os.path.join(self.home, "rules/review.md"),))
        self.assertEqual(loaded.implementer_rules, (os.path.join(self.home, "rules/engineering.md"),
                                                    os.path.join(self.home, "rules/writing.md")))
        self.assertEqual(loaded.reply_language, "Simplified Chinese")


if __name__ == "__main__":
    unittest.main()
