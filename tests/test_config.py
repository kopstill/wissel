"""Tests for config.py, against configuration files in a temporary home directory."""

import os
import tempfile
import unittest
from unittest import mock

import support  # noqa: F401 -- puts the skill's scripts on sys.path
import config
import review

# Each supported agent and the effort levels its adapter sets, as the callers pass them.
SUPPORTED = {"agy": (), "claude": ("low", "medium", "high", "xhigh", "max"),
             "codex": ("low", "medium", "high", "xhigh", "max")}
ROLES = '[roles]\nreviewers = ["agy", "claude"]\n'


class ConfigTestCase(unittest.TestCase):
    """Runs each test with a temporary home directory and no XDG variables set."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = os.path.realpath(tmp.name)
        environment = mock.patch.dict(os.environ, {"HOME": self.home})
        environment.start()
        self.addCleanup(environment.stop)
        # patch.dict restores these on stop.
        os.environ.pop("XDG_CONFIG_HOME", None)

    def write(self, text, relative_path="config.toml"):
        path = os.path.join(self.home, relative_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def load(self, text):
        return config.load(self.write(text), SUPPORTED)

    def assert_refused(self, path, *fragments):
        """Assert that loading the file fails with a message naming the file and each fragment."""
        with self.assertRaises(config.ConfigError) as caught:
            config.load(path, SUPPORTED)
        message = str(caught.exception)
        for fragment in (path, *fragments):
            self.assertIn(fragment, message)


class LocationTest(ConfigTestCase):
    def test_reads_the_file_under_the_home_directory_when_xdg_config_home_is_unset(self):
        path = self.write(ROLES, ".config/wissel/config.toml")

        loaded = config.load(None, SUPPORTED)

        self.assertEqual(loaded.path, path)
        self.assertEqual(loaded.reviewers, ("agy", "claude"))

    def test_reads_the_file_under_the_home_directory_when_xdg_config_home_is_empty(self):
        os.environ["XDG_CONFIG_HOME"] = ""
        path = self.write(ROLES, ".config/wissel/config.toml")

        self.assertEqual(config.load(None, SUPPORTED).path, path)

    def test_reads_the_file_under_xdg_config_home_when_it_is_set(self):
        os.environ["XDG_CONFIG_HOME"] = os.path.join(self.home, "xdg")
        self.write(ROLES, ".config/wissel/config.toml")
        path = self.write('[roles]\nreviewers = ["claude", "agy"]\n', "xdg/wissel/config.toml")

        loaded = config.load(None, SUPPORTED)

        self.assertEqual(loaded.path, path)
        self.assertEqual(loaded.reviewers, ("claude", "agy"))

    def test_ignores_a_relative_xdg_config_home(self):
        os.environ["XDG_CONFIG_HOME"] = "relative"
        path = self.write(ROLES, ".config/wissel/config.toml")

        self.assertEqual(config.load(None, SUPPORTED).path, path)

    def test_reads_only_the_file_it_is_given(self):
        self.write(ROLES, ".config/wissel/config.toml")
        given = self.write('[roles]\nreviewers = ["claude", "agy"]\n', "elsewhere/wissel.toml")

        loaded = config.load(given, SUPPORTED)

        self.assertEqual(loaded.path, given)
        self.assertEqual(loaded.reviewers, ("claude", "agy"))

    def test_refuses_a_missing_file_and_shows_a_minimal_configuration(self):
        path = os.path.join(self.home, ".config", "wissel", "config.toml")

        self.assert_refused(path, '[roles]\nreviewers = ["agy", "claude", "codex"]\n', "in order",
                            "the first one that didn't make the change reviews it",
                            "Supported agents: agy, claude, codex.")

    def test_refuses_a_file_it_cannot_read(self):
        path = os.path.join(self.home, "a-directory")
        os.makedirs(path)

        self.assert_refused(path, "can't read")


class FileFormatTest(ConfigTestCase):
    def test_refuses_a_file_that_is_not_valid_toml(self):
        path = self.write('[roles]\nreviewers = [agy]\n')

        self.assert_refused(path, "not valid TOML")

    def test_refuses_a_file_that_is_not_utf8_text(self):
        path = os.path.join(self.home, "config.toml")
        with open(path, "wb") as f:
            f.write(b'[roles]\nreviewers = ["\xff"]\n')

        self.assert_refused(path, "UTF-8")

    def test_refuses_an_unknown_table(self):
        path = self.write(ROLES + '[rule]\nreviewer = ["~/rules/review.md"]\n')

        self.assert_refused(path, "[rule]", "unknown table")

    def test_refuses_the_ledger_table_from_before_publication_and_lists_the_tables_it_knows(self):
        path = self.write(ROLES + '[ledger]\npath = "~/runs.tsv"\n')

        self.assert_refused(path, "[ledger]", "unknown table",
                            "expected tables: [roles], [agents], [rules], [reply], [handoff]")

    def test_refuses_an_unknown_key_outside_any_table(self):
        path = self.write('reviewers = ["agy"]\n' + ROLES)

        self.assert_refused(path, "reviewers", "unknown key")

    def test_refuses_a_known_table_written_as_a_value(self):
        path = self.write('rules = "~/rules.md"\n' + ROLES)

        self.assert_refused(path, "[rules]", "must be a table")


class RolesTest(ConfigTestCase):
    def test_accepts_a_list_of_two_agents_and_keeps_its_order(self):
        loaded = self.load('[roles]\nreviewers = ["agy", "claude"]\n')

        self.assertEqual(loaded.reviewers, ("agy", "claude"))

    def test_accepts_a_list_of_one_agent(self):
        loaded = self.load('[roles]\nreviewers = ["claude"]\n')

        self.assertEqual(loaded.reviewers, ("claude",))

    def test_refuses_an_agent_listed_twice(self):
        path = self.write('[roles]\nreviewers = ["agy", "agy"]\n')

        self.assert_refused(path, "[roles] reviewers", "'agy' is listed more than once")

    def test_refuses_an_empty_list(self):
        path = self.write('[roles]\nreviewers = []\n')

        self.assert_refused(path, "[roles] reviewers", "at least one agent")

    def test_refuses_a_file_without_roles(self):
        path = self.write('[agents.claude]\nmodel = "opus"\n')

        self.assert_refused(path, "[roles]", "missing")

    def test_refuses_a_roles_table_without_reviewers(self):
        path = self.write('[roles]\n')

        self.assert_refused(path, "[roles] reviewers", "missing")

    def test_refuses_a_misspelled_key_and_lists_the_key_it_knows(self):
        path = self.write('[roles]\nreviewrs = ["agy"]\n')

        self.assert_refused(path, "[roles] reviewrs", "unknown key; expected: reviewers")

    def test_refuses_the_implementer_key_from_before_publication_and_lists_the_key_it_knows(self):
        path = self.write('[roles]\nimplementer = "claude"\nreviewer = "agy"\n')

        self.assert_refused(path, "[roles] implementer", "unknown key; expected: reviewers")

    def test_refuses_a_reviewer_without_an_adapter(self):
        path = self.write('[roles]\nreviewers = ["agy", "other"]\n')

        self.assert_refused(path, "[roles] reviewers", "other", "agy, claude, codex")

    def test_refuses_reviewers_that_are_not_a_list(self):
        path = self.write('[roles]\nreviewers = "agy"\n')

        self.assert_refused(path, "[roles] reviewers", "must be a list")

    def test_refuses_a_reviewer_that_is_not_a_string(self):
        path = self.write('[roles]\nreviewers = [1]\n')

        self.assert_refused(path, "[roles] reviewers", "must be a string")


class ReviewerForTest(ConfigTestCase):
    def test_the_second_agent_reviews_the_work_of_the_first(self):
        loaded = self.load('[roles]\nreviewers = ["agy", "claude"]\n')

        self.assertEqual(loaded.reviewer_for("agy"), "claude")

    def test_the_first_agent_reviews_the_work_of_one_further_down(self):
        loaded = self.load('[roles]\nreviewers = ["agy", "claude"]\n')

        self.assertEqual(loaded.reviewer_for("claude"), "agy")

    def test_the_first_agent_reviews_the_work_of_one_that_is_not_listed(self):
        loaded = self.load('[roles]\nreviewers = ["agy"]\n')

        self.assertEqual(loaded.reviewer_for("claude"), "agy")

    def test_an_agent_listed_alone_reviews_its_own_work(self):
        loaded = self.load('[roles]\nreviewers = ["claude"]\n')

        self.assertEqual(loaded.reviewer_for("claude"), "claude")


class ModelsTest(ConfigTestCase):
    def test_names_no_model_for_an_agent_the_file_gives_none(self):
        loaded = self.load(ROLES)

        for tier in ("regular", "high-risk"):
            self.assertEqual(loaded.model_and_effort("agy", tier), (None, None))

    def test_keeps_the_model_written_for_an_agent_for_every_tier(self):
        loaded = self.load(ROLES + '[agents.agy]\nmodel = "gemini-4-neon-xhigh"\n')

        for tier in ("regular", "high-risk"):
            self.assertEqual(loaded.model_and_effort("agy", tier), ("gemini-4-neon-xhigh", None))

    def test_refuses_a_table_for_an_agent_without_an_adapter(self):
        path = self.write(ROLES + '[agents.other]\nmodel = "gpt"\n')

        self.assert_refused(path, "[agents.other]", "agy, claude, codex")

    def test_refuses_an_agent_entry_that_is_not_a_table(self):
        path = self.write(ROLES + '[agents]\nclaude = "opus"\n')

        self.assert_refused(path, "[agents.claude]", "must be a table")

    def test_refuses_an_unknown_key_in_an_agent_table_and_lists_the_keys_it_knows(self):
        path = self.write(ROLES + '[agents.claude]\nrounds = 3\n')

        self.assert_refused(path, "[agents.claude] rounds", "unknown key; expected: model, effort, high-risk")

    def test_refuses_a_model_that_is_not_a_string(self):
        path = self.write(ROLES + '[agents.claude]\nmodel = 4\n')

        self.assert_refused(path, "[agents.claude] model", "must be a string")

    def test_refuses_an_empty_model(self):
        path = self.write(ROLES + '[agents.claude]\nmodel = ""\n')

        self.assert_refused(path, "[agents.claude] model", "empty")


class EffortTest(ConfigTestCase):
    def test_keeps_the_effort_written_for_an_agent(self):
        loaded = self.load(ROLES + '[agents.claude]\neffort = "high"\n')

        self.assertEqual(loaded.model_and_effort("claude", "regular"), (None, "high"))

    def test_sets_no_effort_for_an_agent_the_file_gives_none(self):
        loaded = self.load(ROLES + '[agents.claude]\nmodel = "opus"\n')

        self.assertEqual(loaded.model_and_effort("claude", "regular"), ("opus", None))

    def test_refuses_an_effort_that_the_adapter_does_not_set_and_lists_the_ones_it_does(self):
        for table in ("[agents.claude]", "[agents.claude.high-risk]"):
            with self.subTest(table=table):
                path = self.write(ROLES + f'{table}\neffort = "xhig"\n')

                self.assert_refused(path, f"{table} effort: 'xhig' isn't an effort that wissel sets for claude;"
                                          " use one of: low, medium, high, xhigh, max")

    def test_refuses_an_effort_for_an_agent_that_wissel_sets_none_for(self):
        for table in ("[agents.agy]", "[agents.agy.high-risk]"):
            with self.subTest(table=table):
                path = self.write(ROLES + f'{table}\neffort = "high"\n')

                self.assert_refused(path, f"{table} effort: wissel sets no effort for agy; leave the key out and"
                                          " choose a model instead")

    def test_refuses_an_effort_that_is_not_a_string(self):
        path = self.write(ROLES + '[agents.claude]\neffort = 3\n')

        self.assert_refused(path, "[agents.claude] effort", "must be a string")


class HighRiskTest(ConfigTestCase):
    def test_takes_both_keys_of_each_tier_from_its_own_table(self):
        loaded = self.load(ROLES + '[agents.claude]\nmodel = "opus"\neffort = "high"\n'
                                   '[agents.claude.high-risk]\nmodel = "fable"\neffort = "xhigh"\n')

        self.assertEqual(loaded.model_and_effort("claude", "high-risk"), ("fable", "xhigh"))
        self.assertEqual(loaded.model_and_effort("claude", "regular"), ("opus", "high"))

    def test_takes_a_key_that_the_high_risk_table_leaves_out_from_the_agents_table(self):
        loaded = self.load(ROLES + '[agents.claude]\neffort = "high"\n[agents.claude.high-risk]\nmodel = "fable"\n')

        self.assertEqual(loaded.model_and_effort("claude", "high-risk"), ("fable", "high"))

    def test_uses_the_agents_table_for_the_high_risk_tier_without_a_table_of_its_own(self):
        loaded = self.load(ROLES + '[agents.claude]\nmodel = "opus"\neffort = "high"\n')

        self.assertEqual(loaded.model_and_effort("claude", "high-risk"), loaded.model_and_effort("claude", "regular"))

    def test_keeps_what_only_the_high_risk_table_sets_to_that_tier(self):
        loaded = self.load(ROLES + '[agents.claude.high-risk]\nmodel = "fable"\n')

        self.assertEqual(loaded.model_and_effort("claude", "high-risk"), ("fable", None))
        self.assertEqual(loaded.model_and_effort("claude", "regular"), (None, None))

    def test_accepts_a_high_risk_table_with_only_a_model_for_an_agent_that_wissel_sets_no_effort_for(self):
        loaded = self.load(ROLES + '[agents.agy.high-risk]\nmodel = "gemini-4-carbon-high"\n')

        self.assertEqual(loaded.model_and_effort("agy", "high-risk"), ("gemini-4-carbon-high", None))

    def test_refuses_an_unknown_key_in_the_high_risk_table_and_lists_the_keys_it_knows(self):
        path = self.write(ROLES + '[agents.claude.high-risk]\nrounds = 3\n')

        self.assert_refused(path, "[agents.claude.high-risk] rounds", "unknown key; expected: model, effort")

    def test_refuses_a_high_risk_entry_that_is_not_a_table(self):
        path = self.write(ROLES + '[agents.claude]\nhigh-risk = "fable"\n')

        self.assert_refused(path, "[agents.claude.high-risk]", "must be a table")

    def test_refuses_an_empty_model_in_the_high_risk_table(self):
        path = self.write(ROLES + '[agents.claude.high-risk]\nmodel = ""\n')

        self.assert_refused(path, "[agents.claude.high-risk] model", "empty")

    def test_names_only_tables_for_tiers_that_the_review_command_knows(self):
        self.assertLessEqual(set(config.TIER_TABLES), set(review.ROUND_LIMITS))


class RulesTest(ConfigTestCase):
    def test_has_no_rule_files_when_the_file_lists_none(self):
        loaded = self.load(ROLES)

        self.assertEqual((loaded.reviewer_rules, loaded.implementer_rules), ((), ()))

    def test_keeps_the_files_of_each_role_in_the_order_listed(self):
        loaded = self.load(ROLES + '[rules]\nreviewer = ["/srv/rules/review.md"]\n'
                                   'implementer = ["/srv/rules/writing.md", "/srv/rules/engineering.md"]\n')

        self.assertEqual(loaded.reviewer_rules, ("/srv/rules/review.md",))
        self.assertEqual(loaded.implementer_rules, ("/srv/rules/writing.md", "/srv/rules/engineering.md"))

    def test_expands_a_leading_tilde_to_the_home_directory(self):
        loaded = self.load(ROLES + '[rules]\nimplementer = ["~/rules/engineering.md", "/srv/rules/writing.md"]\n')

        self.assertEqual(loaded.implementer_rules,
                         (os.path.join(self.home, "rules/engineering.md"), "/srv/rules/writing.md"))

    def test_refuses_a_relative_path(self):
        for key in ("reviewer", "implementer"):
            with self.subTest(key=key):
                path = self.write(ROLES + f'[rules]\n{key} = ["rules/engineering.md"]\n')

                self.assert_refused(path, f"[rules] {key}", "rules/engineering.md", "absolute")

    def test_refuses_a_path_into_another_users_home_directory(self):
        # Known limit: on a machine without a user named `other`, this would also pass if the check expanded such a
        # path, since expanduser then returns it as it is. Revisit if the check ever expands more than ~/.
        for key in ("reviewer", "implementer"):
            with self.subTest(key=key):
                path = self.write(ROLES + f'[rules]\n{key} = ["~other/rules.md"]\n')

                self.assert_refused(path, f"[rules] {key}", "'~other/rules.md' is relative",
                                    "write an absolute path or one that starts with ~/")

    def test_refuses_a_tilde_alone(self):
        for key in ("reviewer", "implementer"):
            with self.subTest(key=key):
                path = self.write(ROLES + f'[rules]\n{key} = ["~"]\n')

                self.assert_refused(path, f"[rules] {key}", "'~' is relative",
                                    "write an absolute path or one that starts with ~/")

    def test_refuses_an_empty_list_and_says_to_list_a_file_or_drop_the_key(self):
        for key in ("reviewer", "implementer"):
            with self.subTest(key=key):
                path = self.write(ROLES + f'[rules]\n{key} = []\n')

                self.assert_refused(path, f"[rules] {key}", "list at least one file, or leave the key out")

    def test_refuses_rules_that_are_not_a_list(self):
        path = self.write(ROLES + '[rules]\nimplementer = "~/rules/engineering.md"\n')

        self.assert_refused(path, "[rules] implementer", "must be a list")

    def test_refuses_an_entry_that_is_not_a_string(self):
        path = self.write(ROLES + '[rules]\nreviewer = [1]\n')

        self.assert_refused(path, "[rules] reviewer", "must be a string")

    def test_refuses_a_role_it_keeps_no_rules_for(self):
        path = self.write(ROLES + '[rules]\norchestrator = ["~/rules/orchestrator.md"]\n')

        self.assert_refused(path, "[rules] orchestrator", "unknown key; expected: reviewer, implementer")

    def test_refuses_the_review_table_from_before_publication_and_lists_the_tables_it_knows(self):
        path = self.write(ROLES + '[review]\nstandards = ["~/rules/engineering.md"]\n')

        self.assert_refused(path, "[review]", "unknown table",
                            "expected tables: [roles], [agents], [rules], [reply], [handoff]")


class ReplyTest(ConfigTestCase):
    def test_keeps_the_language_written_in_the_reply_table(self):
        loaded = self.load(ROLES + '[reply]\nlanguage = "Simplified Chinese"\n')

        self.assertEqual(loaded.reply_language, "Simplified Chinese")

    def test_replies_in_english_without_a_reply_table(self):
        loaded = self.load(ROLES)

        self.assertEqual(loaded.reply_language, "English")

    def test_replies_in_english_with_an_empty_reply_table(self):
        loaded = self.load(ROLES + '[reply]\n')

        self.assertEqual(loaded.reply_language, "English")

    def test_refuses_a_language_that_is_not_a_string(self):
        path = self.write(ROLES + '[reply]\nlanguage = ["Chinese"]\n')

        self.assert_refused(path, "[reply] language", "must be a string")

    def test_refuses_an_empty_language(self):
        path = self.write(ROLES + '[reply]\nlanguage = ""\n')

        self.assert_refused(path, "[reply] language", "must not be empty")

    def test_refuses_an_unknown_key_and_lists_the_keys_it_knows(self):
        path = self.write(ROLES + '[reply]\nlang = "Chinese"\n')

        self.assert_refused(path, "[reply] lang", "unknown key; expected: language, show")

    def test_refuses_reply_written_as_a_value(self):
        path = self.write('reply = "Chinese"\n' + ROLES)

        self.assert_refused(path, "[reply]", "must be a table")

    def test_refuses_a_language_in_an_agent_table_and_lists_the_keys_it_knows(self):
        path = self.write(ROLES + '[agents.claude]\nlanguage = "Simplified Chinese"\n')

        self.assert_refused(path, "[agents.claude] language", "unknown key; expected: model, effort, high-risk")

    def test_accepts_show_set_to_false_beside_a_language(self):
        loaded = self.load(ROLES + '[reply]\nlanguage = "Simplified Chinese"\nshow = false\n')

        self.assertEqual(loaded.reply_language, "Simplified Chinese")

    def test_accepts_show_set_to_true_without_a_language(self):
        loaded = self.load(ROLES + '[reply]\nshow = true\n')

        self.assertEqual(loaded.reply_language, "English")

    def test_refuses_a_show_that_is_not_true_or_false(self):
        path = self.write(ROLES + '[reply]\nshow = "no"\n')

        self.assert_refused(path, "[reply] show", "must be true or false")

    def test_refuses_show_in_an_agent_table_and_lists_the_keys_it_knows(self):
        path = self.write(ROLES + '[agents.claude]\nshow = false\n')

        self.assert_refused(path, "[agents.claude] show", "unknown key; expected: model, effort, high-risk")


class HandoffTest(ConfigTestCase):
    def test_accepts_a_directory_that_starts_with_a_tilde_and_does_not_exist(self):
        loaded = self.load(ROLES + '[handoff]\ndirectory = "~/handoffs"\n')

        self.assertFalse(os.path.exists(os.path.join(self.home, "handoffs")))
        self.assertEqual(loaded.reviewers, ("agy", "claude"))

    def test_accepts_an_absolute_directory(self):
        loaded = self.load(ROLES + '[handoff]\ndirectory = "/srv/handoffs"\n')

        self.assertEqual(loaded.reviewers, ("agy", "claude"))

    def test_accepts_an_empty_handoff_table(self):
        loaded = self.load(ROLES + '[handoff]\n')

        self.assertEqual(loaded.reviewers, ("agy", "claude"))

    def test_refuses_a_relative_directory(self):
        path = self.write(ROLES + '[handoff]\ndirectory = "handoffs"\n')

        self.assert_refused(path, "[handoff] directory", "'handoffs' is relative",
                            "write an absolute path or one that starts with ~/")

    def test_refuses_a_tilde_alone(self):
        path = self.write(ROLES + '[handoff]\ndirectory = "~"\n')

        self.assert_refused(path, "[handoff] directory", "'~' is relative",
                            "write an absolute path or one that starts with ~/")

    def test_refuses_an_empty_directory(self):
        path = self.write(ROLES + '[handoff]\ndirectory = ""\n')

        self.assert_refused(path, "[handoff] directory", "must not be empty")

    def test_refuses_a_directory_that_is_not_a_string(self):
        path = self.write(ROLES + '[handoff]\ndirectory = ["~/handoffs"]\n')

        self.assert_refused(path, "[handoff] directory", "must be a string")

    def test_refuses_handoff_written_as_a_value(self):
        path = self.write('handoff = "/tmp"\n' + ROLES)

        self.assert_refused(path, "[handoff]", "must be a table")

    def test_refuses_an_unknown_key_and_lists_the_key_it_knows(self):
        path = self.write(ROLES + '[handoff]\ndir = "~/handoffs"\n')

        self.assert_refused(path, "[handoff] dir", "unknown key; expected: directory")


if __name__ == "__main__":
    unittest.main()
