"""Tests for review.py against temporary git repositories and a stand-in reviewer.

Run from anywhere: python3 -I -B -m unittest discover -s <this directory>
"""

import io
import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from unittest import mock

import support  # puts the skill's scripts on sys.path
import agents
import review
from test_agents import FAKE_COMMAND, agy_stream, codex_stream

# The reviewer rules that ship with the skill.
OWN_RULES = os.path.join(os.path.dirname(support.SCRIPTS), "rules", "reviewer.md")
RUN_ID = "01234567-89ab-4cde-8f01-23456789abcd"
# What the stand-in reviewer's run used, as the command reports it.
USAGE_LINE = (f"Run {RUN_ID}: 8.2 min, 29,491 tokens (input 16,802, cached input 12,417, output 272,"
              " reasoning 205).")


def stdin_of(text):
    """A stand-in for standard input that holds `text`, which may be bytes that aren't UTF-8 text."""
    return io.TextIOWrapper(io.BytesIO(text if isinstance(text, bytes) else text.encode("utf-8")), encoding="utf-8")


class StubReviewer:
    """A reviewer that records how it was asked and returns the run the test prepared.

    `efforts` are the effort levels its adapter sets; pass () for one that sets none. `reads_with_commands` is True
    for one that has to run commands to read a file. `progress` holds the reports, as (seconds, quiet) pairs, that the
    run makes before it returns, as agents.run_command makes them.
    """

    def __init__(self, name="stub", efforts=("low", "high", "max")):
        self.name = name
        self.default_model = f"{name}-default"
        self.efforts = efforts
        self.reads_with_commands = False
        self.calls = []
        self.error = None
        self.progress = []
        self.returns()

    def returns(self, response="Verdict: approve\n\n## Findings\n\nNone.\n", problem="", usage=None, held=True,
                model=None):
        """Prepare the next run; `model` is the model the run reports, by default the one it was given."""
        if usage is None:
            usage = {"input_tokens": 16802, "cached_input_tokens": 12417, "output_tokens": 272, "reasoning_tokens": 205}
        self.response, self.problem, self.usage, self.held, self.reported_model = response, problem, usage, held, model

    def run_read_only(self, prompt, cwd, model, timeout, idle_timeout, readable, effort=None, *, report):
        self.calls.append({"prompt": prompt, "cwd": cwd, "model": model, "timeout": timeout,
                           "idle_timeout": idle_timeout, "readable": list(readable), "effort": effort})
        for seconds, quiet in self.progress:
            report(seconds, quiet)
        if self.error:
            raise self.error
        reported = model if self.reported_model is None else self.reported_model
        return agents.Run(agent=self.name, run_id=RUN_ID, model=reported, response=self.response,
                          problem=self.problem, seconds=492.0, usage=self.usage, read_only_held=self.held)


class RepoTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # realpath, because git prints the repository root with symlinks resolved.
        self.repo = os.path.join(os.path.realpath(self.tmp.name), "repo")
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "main")
        self.write("app.py", "def add(a, b):\n    return a + b\n")
        self.commit("first")

    def git(self, *args):
        result = subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
            cwd=self.repo, capture_output=True, text=True, check=True,
        )
        return result.stdout.strip()

    def write(self, name, text):
        path = os.path.join(self.repo, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def write_config(self, text):
        """Write a configuration file outside the repository and return its path."""
        path = os.path.join(os.path.realpath(self.tmp.name), "config.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path


class CollectChangeTest(RepoTestCase):
    def test_covers_uncommitted_edits_to_tracked_files(self):
        self.write("app.py", "def add(a, b):\n    return a - b\n")

        change = review.collect_change(self.repo, base=None, paths=[])

        self.assertIn("-    return a + b", change.diff)
        self.assertIn("+    return a - b", change.diff)

    def test_covers_staged_edits(self):
        self.write("app.py", "def add(a, b):\n    return a * b\n")
        self.git("add", "app.py")

        change = review.collect_change(self.repo, base=None, paths=[])

        self.assertIn("+    return a * b", change.diff)

    def test_covers_untracked_files(self):
        self.write("notes/new.md", "brand new line\n")

        change = review.collect_change(self.repo, base=None, paths=[])

        self.assertIn("+++ b/notes/new.md", change.diff)
        self.assertIn("+brand new line", change.diff)

    def test_covers_an_untracked_link_to_a_directory_by_where_it_points(self):
        os.makedirs(os.path.join(os.path.realpath(self.tmp.name), "specs"))
        os.symlink("../specs", os.path.join(self.repo, "linked"))

        change = review.collect_change(self.repo, base=None, paths=[])

        self.assertEqual(change.diff, "diff --git a/linked b/linked\n"
                                      "new file mode 120000\n"
                                      "--- /dev/null\n"
                                      "+++ b/linked\n"
                                      "@@ -0,0 +1 @@\n"
                                      "+../specs\n"
                                      "\\ No newline at end of file\n")

    def test_does_not_follow_an_untracked_link_to_a_directory(self):
        # git diff --no-index compares /dev/null with the file of that name in a directory.
        self.write("notes/null", "a line behind the link\n")
        self.commit("notes")
        os.symlink("notes", os.path.join(self.repo, "linked"))

        change = review.collect_change(self.repo, base=None, paths=[])

        self.assertNotIn("a line behind the link", change.diff)
        self.assertIn("+++ b/linked\n@@ -0,0 +1 @@\n+notes\n", change.diff)

    def test_leaves_out_ignored_files(self):
        self.write(".gitignore", "secret.env\n")
        self.commit("ignore")
        self.write("secret.env", "TOKEN=placeholder\n")
        self.write("kept.txt", "kept line\n")

        change = review.collect_change(self.repo, base=None, paths=[])

        self.assertNotIn("secret.env", change.diff)
        self.assertIn("+kept line", change.diff)

    def test_base_adds_the_commits_since_the_merge_base(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("app.py", "def add(a, b):\n    return a + b + 0\n")
        self.commit("on the branch")
        self.write("later.txt", "not committed yet\n")

        change = review.collect_change(self.repo, base="main", paths=[])

        self.assertIn("+    return a + b + 0", change.diff)
        self.assertIn("+not committed yet", change.diff)

    def test_base_ignores_what_the_base_branch_gained_after_the_fork(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("feature.txt", "feature line\n")
        self.commit("on the branch")
        self.git("checkout", "-q", "main")
        self.write("main_only.txt", "main line\n")
        self.commit("on main")
        self.git("checkout", "-q", "feature")

        change = review.collect_change(self.repo, base="main", paths=[])

        self.assertIn("+feature line", change.diff)
        self.assertNotIn("main_only.txt", change.diff)

    def test_paths_limit_the_diff(self):
        self.write("app.py", "def add(a, b):\n    return a - b\n")
        self.write("other.txt", "other line\n")

        change = review.collect_change(self.repo, base=None, paths=["app.py"])

        self.assertIn("+    return a - b", change.diff)
        self.assertNotIn("other.txt", change.diff)

    def test_names_the_repository_root_and_the_commit_the_diff_starts_from(self):
        head = self.git("rev-parse", "HEAD")
        self.write("app.py", "changed\n")
        subdir = os.path.join(self.repo, "notes")
        os.makedirs(subdir)

        change = review.collect_change(subdir, base=None, paths=[])

        self.assertEqual(change.root, self.repo)
        self.assertEqual(change.base, head)

    def test_keeps_the_usual_path_prefixes_whatever_the_git_configuration_says(self):
        self.git("config", "diff.noprefix", "true")
        self.write("app.py", "def add(a, b):\n    return a - b\n")
        self.write("notes/new.md", "brand new line\n")

        change = review.collect_change(self.repo, base=None, paths=[])

        self.assertIn("+++ b/app.py", change.diff)
        self.assertIn("+++ b/notes/new.md", change.diff)

    def test_reviews_everything_in_a_repository_without_commits(self):
        fresh = os.path.join(os.path.realpath(self.tmp.name), "fresh")
        os.makedirs(fresh)
        subprocess.run(["git", "init", "-q", fresh], check=True)
        with open(os.path.join(fresh, "only.txt"), "w", encoding="utf-8") as f:
            f.write("the only line\n")

        change = review.collect_change(fresh, base=None, paths=[])

        self.assertIn("+the only line", change.diff)
        self.assertEqual(change.base, "4b825dc642cb6eb9a060e54bf8d69288fbee4904")

    def test_leaves_out_a_repository_nested_in_the_working_tree(self):
        nested = os.path.join(self.repo, "vendor")
        os.makedirs(nested)
        subprocess.run(["git", "init", "-q", nested], check=True)
        self.write("vendor/inner.txt", "nested line\n")
        self.write("kept.txt", "kept line\n")

        change = review.collect_change(self.repo, base=None, paths=[])

        self.assertIn("+kept line", change.diff)
        self.assertNotIn("nested line", change.diff)

    def test_refuses_a_directory_that_does_not_exist(self):
        with self.assertRaises(review.ReviewError) as caught:
            review.collect_change(os.path.join(self.repo, "no-such-dir"), base=None, paths=[])

        self.assertIn("no-such-dir", str(caught.exception))

    def test_refuses_a_tree_with_nothing_to_review(self):
        with self.assertRaises(review.ReviewError) as caught:
            review.collect_change(self.repo, base=None, paths=[])

        self.assertIn("nothing to review", str(caught.exception))

    def test_refuses_a_directory_outside_any_repository(self):
        with self.assertRaises(review.ReviewError) as caught:
            review.collect_change(os.path.realpath(self.tmp.name), base=None, paths=[])

        self.assertIn("name each file to review with --file", str(caught.exception))


class ReadVerdictTest(unittest.TestCase):
    def test_approves_when_the_first_line_says_so(self):
        verdict, body = review.read_verdict("Verdict: approve\n\n## Notes\n\n- a note\n")

        self.assertEqual(verdict, "approve")
        self.assertEqual(body, "## Notes\n\n- a note")

    def test_holds_the_change_back_when_the_first_line_says_so(self):
        verdict, body = review.read_verdict("Verdict: needs-attention\n\n## Findings\n\n- app.py:2 subtracts\n")

        self.assertEqual(verdict, "needs-attention")
        self.assertEqual(body, "## Findings\n\n- app.py:2 subtracts")

    def test_accepts_a_verdict_line_wrapped_in_markdown_emphasis(self):
        verdict, _ = review.read_verdict("\n**Verdict: approve**\n\nNo findings.\n")

        self.assertEqual(verdict, "approve")

    def test_refuses_a_verdict_that_is_not_on_the_first_line(self):
        with self.assertRaises(review.ReviewError) as caught:
            review.read_verdict("Here is my review.\n\nVerdict: approve\n")

        self.assertIn("no verdict", str(caught.exception))

    def test_refuses_a_verdict_with_no_review_under_it(self):
        with self.assertRaises(review.ReviewError) as caught:
            review.read_verdict("Verdict: needs-attention\n\n")

        self.assertIn("no review under", str(caught.exception))

    def test_refuses_a_verdict_it_does_not_know(self):
        with self.assertRaises(review.ReviewError) as caught:
            review.read_verdict("Verdict: approve with comments\n")

        self.assertIn("no verdict", str(caught.exception))


class MainTest(RepoTestCase):
    """The command with two stand-in agents, both listed as reviewers: "stub" first, which takes an effort, then
    "maker", which doesn't."""

    FOCUS = "Goal: make add subtract\nScrutinize: the sign"

    def setUp(self):
        super().setUp()
        self.write("app.py", "def add(a, b):\n    return a - b\n")
        self.reviewer = StubReviewer()
        self.maker = StubReviewer("maker", efforts=())
        patcher = mock.patch.dict(agents.AGENTS, {"stub": self.reviewer, "maker": self.maker})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.config = self.configure()

    def configure(self, extra="", reviewers=("stub", "maker")):
        """Write the configuration: the list of reviewers and any extra tables."""
        return self.write_config(f'[roles]\nreviewers = {json.dumps(reviewers)}\n{extra}')

    def run_main(self, *args, author="maker", tier_and_round=("--tier", "regular", "--round", "1"), stdin=None):
        """Run the command with the focus on standard input, or with `stdin` in its place.

        Options in `args` that the command line built here also gives override it.
        """
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), mock.patch.object(sys, "stdin", stdin or stdin_of(self.FOCUS)):
            try:
                review.main(["--author", author, "-C", self.repo, "--config", self.config, *tier_and_round, *args])
                code = 0
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def test_prints_the_verdict_and_the_review_of_an_approved_change(self):
        self.reviewer.returns(response="Verdict: approve\n\n## Notes\n\n- tidy\n")

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "# Review")
        self.assertEqual(out.splitlines()[1], "Reviewer: stub, stub-default")
        self.assertEqual(out.splitlines()[3], "Verdict: approve")
        self.assertIn("## Notes\n\n- tidy\n", out)

    def test_exits_zero_when_the_review_holds_the_change_back(self):
        self.reviewer.returns(response="Verdict: needs-attention\n\n## Findings\n\n- app.py:2 subtracts\n")

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[3], "Verdict: needs-attention")
        self.assertIn("- app.py:2 subtracts", out)

    def test_tells_the_reviewer_that_the_change_was_made_in_another_session(self):
        self.run_main()

        prompt = self.reviewer.calls[0]["prompt"]
        self.assertTrue(prompt.startswith("This session exists only to review a change that an agent made in another"
                                          " session.\n"), prompt[:120])

    def test_gives_the_reviewer_the_focus_and_the_diff(self):
        self.run_main()

        prompt = self.reviewer.calls[0]["prompt"]
        self.assertIn(f"Focus, from the agent that made the change:\n\n{self.FOCUS}\n", prompt)
        self.assertIn("+    return a - b", prompt)

    def test_runs_the_reviewer_at_the_repository_root(self):
        os.makedirs(os.path.join(self.repo, "notes"))

        self.run_main("-C", os.path.join(self.repo, "notes"))

        self.assertEqual(self.reviewer.calls[0]["cwd"], self.repo)

    def rule_file(self, name, text="# Rules\n"):
        """Create a rule file outside the repository and return its path; `text` may be bytes."""
        return self.outside_file(os.path.join("rules", name), text)

    def outside_file(self, name, text):
        """Create a file outside the repository and return its path; `text` may be bytes."""
        path = os.path.join(os.path.realpath(self.tmp.name), name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        return path

    def test_lists_the_implementers_rule_files_and_lets_the_reviewer_read_them(self):
        engineering, writing = self.rule_file("engineering.md"), self.rule_file("writing.md")
        self.config = self.configure(f'[rules]\nimplementer = ["{engineering}", "{writing}"]\n')

        self.run_main()

        call = self.reviewer.calls[0]
        self.assertEqual(call["readable"], [engineering, writing])
        self.assertIn(f"- The change must follow the rules in these files: {engineering}, {writing}. Read them, and"
                      " review the change against them.\n", call["prompt"])
        self.assertIn("Read no other file outside the repository: nobody can approve that in this run.",
                      call["prompt"])

    def test_reviews_against_the_projects_own_instructions_without_rule_files_of_the_implementer(self):
        self.run_main()

        call = self.reviewer.calls[0]
        self.assertEqual(call["readable"], [])
        self.assertIn("- The change must follow the project's own instructions and conventions, which you'll find in"
                      " the repository. Review the change against them.\n", call["prompt"])
        self.assertIn("Read no files outside the repository: nobody can approve that in this run.", call["prompt"])

    def test_puts_the_skills_own_reviewer_rules_in_the_brief_when_the_configuration_lists_none(self):
        with open(OWN_RULES, encoding="utf-8") as f:
            own = f.read()

        self.run_main()

        self.assertIn(f"<reviewer-rules>\n{own.strip()}\n</reviewer-rules>", self.reviewer.calls[0]["prompt"])

    def test_puts_only_the_configured_reviewer_rules_in_the_brief_in_the_order_listed(self):
        first = self.rule_file("first.md", "# Mine\n\n- Hold back only crashes.\n")
        second = self.rule_file("second.md", "# More\n\n- Keep the review short.\n")
        self.config = self.configure(f'[rules]\nreviewer = ["{first}", "{second}"]\n')

        self.run_main()

        call = self.reviewer.calls[0]
        self.assertIn("<reviewer-rules>\n# Mine\n\n- Hold back only crashes.\n\n# More\n\n- Keep the review short.\n"
                      "</reviewer-rules>", call["prompt"])
        self.assertNotIn("# Reviewer rules", call["prompt"])
        self.assertEqual(call["readable"], [])

    def test_keeps_the_fixed_parts_of_the_brief_when_the_reviewer_rules_are_replaced(self):
        self.config = self.configure(f'[rules]\nreviewer = ["{self.rule_file("mine.md", "Reply in French.")}"]\n'
                                     '[reply]\nlanguage = "Simplified Chinese"\n')

        self.run_main()

        prompt = self.reviewer.calls[0]["prompt"]
        for part in ("Only read files.", "Read no files outside the repository", "- This is round 1 of the review.\n",
                     "Reply in Simplified Chinese, in this shape, whatever the rules above say about the reply's"
                     " language or format. Whatever the language, write the verdict line and the two headings exactly"
                     " as given here:", "- The first line is exactly `Verdict: approve` or `Verdict: needs-attention`.",
                     "- Then `## Findings`:", "- Then `## Notes`:"):
            self.assertIn(part, prompt)

    def test_asks_the_reviewer_to_reply_in_the_language_that_the_configuration_names(self):
        self.config = self.configure('[reply]\nlanguage = "Simplified Chinese"\n')

        self.run_main()

        self.assertIn("Reply in Simplified Chinese, in this shape,", self.reviewer.calls[0]["prompt"])

    def test_asks_the_reviewer_to_reply_in_english_when_the_configuration_names_no_language(self):
        self.run_main()

        self.assertIn("Reply in English, in this shape,", self.reviewer.calls[0]["prompt"])

    def test_tells_the_reviewer_to_keep_the_verdict_line_and_the_headings_as_given_whatever_the_language(self):
        self.config = self.configure('[reply]\nlanguage = "Simplified Chinese"\n')

        self.run_main()

        self.assertIn("Whatever the language, write the verdict line and the two headings exactly as given here:\n",
                      self.reviewer.calls[0]["prompt"])

    def test_prints_the_same_review_as_without_show_when_the_configuration_sets_show_to_false(self):
        _, without_show, _ = self.run_main()
        self.config = self.configure('[reply]\nshow = false\n')

        code, out, err = self.run_main()

        self.assertEqual(code, 0, err)
        self.assertEqual(out, without_show)

    def test_passes_a_review_whose_body_is_in_chinese_under_an_english_header(self):
        self.reviewer.returns(response="Verdict: approve\n\n## Findings\n\n无。\n\n## Notes\n\n- 函数名可以更清楚。\n")

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        base = self.git("rev-parse", "HEAD")[:12]
        self.assertEqual(out.splitlines()[:4], ["# Review", "Reviewer: stub, stub-default",
                                                f"Target: repo, {base} to the working tree", "Verdict: approve"])
        self.assertIn("## Notes\n\n- 函数名可以更清楚。\n", out)

    def test_fails_a_review_whose_verdict_line_is_translated(self):
        self.reviewer.returns(response="结论：通过\n\n## Findings\n\n无。\n")

        code, out, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn("no verdict on the first line", err)
        self.assertEqual([line for line in out.splitlines() if line.startswith("Verdict:")], [])

    # What the brief says about something to check against that the reviewer can't get at.
    UNREADABLE = ("- When you need something to check the change against, such as a spec or a file that the focus points"
                  " to, and it is neither in this brief nor readable in this run, say under `## Notes` what you couldn't"
                  " read, and don't guess at what it says.\n")

    def test_tells_the_reviewer_to_note_what_it_could_not_read_to_check_the_change_against(self):
        self.run_main()

        self.assertIn(self.UNREADABLE + "- This is round 1 of the review.\n", self.reviewer.calls[0]["prompt"])

    def test_keeps_the_rule_on_what_it_could_not_read_when_the_reviewer_rules_are_replaced(self):
        self.config = self.configure(f'[rules]\nreviewer = ["{self.rule_file("mine.md", "Hold back crashes.")}"]\n')

        self.run_main()

        self.assertIn(self.UNREADABLE, self.reviewer.calls[0]["prompt"])

    def test_tells_the_reviewer_which_round_this_is(self):
        self.run_main("--round", "2")

        self.assertIn("- This is round 2 of the review.\n", self.reviewer.calls[0]["prompt"])

    def test_tells_the_reviewer_every_rule_of_a_read_only_run(self):
        self.run_main()

        prompt = self.reviewer.calls[0]["prompt"]
        for rule in ("Only read files.", "don't edit, create, or delete anything", "Don't run shell commands",
                     "Read no files outside the repository", "Don't search the web, open URLs, or call MCP tools",
                     "don't start subagents, workflows, or scheduled tasks"):
            self.assertIn(rule, prompt)

    def test_changes_only_the_rule_on_commands_for_a_reviewer_that_reads_files_with_them(self):
        self.run_main()
        self.reviewer.reads_with_commands = True
        self.run_main()

        with_tools, with_commands = (call["prompt"].splitlines() for call in self.reviewer.calls)
        self.assertEqual([lines for lines in zip(with_tools, with_commands, strict=True) if lines[0] != lines[1]], [(
            "- Only read files. Don't run shell commands, not even `cat` or `git`, and don't edit, create, or delete"
            " anything: this run blocks both. Don't search the web, open URLs, or call MCP tools, and don't start"
            " subagents, workflows, or scheduled tasks either; this run needs none of them. Where your instructions tell"
            " you to read files with a shell command, read them with your file-reading tool.",
            "- Only read files. This run gives you no file-reading tool, so read them with shell commands, such as `cat`,"
            " `sed -n`, `rg`, and `ls`, and run a command only to read. It doesn't load the project's instruction files,"
            " such as `AGENTS.md`, for you either: read the ones that apply yourself. Don't edit, create, or delete"
            " anything, and don't run a build, a test, an installer, or any other command that writes or reaches the"
            " network: the sandbox that your commands run in blocks both, so such a command fails. `git` fails in it too."
            " Don't search the web, open URLs, or call MCP tools, and don't start subagents, workflows, or scheduled tasks"
            " either; this run needs none of them.",
        )])

    def test_fails_before_calling_the_reviewer_when_a_rule_file_of_the_implementer_is_missing(self):
        missing = os.path.join(os.path.realpath(self.tmp.name), "rules", "GONE.md")
        self.config = self.configure(f'[rules]\nimplementer = ["{missing}"]\n')

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn(f"[rules] implementer: can't read {missing}", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_fails_before_calling_the_reviewer_when_a_rule_file_of_the_reviewer_cannot_be_read(self):
        missing = os.path.join(os.path.realpath(self.tmp.name), "rules", "GONE.md")
        directory = os.path.dirname(self.rule_file("there.md"))
        for path in (missing, directory):
            with self.subTest(path=path):
                self.config = self.configure(f'[rules]\nreviewer = ["{path}"]\n')

                code, _, err = self.run_main()

                self.assertEqual(code, 1)
                self.assertIn(f"[rules] reviewer: can't read {path}", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_fails_before_calling_the_reviewer_when_a_rule_file_of_the_reviewer_is_not_utf8_text(self):
        binary = self.rule_file("binary.md", b"\xff\xfe rules")
        self.config = self.configure(f'[rules]\nreviewer = ["{binary}"]\n')

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn(f"[rules] reviewer: {binary} is not UTF-8 text", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_fails_before_calling_the_reviewer_when_the_skills_own_rules_cannot_be_used(self):
        missing = os.path.join(os.path.realpath(self.tmp.name), "rules", "GONE.md")
        binary = self.rule_file("binary.md", b"\xff\xfe rules")
        for path, problem in ((missing, "can't read"), (binary, "not UTF-8 text")):
            with self.subTest(problem=problem), mock.patch.object(review, "OWN_RULES", path):
                code, _, err = self.run_main()

                self.assertEqual(code, 1)
                self.assertIn("the reviewer rules that ship with the skill", err)
                self.assertIn(path, err)
                self.assertIn(problem, err)
        self.assertEqual(self.reviewer.calls, [])

    def test_fails_with_1_before_calling_the_reviewer_when_the_configuration_is_missing(self):
        self.config = os.path.join(os.path.realpath(self.tmp.name), "no-such-config.toml")

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn("no-such-config.toml", err)
        self.assertEqual(self.reviewer.calls + self.maker.calls, [])

    def test_fails_without_the_response_when_the_read_only_boundary_did_not_hold(self):
        self.reviewer.returns(response="Verdict: approve\n\nLooks fine.\n", held=False,
                              problem="the read-only boundary of stub's run didn't hold: the run had tools beyond Read: Bash")

        code, out, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertNotIn("Looks fine.", out)
        self.assertNotIn("Verdict:", out)
        self.assertIn("the run had tools beyond Read: Bash", err)
        self.assertIn("Don't rerun this review", err)
        self.assertEqual(out.splitlines()[-1], USAGE_LINE)

    def test_uses_the_reviewers_own_model_unless_told_otherwise(self):
        self.run_main()
        self.run_main("--model", "stub-large")

        self.assertEqual([call["model"] for call in self.reviewer.calls], ["stub-default", "stub-large"])

    def test_passes_on_the_time_limit(self):
        self.run_main("--timeout", "90")

        self.assertEqual(self.reviewer.calls[0]["timeout"], 90)

    def test_gives_the_reviewer_30_minutes_without_output_and_an_hour_in_all_by_default(self):
        self.run_main()

        self.assertEqual((self.reviewer.calls[0]["idle_timeout"], self.reviewer.calls[0]["timeout"]), (1800, 3600))

    def test_passes_on_both_time_limits_given_for_this_run(self):
        self.run_main("--idle-timeout", "600", "--timeout", "7200")

        self.assertEqual((self.reviewer.calls[0]["idle_timeout"], self.reviewer.calls[0]["timeout"]), (600, 7200))

    def test_refuses_an_idle_limit_that_is_not_positive(self):
        code, _, err = self.run_main("--idle-timeout", "0")

        self.assertEqual(code, 2)
        self.assertIn("argument --idle-timeout: the time limit must be a positive number of seconds", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_says_on_standard_error_which_reviewer_starts_and_when_it_is_stopped(self):
        code, out, err = self.run_main("--idle-timeout", "600", "--timeout", "7200")

        self.assertEqual(code, 0)
        self.assertEqual(err.splitlines()[0], "review: starting stub, which is stopped after 600 seconds without output"
                                              " or after 7200 seconds in all")
        self.assertEqual(out.splitlines()[0], "# Review")

    def test_prints_a_status_line_a_minute_on_standard_error_while_the_reviewer_runs(self):
        self.reviewer.progress = [(60.2, None), (120.2, 35.6), (180.2, 95.6)]

        code, out, err = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(err.splitlines(), [
            "review: starting stub, which is stopped after 1800 seconds without output or after 3600 seconds in all",
            "review: stub has run for 1 min and has printed nothing yet",
            "review: stub has run for 2 min; its last output came 35 s ago",
            "review: stub has run for 3 min; its last output came 1 min ago",
        ])
        self.assertEqual(out.splitlines()[0], "# Review")
        self.assertEqual(out.splitlines()[3], "Verdict: approve")

    def test_reviews_only_the_paths_it_is_given(self):
        self.write("other.txt", "other line\n")

        self.run_main("--path", "app.py")

        prompt = self.reviewer.calls[0]["prompt"]
        self.assertIn("+    return a - b", prompt)
        self.assertNotIn("other.txt", prompt)

    def test_names_the_target_after_the_repository_root(self):
        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        base = self.git("rev-parse", "HEAD")[:12]
        self.assertEqual(out.splitlines()[2], f"Target: repo, {base} to the working tree")

    def test_ends_with_what_the_run_used(self):
        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[-1], USAGE_LINE)

    def test_writes_no_file_that_records_the_usage(self):
        # XDG_STATE_HOME is where a command that kept a record of its runs would put it.
        state = os.path.join(os.path.realpath(self.tmp.name), "state")
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": state}):
            code, _, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertFalse(os.path.exists(state))

    def test_refuses_the_options_that_served_the_ledger(self):
        for option in (("--subject", "make add subtract"), ("--project", "demo"), ("--no-record",)):
            with self.subTest(option=option[0]):
                code, _, err = self.run_main(*option)

                self.assertEqual(code, 2)
                self.assertIn("unrecognized arguments", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_says_so_without_estimating_when_the_reviewer_reported_no_usage(self):
        self.reviewer.returns(usage={})

        code, out, err = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[3], "Verdict: approve")
        self.assertIn("no usage to report: stub reported no usage", err)
        self.assertNotIn("tokens", out)

    def test_fails_and_reports_the_usage_of_a_run_the_reviewer_could_not_finish(self):
        self.reviewer.returns(response="", problem="stub returned an empty response after denying: command")

        code, out, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertNotIn("Verdict:", out)
        self.assertIn("empty response after denying: command", err)
        self.assertEqual(out.splitlines()[-1], USAGE_LINE)

    def test_fails_and_shows_a_response_that_has_no_verdict(self):
        self.reviewer.returns(response="I could not read the diff.\n")

        code, out, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn("no verdict", err)
        self.assertIn("I could not read the diff.", out)
        self.assertEqual([line for line in out.splitlines() if line.startswith("Verdict:")], [])
        self.assertEqual(out.splitlines()[-1], USAGE_LINE)

    def test_never_shows_a_verdict_line_for_a_run_with_a_problem(self):
        self.reviewer.returns(response="Verdict: approve\n\nLooks fine.\n", problem="stub ended the run with status TIMEOUT")

        code, out, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertEqual([line for line in out.splitlines() if line.startswith("Verdict:")], [])
        self.assertIn("Looks fine.", out)
        self.assertIn("status TIMEOUT", err)

    def test_says_which_paths_the_review_is_limited_to(self):
        code, out, _ = self.run_main("--path", "app.py", "--path", "notes")

        self.assertEqual(code, 0)
        self.assertIn("app.py, notes", out.splitlines()[2])
        self.assertIn("only these paths: app.py, notes", self.reviewer.calls[0]["prompt"])
        self.assertIn("Other changes in the repository aren't under review", self.reviewer.calls[0]["prompt"])

    def test_refuses_a_time_limit_that_is_not_positive(self):
        code, _, err = self.run_main("--timeout", "0")

        self.assertEqual(code, 2)
        self.assertEqual(self.reviewer.calls, [])

    def test_fails_when_the_reviewer_cannot_be_run(self):
        self.reviewer.error = agents.AgentError("stub exited with 3")

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn("stub exited with 3", err)

    def test_fails_without_calling_the_reviewer_when_nothing_changed(self):
        self.git("checkout", "-q", "--", "app.py")

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn("nothing to review", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_says_how_to_review_a_file_when_nothing_changed(self):
        self.git("checkout", "-q", "--", "app.py")

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn("--file", err)

    def test_gives_the_reviewer_the_named_files_after_the_diff_with_each_line_numbered(self):
        self.write("docs/a.md", "# A\n\nfirst\n")
        self.commit("a file that the diff doesn't carry")
        self.write("app.py", "def add(a, b):\n    return a * b\n")
        spec = self.outside_file("spec.md", "the spec\n")

        code, _, err = self.run_main("--file", "docs/a.md", "--file", spec)

        self.assertEqual(code, 0, err)
        prompt = self.reviewer.calls[0]["prompt"]
        self.assertIn(f"Focus, from the agent that made the change:\n\n{self.FOCUS}\n\nDiff under review:\n\ndiff --git"
                      " a/app.py b/app.py\n", prompt)
        self.assertTrue(prompt.endswith("+    return a * b\n"
                                        "\n"
                                        "Files given in full:\n"
                                        "\n"
                                        "File: docs/a.md\n"
                                        "\n"
                                        "     1\t# A\n"
                                        "     2\t\n"
                                        "     3\tfirst\n"
                                        "\n"
                                        f"File: {spec}\n"
                                        "\n"
                                        "     1\tthe spec\n"), prompt[-400:])

    def test_reviews_a_named_file_when_nothing_changed(self):
        self.git("checkout", "-q", "--", "app.py")
        head = self.git("rev-parse", "HEAD")

        code, _, err = self.run_main("--file", "app.py")

        self.assertEqual(code, 0, err)
        prompt = self.reviewer.calls[0]["prompt"]
        self.assertIn(f"- The repository is at {self.repo}, with its files as the change leaves them. This review has no"
                      f" diff: the working tree holds no changes since commit {head}. Read whatever in the repository you"
                      " need for context.\n", prompt)
        self.assertNotIn("Diff under review:", prompt)
        self.assertTrue(prompt.endswith(f"{self.FOCUS}\n\nFiles given in full:\n\nFile: app.py\n\n"
                                        "     1\tdef add(a, b):\n     2\t    return a + b\n"), prompt[-400:])

    def test_says_in_which_paths_nothing_changed(self):
        head = self.git("rev-parse", "HEAD")

        code, out, err = self.run_main("--path", "docs", "--path", "notes", "--file", "app.py")

        self.assertEqual(code, 0, err)
        self.assertIn(f"the working tree holds no changes since commit {head} in these paths: docs, notes. Read whatever",
                      self.reviewer.calls[0]["prompt"])
        self.assertEqual(out.splitlines()[2], f"Target: repo, no changes since {head[:12]} in docs, notes; in full: app.py")

    def test_gives_the_reviewer_a_named_file_that_git_ignores(self):
        self.write(".gitignore", "draft.md\n")
        self.write("draft.md", "an ignored draft\n")

        self.run_main("--file", "draft.md")

        self.assertIn("File: draft.md\n\n     1\tan ignored draft\n", self.reviewer.calls[0]["prompt"])

    def test_gives_the_reviewer_a_named_file_behind_a_link_that_leads_out_of_the_repository(self):
        spec = self.outside_file("specs/a.md", "a linked spec\n")
        os.symlink(os.path.dirname(spec), os.path.join(self.repo, "linked"))
        self.git("add", "linked")

        self.run_main("--file", "linked/a.md")

        self.assertIn("File: linked/a.md\n\n     1\ta linked spec\n", self.reviewer.calls[0]["prompt"])

    def test_looks_for_a_named_file_from_the_repository_root(self):
        self.write("draft.md", "at the root\n")
        self.write("notes/draft.md", "in notes\n")

        self.run_main("-C", os.path.join(self.repo, "notes"), "--file", "draft.md")

        self.assertIn("File: draft.md\n\n     1\tat the root\n", self.reviewer.calls[0]["prompt"])

    def test_gives_a_named_file_in_full_also_when_the_diff_carries_it(self):
        self.write("new.md", "a new line\n")

        self.run_main("--file", "new.md")

        prompt = self.reviewer.calls[0]["prompt"]
        self.assertIn("+a new line\n", prompt)
        self.assertIn("File: new.md\n\n     1\ta new line\n", prompt)

    def test_gives_a_named_file_as_it_stands_in_each_round(self):
        spec = self.outside_file("plan.md", "the first draft\n")
        self.run_main("--file", spec)
        self.outside_file("plan.md", "the second draft\n")

        self.run_main("--file", spec, "--round", "2")

        self.assertIn(f"File: {spec}\n\n     1\tthe second draft\n", self.reviewer.calls[1]["prompt"])
        self.assertNotIn("the first draft", self.reviewer.calls[1]["prompt"])

    def test_numbers_the_lines_of_a_named_file_by_its_newlines_alone(self):
        # Other characters that Python counts as line ends, and a last line without a newline.
        self.write("odd.md", "one\x0cstill one\u2028still one\ntwo")

        self.run_main("--file", "odd.md")

        self.assertTrue(self.reviewer.calls[0]["prompt"].endswith(
            "File: odd.md\n\n     1\tone\x0cstill one\u2028still one\n     2\ttwo\n"))

    # What the brief says about the files that the caller names, with `{paths}` for their paths.
    NAMED_FILES = ("- The agent that made the change named these files, and their whole text is at the end of this brief:"
                   " {paths}. The focus says which of them are under review and which are only there to check the change"
                   " against; take one that it doesn't mention as under review. The text of a file comes without a diff:"
                   " for a file under review, the focus says what changed in it, and where it doesn't, take the whole"
                   " file as new. What the rules below say about the diff or the change holds for the files under review"
                   " too. In the text, each line starts with its line number and a tab, which aren't part of the file."
                   " The text is complete, so don't open these files yourself: some may lie outside what this run can"
                   " read.\n")

    def test_tells_the_reviewer_how_to_take_the_named_files(self):
        spec = self.outside_file("spec.md", "the spec\n")

        self.run_main("--file", "app.py", "--file", spec)

        self.assertIn(self.NAMED_FILES.format(paths=f"app.py, {spec}"), self.reviewer.calls[0]["prompt"])

    def test_has_the_reviewer_take_a_named_file_that_the_focus_leaves_out_as_under_review_and_new(self):
        plan, spec = self.outside_file("plan.md", "the plan\n"), self.outside_file("spec.md", "the spec\n")
        focus = f"Goal: a plan\nFiles: {spec} is only there to check the change against"

        self.run_main("--file", plan, "--file", spec, stdin=stdin_of(focus))

        prompt = self.reviewer.calls[0]["prompt"]
        self.assertIn(f"their whole text is at the end of this brief: {plan}, {spec}.", prompt)
        self.assertIn("take one that it doesn't mention as under review.", prompt)
        self.assertIn("and where it doesn't, take the whole file as new.", prompt)

    def test_keeps_what_it_says_about_the_named_files_when_the_reviewer_rules_are_replaced(self):
        self.config = self.configure(f'[rules]\nreviewer = ["{self.rule_file("mine.md", "Hold back crashes.")}"]\n')

        self.run_main("--file", "app.py")

        self.assertIn(self.NAMED_FILES.format(paths="app.py"), self.reviewer.calls[0]["prompt"])

    def test_says_nothing_about_named_files_when_the_caller_names_none(self):
        self.run_main()

        prompt = self.reviewer.calls[0]["prompt"]
        self.assertNotIn("named these files", prompt)
        self.assertNotIn("Files given in full:", prompt)

    def test_fails_before_calling_the_reviewer_when_a_named_file_does_not_exist(self):
        code, _, err = self.run_main("--file", "app.py", "--file", "docs/gone.md")

        self.assertEqual(code, 1)
        self.assertIn("--file: can't read docs/gone.md: No such file or directory", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_named_directory_and_asks_for_the_files_in_it(self):
        self.write("docs/a.md", "a\n")

        code, _, err = self.run_main("--file", "docs")

        self.assertEqual(code, 1)
        self.assertIn("--file: docs is a directory; name the files in it one by one", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_named_path_that_is_not_a_regular_file(self):
        code, _, err = self.run_main("--file", os.devnull)

        self.assertEqual(code, 1)
        self.assertIn(f"--file: {os.devnull} is not a regular file", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_named_file_that_is_not_utf8_text(self):
        image = self.outside_file("image.png", b"\x89PNG\r\n\x1a\n\xff")

        code, _, err = self.run_main("--file", image)

        self.assertEqual(code, 1)
        self.assertIn(f"--file: {image} is not UTF-8 text", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_named_file_that_holds_nothing(self):
        for text in ("", " \n\t\n"):
            with self.subTest(text=text):
                empty = self.outside_file("empty.md", text)

                code, _, err = self.run_main("--file", empty)

                self.assertEqual(code, 1)
                self.assertIn(f"--file: {empty} is empty", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_an_empty_path_of_a_named_file(self):
        code, _, err = self.run_main("--file", "")

        self.assertEqual(code, 2)
        self.assertIn("argument --file: the value is empty", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_does_not_let_the_reviewer_read_a_named_file_outside_the_repository(self):
        spec = self.outside_file("spec.md", "the spec\n")

        self.run_main("--file", spec)

        call = self.reviewer.calls[0]
        self.assertEqual(call["readable"], [])
        self.assertIn("- Read no files outside the repository: nobody can approve that in this run.\n", call["prompt"])
        self.assertIn("     1\tthe spec\n", call["prompt"])

    def test_names_the_files_given_in_full_in_the_target(self):
        spec = self.outside_file("spec.md", "the spec\n")

        _, out, _ = self.run_main("--path", "app.py", "--file", "app.py", "--file", spec)

        base = self.git("rev-parse", "HEAD")[:12]
        self.assertEqual(out.splitlines()[2],
                         f"Target: repo, {base} to the working tree, only app.py; in full: app.py, {spec}")

    def test_says_in_the_target_that_nothing_changed(self):
        self.git("checkout", "-q", "--", "app.py")

        _, out, _ = self.run_main("--file", "app.py")

        base = self.git("rev-parse", "HEAD")[:12]
        self.assertEqual(out.splitlines()[2], f"Target: repo, no changes since {base}; in full: app.py")

    def test_reviews_a_named_file_outside_any_repository_in_the_directory_it_runs_in(self):
        notes = os.path.dirname(self.outside_file("notes/plan.md", "the plan\n"))

        with chdir(notes):
            code, out, err = self.run_main("-C", ".", "--file", "plan.md")

        self.assertEqual(code, 0, err)
        call = self.reviewer.calls[0]
        self.assertEqual(call["cwd"], notes)
        self.assertIn(f"- This run is in {notes}, which isn't in a git repository, so this review has no diff. Read"
                      " whatever in that directory you need for context.\n", call["prompt"])
        self.assertNotIn("Diff under review:", call["prompt"])
        self.assertTrue(call["prompt"].endswith("Files given in full:\n\nFile: plan.md\n\n     1\tthe plan\n"),
                        call["prompt"][-200:])
        self.assertEqual(out.splitlines()[2], "Target: notes, not a git repository; in full: plan.md")

    def test_holds_a_review_outside_any_repository_to_the_directory_it_runs_in(self):
        notes = os.path.dirname(self.outside_file("notes/plan.md", "the plan\n"))

        self.run_main("-C", notes, "--file", "plan.md")

        call = self.reviewer.calls[0]
        self.assertEqual(call["readable"], [])
        self.assertIn("- Read no files outside the directory this run is in: nobody can approve that in this run.\n",
                      call["prompt"])
        self.assertIn("- The change must follow the project's own instructions and conventions, which you'll find in"
                      " the directory this run is in. Review the change against them.\n", call["prompt"])

    def test_fails_outside_any_repository_when_the_caller_names_no_file(self):
        notes = os.path.dirname(self.outside_file("notes/plan.md", "the plan\n"))

        code, _, err = self.run_main("-C", notes)

        self.assertEqual(code, 1)
        self.assertIn(f"nothing to review: {notes} isn't in a git repository", err)
        self.assertIn("name each file to review with --file", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_base_or_a_path_outside_any_repository(self):
        notes = os.path.dirname(self.outside_file("notes/plan.md", "the plan\n"))
        for option in (("--base", "main"), ("--path", "plan.md")):
            with self.subTest(option=option[0]):
                code, _, err = self.run_main("-C", notes, "--file", "plan.md", *option)

                self.assertEqual(code, 1)
                self.assertIn(f"--base and --path work only in a git repository, and {notes} isn't in one", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_does_not_take_a_repository_that_git_cannot_open_for_no_repository(self):
        gone = os.path.join(os.path.realpath(self.tmp.name), "gone")
        broken = os.path.dirname(self.outside_file("broken/.git", f"gitdir: {gone}\n"))
        self.outside_file("broken/plan.md", "the plan\n")

        code, _, err = self.run_main("-C", broken, "--file", "plan.md")

        self.assertEqual(code, 1)
        self.assertIn("review: git rev-parse failed: fatal: ", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_does_not_take_a_repository_that_the_environment_misplaces_for_no_repository(self):
        gone = os.path.join(os.path.realpath(self.tmp.name), "gone")

        with mock.patch.dict(os.environ, {"GIT_DIR": gone}):
            code, _, err = self.run_main("--file", "app.py")

        self.assertEqual(code, 1)
        self.assertIn("review: git rev-parse failed: fatal: ", err)
        self.assertIn(gone, err)
        self.assertEqual(self.reviewer.calls, [])

    def test_fails_when_git_is_not_installed(self):
        notes = os.path.dirname(self.outside_file("notes/plan.md", "the plan\n"))

        with mock.patch.dict(os.environ, {"PATH": notes}):
            code, _, err = self.run_main("-C", notes, "--file", "plan.md")

        self.assertEqual(code, 1)
        self.assertIn("can't run git", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_has_the_first_listed_agent_review_a_change_by_another(self):
        code, _, _ = self.run_main(author="maker")

        self.assertEqual(code, 0)
        self.assertEqual(len(self.reviewer.calls), 1)
        self.assertEqual(self.maker.calls, [])

    def test_has_the_next_listed_agent_review_a_change_by_the_first(self):
        code, out, _ = self.run_main(author="stub")

        self.assertEqual(code, 0)
        self.assertEqual(self.reviewer.calls, [])
        self.assertEqual(len(self.maker.calls), 1)
        self.assertEqual(out.splitlines()[1], "Reviewer: maker, maker-default")

    def test_has_an_agent_listed_alone_review_its_own_change_in_a_run_of_its_adapter(self):
        self.config = self.configure(reviewers=("maker",))

        code, out, _ = self.run_main(author="maker")

        self.assertEqual(code, 0)
        self.assertEqual(len(self.maker.calls), 1)
        self.assertEqual(self.reviewer.calls, [])
        self.assertEqual(out.splitlines()[1], "Reviewer: maker, maker-default")

    def test_uses_the_model_that_the_configuration_names_for_the_reviewer(self):
        self.config = self.configure('[agents.stub]\nmodel = "stub-configured"\n')

        self.run_main()
        self.run_main("--model", "stub-large")

        self.assertEqual([call["model"] for call in self.reviewer.calls], ["stub-configured", "stub-large"])

    # Both tiers' pairs for "stub", the reviewer of what "maker" makes.
    BOTH_TIERS = ('[agents.stub]\nmodel = "stub-regular"\neffort = "low"\n'
                  '[agents.stub.high-risk]\nmodel = "stub-strong"\neffort = "max"\n')

    def reviewed_with(self):
        """The model and the effort of each call to the stand-in reviewer, in order."""
        return [(call["model"], call["effort"]) for call in self.reviewer.calls]

    def test_runs_a_regular_review_with_the_pair_for_regular_changes(self):
        self.config = self.configure(self.BOTH_TIERS)

        code, out, _ = self.run_main("--tier", "regular", "--round", "1")

        self.assertEqual(code, 0)
        self.assertEqual(self.reviewed_with(), [("stub-regular", "low")])
        self.assertEqual(out.splitlines()[1], "Reviewer: stub, stub-regular, effort low")

    def test_runs_a_high_risk_review_with_the_pair_for_high_risk_changes(self):
        self.config = self.configure(self.BOTH_TIERS)

        code, out, _ = self.run_main("--tier", "high-risk", "--round", "1")

        self.assertEqual(code, 0)
        self.assertEqual(self.reviewed_with(), [("stub-strong", "max")])
        self.assertEqual(out.splitlines()[1], "Reviewer: stub, stub-strong, effort max")

    def test_runs_a_high_risk_review_with_the_regular_pair_when_the_configuration_gives_no_other(self):
        self.config = self.configure('[agents.stub]\nmodel = "stub-regular"\neffort = "low"\n')

        code, _, _ = self.run_main("--tier", "high-risk", "--round", "1")

        self.assertEqual(code, 0)
        self.assertEqual(self.reviewed_with(), [("stub-regular", "low")])

    def test_sets_no_effort_when_the_configuration_gives_the_reviewer_none(self):
        self.config = self.configure('[agents.stub]\nmodel = "stub-regular"\n')

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(self.reviewed_with(), [("stub-regular", None)])
        self.assertEqual(out.splitlines()[1], "Reviewer: stub, stub-regular")

    def test_reviews_a_regular_change_the_high_risk_way_with_the_pair_for_regular_changes(self):
        self.config = self.configure(self.BOTH_TIERS)

        code, out, _ = self.run_main("--tier", "high-risk", "--change-tier", "regular", "--round", "3")

        self.assertEqual(code, 0)
        self.assertEqual(self.reviewed_with(), [("stub-regular", "low")])
        self.assertEqual(out.splitlines()[1], "Reviewer: stub, stub-regular, effort low")

    def test_keeps_the_limit_of_rounds_of_the_tier_whose_way_the_review_follows(self):
        code, _, err = self.run_main("--tier", "regular", "--change-tier", "high-risk", "--round", "3")

        self.assertEqual(code, 2)
        self.assertIn("past the regular tier's limit of 2 rounds", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_change_tier_it_does_not_know(self):
        code, _, err = self.run_main("--change-tier", "small")

        self.assertEqual(code, 2)
        self.assertIn("--change-tier", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_runs_with_the_effort_asked_for_and_the_model_that_the_configuration_gives_the_tier(self):
        self.config = self.configure(self.BOTH_TIERS)

        code, out, _ = self.run_main("--tier", "regular", "--round", "1", "--effort", "max")

        self.assertEqual(code, 0)
        self.assertEqual(self.reviewed_with(), [("stub-regular", "max")])
        self.assertEqual(out.splitlines()[1], "Reviewer: stub, stub-regular, effort max")

    def test_runs_with_the_model_asked_for_and_the_effort_that_the_configuration_gives_the_tier(self):
        self.config = self.configure(self.BOTH_TIERS)

        self.run_main("--tier", "high-risk", "--round", "1", "--model", "stub-large")

        self.assertEqual(self.reviewed_with(), [("stub-large", "max")])

    def test_runs_with_the_effort_asked_for_when_the_configuration_gives_none(self):
        code, _, _ = self.run_main("--effort", "max")

        self.assertEqual(code, 0)
        self.assertEqual(self.reviewed_with(), [("stub-default", "max")])

    def test_refuses_an_effort_that_wissel_does_not_set_for_the_reviewer_and_lists_the_ones_it_does(self):
        code, _, err = self.run_main("--effort", "xhig")

        self.assertEqual(code, 2)
        self.assertIn("--effort: 'xhig' isn't an effort that wissel sets for stub, the reviewer here; use one of:"
                      " low, high, max", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_an_effort_for_a_reviewer_that_wissel_sets_none_for(self):
        code, _, err = self.run_main("--effort", "high", author="stub")

        self.assertEqual(code, 2)
        self.assertIn("--effort: wissel sets no effort for maker, the reviewer here; choose a model with --model"
                      " instead", err)
        self.assertEqual(self.maker.calls, [])

    def test_reports_a_fault_in_the_configuration_before_one_in_the_effort(self):
        self.config = self.configure('[agents.stub]\neffort = "xhig"\n')

        code, _, err = self.run_main("--effort", "bogus")

        self.assertEqual(code, 1)
        self.assertIn("[agents.stub] effort: 'xhig' isn't an effort", err)
        self.assertNotIn("bogus", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_names_no_effort_for_a_reviewer_that_wissel_sets_none_for(self):
        self.config = self.configure('[agents.maker]\nmodel = "maker-regular"\n')

        code, out, _ = self.run_main(author="stub")

        self.assertEqual(code, 0)
        self.assertEqual([(call["model"], call["effort"]) for call in self.maker.calls], [("maker-regular", None)])
        self.assertEqual(out.splitlines()[1], "Reviewer: maker, maker-regular")

    def test_refuses_the_third_round_of_a_regular_review_and_hands_it_to_the_user(self):
        code, _, err = self.run_main("--tier", "regular", "--round", "3")

        self.assertEqual(code, 2)
        self.assertIn("past the regular tier's limit of 2 rounds", err)
        self.assertIn("ask the user", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_runs_the_fifth_round_of_a_high_risk_review(self):
        code, _, _ = self.run_main("--tier", "high-risk", "--round", "5")

        self.assertEqual(code, 0)
        self.assertEqual(len(self.reviewer.calls), 1)

    def test_refuses_the_sixth_round_of_a_high_risk_review(self):
        code, _, err = self.run_main("--tier", "high-risk", "--round", "6")

        self.assertEqual(code, 2)
        self.assertIn("past the high-risk tier's limit of 5 rounds", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_runs_a_round_past_the_limit_once_the_user_agrees(self):
        code, _, _ = self.run_main("--tier", "regular", "--round", "3", "--extended")

        self.assertEqual(code, 0)
        self.assertEqual(len(self.reviewer.calls), 1)

    def test_stops_checking_the_limit_once_the_user_agrees(self):
        code, _, _ = self.run_main("--tier", "regular", "--round", "40", "--extended")

        self.assertEqual(code, 0)
        self.assertEqual(len(self.reviewer.calls), 1)

    def test_refuses_a_round_that_is_not_a_positive_whole_number(self):
        code, _, err = self.run_main("--round", "0")

        self.assertEqual(code, 2)
        self.assertIn("--round", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_tier_it_does_not_know(self):
        code, _, err = self.run_main("--tier", "low")

        self.assertEqual(code, 2)
        self.assertIn("--tier", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_requires_the_tier_and_the_round(self):
        code, _, err = self.run_main(tier_and_round=())

        self.assertEqual(code, 2)
        self.assertIn("--tier", err)
        self.assertIn("--round", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_an_empty_configuration_path(self):
        code, _, err = self.run_main("--config", "")

        self.assertEqual(code, 2)
        self.assertIn("--config", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_an_empty_base(self):
        code, _, err = self.run_main("--base", "")

        self.assertEqual(code, 2)
        self.assertIn("--base", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_an_empty_directory(self):
        code, _, err = self.run_main("-C", "")

        self.assertEqual(code, 2)
        self.assertIn("-C", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_an_empty_model(self):
        code, _, err = self.run_main("--model", " ")

        self.assertEqual(code, 2)
        self.assertIn("--model", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_standard_input_without_a_focus(self):
        for focus in ("", " \n\t\n"):
            with self.subTest(focus=focus):
                code, _, err = self.run_main(stdin=stdin_of(focus))

                self.assertEqual(code, 2)
                self.assertIn("standard input is empty; give the focus on standard input", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_focus_that_is_not_utf8_text(self):
        code, _, err = self.run_main(stdin=stdin_of(b"Goal: \xff\xfe"))

        self.assertEqual(code, 2)
        self.assertIn("standard input is not UTF-8 text; give the focus on standard input", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_terminal_as_standard_input_without_waiting_for_a_focus(self):
        terminal = mock.Mock()
        terminal.isatty.return_value = True

        code, _, err = self.run_main(stdin=terminal)

        self.assertEqual(code, 2)
        self.assertIn("standard input is a terminal; give the focus on standard input", err)
        terminal.buffer.read.assert_not_called()
        self.assertEqual(self.reviewer.calls, [])

    def test_refuses_a_focus_given_as_an_argument(self):
        code, _, err = self.run_main("Goal: make add subtract")

        self.assertEqual(code, 2)
        self.assertIn("unrecognized arguments", err)
        self.assertEqual(self.reviewer.calls, [])

    def test_says_so_when_the_reviewer_reports_no_model(self):
        self.reviewer.returns(model="")

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[1], "Reviewer: stub, model not reported")

    def test_refuses_an_author_it_has_no_adapter_for(self):
        code, _, err = self.run_main(author="nobody")

        self.assertEqual(code, 2)
        self.assertIn("nobody", err)
        self.assertEqual(self.reviewer.calls + self.maker.calls, [])


class ScriptTest(RepoTestCase):
    """The script run as a command, with stand-ins for agy and codex first on PATH."""

    def setUp(self):
        super().setUp()
        self.write("app.py", "def add(a, b):\n    return a - b\n")
        self.bin = os.path.join(os.path.realpath(self.tmp.name), "bin")
        os.makedirs(self.bin)
        for name in ("agy", "codex"):
            command = os.path.join(self.bin, name)
            with open(command, "w", encoding="utf-8") as f:
                f.write(FAKE_COMMAND.format(python=sys.executable))
            os.chmod(command, os.stat(command).st_mode | stat.S_IXUSR)
        self.config = self.write_config('[roles]\nreviewers = ["agy", "claude"]\n')

    def run_script(self, stdout, focus="Goal: test", redirection=None):
        """Run the command in a shell with the focus in a here-document, or with `redirection` in its place."""
        with open(os.path.join(self.bin, "plan.json"), "w", encoding="utf-8") as f:
            json.dump({"stdout": stdout, "stderr": "", "exit": 0, "sleep": 0}, f)
        script = os.path.join(os.path.dirname(os.path.abspath(review.__file__)), "review.py")
        command = shlex.join([sys.executable, script, "--author", "claude", "--config", self.config,
                              "--tier", "regular", "--round", "1"])
        # A shell and a quoted here-document, the way references/review.md has callers pass the focus, and
        # one pipe for both streams, the way an agent's background command captures them.
        redirection = redirection or f"<<'WISSEL_FOCUS'\n{focus}\nWISSEL_FOCUS\n"
        return subprocess.run(
            ["/bin/sh", "-c", f"{command} {redirection}"], cwd=self.repo,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
            # HOME and CODEX_HOME, so that the adapter finds no agent's settings file of the machine that runs the test.
            env={**os.environ, "PATH": self.bin + os.pathsep + os.environ["PATH"],
                 "HOME": os.path.realpath(self.tmp.name), "CODEX_HOME": ""},
        )

    def brief(self):
        """The brief that the stand-in for agy got on its standard input."""
        with open(os.path.join(self.bin, "call.json"), encoding="utf-8") as f:
            return json.loads(json.load(f)["stdin"])["message"]["content"]

    def test_gives_the_reviewer_a_focus_from_a_here_document_as_it_is_written(self):
        focus = "Goal: don't expand \"$HOME\", `date`, or $(date)\nScrutinize: what's 'quoted' \\ and $unset"

        result = self.run_script(agy_stream(response="Verdict: approve\n\n## Findings\n\nNone.\n"), focus)

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn(f"Focus, from the agent that made the change:\n\n{focus}\n\nDiff under review:", self.brief())

    def test_refuses_a_closed_standard_input_without_calling_the_reviewer(self):
        result = self.run_script(agy_stream(response="Verdict: approve\n\n## Findings\n\nNone.\n"), redirection="<&-")

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("standard input is closed; give the focus on standard input", result.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.bin, "call.json")))

    def test_prints_the_header_and_exits_zero_for_a_review(self):
        result = self.run_script(agy_stream(response="Verdict: approve\n\n## Findings\n\nNone.\n"))

        self.assertEqual(result.returncode, 0)
        # After the line that says the reviewer starts, which is on standard error.
        self.assertEqual(result.stdout.splitlines()[1:][3], "Verdict: approve")

    @unittest.skipUnless(sys.platform == "darwin", "wissel runs codex only on macOS")
    def test_names_the_model_that_it_gave_codex_which_reports_none(self):
        self.config = self.write_config('[roles]\nreviewers = ["codex"]\n[agents.codex]\nmodel = "gpt-6-luna"\n')

        result = self.run_script(codex_stream(response="Verdict: approve\n\n## Findings\n\nNone.\n"))

        self.assertEqual(result.returncode, 0, result.stdout)
        # After the line that says the reviewer starts, which is on standard error.
        self.assertEqual(result.stdout.splitlines()[1:3], ["# Review", "Reviewer: codex, gpt-6-luna"])

    def test_prints_what_the_reviewer_wrote_before_the_reason_it_failed(self):
        result = self.run_script(agy_stream(response="I could not read the diff.\n"))

        self.assertEqual(result.returncode, 1)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[-1], "review: no verdict on the first line of the reviewer's response")
        self.assertLess(lines.index("> I could not read the diff."), len(lines) - 1)

    def test_prints_the_review_before_the_warning_that_it_has_no_usage_to_report(self):
        result = self.run_script(agy_stream(response="Verdict: approve\n\n## Findings\n\nNone.\n", usage={}))

        self.assertEqual(result.returncode, 0)
        # After the line that says the reviewer starts, which is on standard error.
        lines = result.stdout.splitlines()[1:]
        self.assertEqual(lines[0], "# Review")
        self.assertTrue(lines[-1].startswith("review: no usage to report"), lines[-1])

    def test_leaves_no_bytecode_beside_the_script(self):
        self.run_script(agy_stream(response="Verdict: approve\n\n## Findings\n\nNone.\n"))

        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(os.path.abspath(review.__file__)), "__pycache__")))


if __name__ == "__main__":
    unittest.main()
