"""Tests for opinion.py, with stand-in agents, in and outside a temporary git repository."""

import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest import mock

import support  # noqa: F401 -- puts the skill's scripts on sys.path
import agents
import opinion
from test_agents import FAKE_COMMAND, agy_stream, codex_stream
from test_review import USAGE_LINE, StubReviewer, stdin_of

QUESTION = "Should the cache key include the locale? Options: A, keep it out; B, add it."
ANSWER = "B, because two locales would otherwise share one entry.\n"


class OpinionTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # realpath, because git prints the repository root with symlinks resolved.
        self.root = os.path.realpath(tmp.name)
        self.repo = os.path.join(self.root, "repo")
        os.makedirs(os.path.join(self.repo, "src"))
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.plain = os.path.join(self.root, "plain")
        os.makedirs(self.plain)
        self.config = self.configure()

    def configure(self, extra="", reviewers=("stub", "maker")):
        """Write the configuration: the list of reviewers, by default "stub" and then "maker", and any extra tables."""
        path = os.path.join(self.root, "config.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f'[roles]\nreviewers = {json.dumps(reviewers)}\n{extra}')
        return path


class MainTest(OpinionTestCase):
    def setUp(self):
        super().setUp()
        self.stub = StubReviewer()
        self.stub.returns(response=ANSWER)
        self.maker = StubReviewer("maker", efforts=())
        self.maker.returns(response=ANSWER)
        patcher = mock.patch.dict(agents.AGENTS, {"stub": self.stub, "maker": self.maker})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_main(self, *args, author="maker", directory=None, question=QUESTION):
        """Run the command with the question on standard input."""
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), mock.patch.object(sys, "stdin", stdin_of(question)):
            try:
                opinion.main(["--author", author, "-C", directory or self.repo, "--config", self.config, *args])
                code = 0
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def test_asks_the_first_listed_agent_when_another_asks(self):
        code, _, _ = self.run_main(author="maker")

        self.assertEqual(code, 0)
        self.assertEqual(len(self.stub.calls), 1)
        self.assertEqual(self.maker.calls, [])

    def test_asks_the_next_listed_agent_when_the_first_asks(self):
        code, _, _ = self.run_main(author="stub")

        self.assertEqual(code, 0)
        self.assertEqual(self.stub.calls, [])
        self.assertEqual(len(self.maker.calls), 1)

    def test_asks_an_agent_listed_alone_in_a_run_of_its_own_adapter(self):
        self.config = self.configure(reviewers=("maker",))

        code, out, _ = self.run_main(author="maker")

        self.assertEqual(code, 0)
        self.assertEqual(len(self.maker.calls), 1)
        self.assertEqual(self.stub.calls, [])
        self.assertEqual(out.splitlines()[1], "From: maker, maker-default")

    def test_tells_the_agent_that_the_question_comes_from_another_session(self):
        self.run_main()

        prompt = self.stub.calls[0]["prompt"]
        self.assertTrue(prompt.startswith("An agent in another session asks for your opinion on the question below,"
                                          " because its user wants a second opinion.\n"), prompt[:120])
        self.assertIn("the user weighs both opinions and decides", prompt)

    def test_prints_the_title_who_answered_and_the_answer(self):
        code, out, _ = self.run_main()

        lines = out.splitlines()
        self.assertEqual(code, 0)
        self.assertEqual(lines[:2], ["# Opinion", "From: stub, stub-default"])
        self.assertIn(ANSWER, out)

    def test_prints_no_verdict_line(self):
        _, out, _ = self.run_main()

        self.assertEqual([line for line in out.splitlines() if line.startswith("Verdict:")], [])

    def test_gives_the_agent_the_question(self):
        self.run_main()

        self.assertIn(QUESTION, self.stub.calls[0]["prompt"])

    def test_tells_the_agent_every_rule_of_a_read_only_run(self):
        self.run_main()

        prompt = self.stub.calls[0]["prompt"]
        for rule in ("Only read files.", "don't edit, create, or delete anything", "Don't run shell commands",
                     "Read no files outside the directory this run is in",
                     "Don't search the web, open URLs, or call MCP tools",
                     "don't start subagents, workflows, or scheduled tasks"):
            self.assertIn(rule, prompt)
        self.assertEqual(self.stub.calls[0]["readable"], [])

    def test_tells_an_agent_that_reads_files_with_commands_to_run_them_only_to_read(self):
        self.stub.reads_with_commands = True

        self.run_main()

        prompt = self.stub.calls[0]["prompt"]
        self.assertIn("\n- Only read files. This run gives you no file-reading tool, so read them with shell commands, such"
                      " as `cat`, `sed -n`, `rg`, and `ls`, and run a command only to read.", prompt)
        self.assertIn("\n- Read no files outside the directory this run is in: nobody can approve that in this run.\n",
                      prompt)
        self.assertNotIn("Don't run shell commands", prompt)

    def test_asks_for_a_judgment_its_reasons_what_to_check_and_what_is_unsure(self):
        self.run_main()

        prompt = self.stub.calls[0]["prompt"]
        for part in ("your judgment", "the reasons for it", "what you would check", "where you aren't sure"):
            self.assertIn(part, prompt)

    def test_asks_the_agent_to_mark_what_it_inferred(self):
        self.run_main()

        self.assertIn("Mark what you inferred rather than read as an inference.", self.stub.calls[0]["prompt"])

    def test_asks_the_agent_to_answer_in_the_language_that_the_configuration_names(self):
        self.config = self.configure('[reply]\nlanguage = "Simplified Chinese"\n')

        self.run_main()

        self.assertIn("Reply in Simplified Chinese with your judgment", self.stub.calls[0]["prompt"])

    def test_asks_the_agent_to_answer_in_english_when_the_configuration_names_no_language(self):
        self.run_main()

        self.assertIn("Reply in English with your judgment", self.stub.calls[0]["prompt"])

    def test_prints_the_same_answer_as_without_show_when_the_configuration_sets_show_to_false(self):
        _, without_show, _ = self.run_main()
        self.config = self.configure('[reply]\nshow = false\n')

        code, out, err = self.run_main()

        self.assertEqual(code, 0, err)
        self.assertEqual(out, without_show)

    def test_prints_an_answer_in_chinese_under_the_english_header(self):
        self.stub.returns(response="选 B：不然两种语言会共用一条缓存。\n")

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[:4], ["# Opinion", "From: stub, stub-default", "",
                                                "选 B：不然两种语言会共用一条缓存。"])

    def test_runs_in_the_given_directory_of_a_repository(self):
        self.run_main(directory=os.path.join(self.repo, "src"))

        self.assertEqual(self.stub.calls[0]["cwd"], os.path.join(self.repo, "src"))

    def test_runs_in_a_directory_outside_any_repository(self):
        code, _, _ = self.run_main(directory=self.plain)

        self.assertEqual(code, 0)
        self.assertEqual(self.stub.calls[0]["cwd"], self.plain)

    def test_uses_the_model_the_configuration_names_unless_told_otherwise(self):
        self.config = self.configure('[agents.stub]\nmodel = "stub-configured"\n')

        self.run_main()
        self.run_main("--model", "stub-large")

        self.assertEqual([call["model"] for call in self.stub.calls], ["stub-configured", "stub-large"])

    def test_uses_the_agents_own_model_when_the_configuration_names_none(self):
        self.run_main()

        self.assertEqual(self.stub.calls[0]["model"], "stub-default")

    def test_runs_with_the_pair_for_regular_changes_whatever_the_high_risk_table_says(self):
        self.config = self.configure('[agents.stub]\nmodel = "stub-regular"\neffort = "high"\n'
                                     '[agents.stub.high-risk]\nmodel = "stub-strong"\neffort = "max"\n')

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual((self.stub.calls[0]["model"], self.stub.calls[0]["effort"]), ("stub-regular", "high"))
        self.assertEqual(out.splitlines()[1], "From: stub, stub-regular, effort high")

    def test_runs_with_the_effort_asked_for(self):
        self.config = self.configure('[agents.stub]\nmodel = "stub-regular"\neffort = "high"\n')

        code, out, _ = self.run_main("--effort", "max")

        self.assertEqual(code, 0)
        self.assertEqual((self.stub.calls[0]["model"], self.stub.calls[0]["effort"]), ("stub-regular", "max"))
        self.assertEqual(out.splitlines()[1], "From: stub, stub-regular, effort max")

    def test_refuses_a_tier_since_an_opinion_has_none(self):
        for option in ("--change-tier", "--tier"):
            with self.subTest(option=option):
                code, _, err = self.run_main(option, "regular")

                self.assertEqual(code, 2)
                self.assertIn("unrecognized arguments", err)
        self.assertEqual(self.stub.calls, [])

    def test_refuses_an_effort_for_an_agent_that_wissel_sets_none_for(self):
        code, _, err = self.run_main("--effort", "high", author="stub")

        self.assertEqual(code, 2)
        self.assertIn("--effort: wissel sets no effort for maker, the reviewer here; choose a model with --model"
                      " instead", err)
        self.assertEqual(self.maker.calls, [])

    def test_refuses_an_effort_that_wissel_does_not_set_for_the_agent(self):
        code, _, err = self.run_main("--effort", "xhig")

        self.assertEqual(code, 2)
        self.assertIn("--effort: 'xhig' isn't an effort that wissel sets for stub, the reviewer here", err)
        self.assertEqual(self.stub.calls, [])

    def test_sets_no_effort_when_the_configuration_gives_the_agent_none(self):
        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertIsNone(self.stub.calls[0]["effort"])
        self.assertEqual(out.splitlines()[1], "From: stub, stub-default")

    def test_passes_on_the_time_limit(self):
        self.run_main("--timeout", "90")

        self.assertEqual(self.stub.calls[0]["timeout"], 90)

    def test_gives_the_agent_30_minutes_without_output_and_an_hour_in_all_by_default(self):
        self.run_main()

        self.assertEqual((self.stub.calls[0]["idle_timeout"], self.stub.calls[0]["timeout"]), (1800, 3600))

    def test_passes_on_both_time_limits_given_for_this_run(self):
        self.run_main("--idle-timeout", "600", "--timeout", "7200")

        self.assertEqual((self.stub.calls[0]["idle_timeout"], self.stub.calls[0]["timeout"]), (600, 7200))

    def test_prints_the_start_and_a_status_line_a_minute_on_standard_error(self):
        self.stub.progress = [(75.0, 12.0)]

        code, out, err = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(err.splitlines(), [
            "opinion: starting stub, which is stopped after 1800 seconds without output or after 3600 seconds in all",
            "opinion: stub has run for 1 min; its last output came 12 s ago",
        ])
        self.assertEqual(out.splitlines()[:2], ["# Opinion", "From: stub, stub-default"])

    def test_ends_with_what_the_run_used(self):
        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[-1], USAGE_LINE)

    def test_writes_no_file_that_records_the_usage(self):
        # XDG_STATE_HOME is where a command that kept a record of its runs would put it.
        state = os.path.join(self.root, "state")
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": state}):
            code, _, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertFalse(os.path.exists(state))

    def test_refuses_the_options_that_served_the_ledger(self):
        for option in (("--subject", "cache key"), ("--project", "demo"), ("--no-record",)):
            with self.subTest(option=option[0]):
                code, _, err = self.run_main(*option)

                self.assertEqual(code, 2)
                self.assertIn("unrecognized arguments", err)
        self.assertEqual(self.stub.calls, [])

    def test_says_so_without_estimating_when_the_agent_reported_no_usage(self):
        self.stub.returns(response=ANSWER, usage={})

        code, out, err = self.run_main()

        self.assertEqual(code, 0)
        self.assertIn(ANSWER, out)
        self.assertIn("no usage to report: stub reported no usage", err)
        self.assertNotIn("tokens", out)

    def test_fails_and_reports_the_usage_of_a_run_with_an_empty_answer(self):
        self.stub.returns(response="", problem="stub returned an empty response after denying: command")

        code, out, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertNotIn("# Opinion", out)
        self.assertIn("empty response after denying: command", err)
        self.assertEqual(out.splitlines()[-1], USAGE_LINE)

    def test_fails_when_the_run_ended_with_an_error(self):
        self.stub.returns(response="Partial answer.\n", problem="stub ended the run with status TIMEOUT")

        code, out, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertNotIn("Partial answer.", out)
        self.assertIn("status TIMEOUT", err)

    def test_fails_when_the_agent_cannot_be_run(self):
        self.stub.error = agents.AgentError("stub timed out after 90 seconds")

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn("timed out", err)

    def test_fails_and_says_why_when_the_agent_printed_nothing_for_too_long(self):
        self.stub.error = agents.TimedOut("stub printed nothing for 1800 seconds and was stopped", "", "")

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertEqual(err.splitlines()[-1], "opinion: stub printed nothing for 1800 seconds and was stopped")

    def test_fails_without_the_answer_when_the_read_only_boundary_did_not_hold(self):
        self.stub.returns(response=ANSWER, held=False,
                          problem="the read-only boundary of stub's run didn't hold: the run had tools beyond Read: Bash")

        code, out, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertNotIn(ANSWER.strip(), out)
        self.assertIn("the run had tools beyond Read: Bash", err)
        self.assertIn("Don't rerun this opinion", err)
        self.assertEqual(out.splitlines()[-1], USAGE_LINE)

    def test_asks_all_the_same_when_a_rule_file_in_the_configuration_does_not_exist(self):
        missing = os.path.join(self.root, "rules", "GONE.md")
        self.config = self.configure(f'[rules]\nreviewer = ["{missing}"]\nimplementer = ["{missing}"]\n')

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertIn(ANSWER, out)

    def test_fails_with_1_before_asking_when_the_configuration_is_missing(self):
        self.config = os.path.join(self.root, "no-such-config.toml")

        code, _, err = self.run_main()

        self.assertEqual(code, 1)
        self.assertIn("no-such-config.toml", err)
        self.assertEqual(self.stub.calls + self.maker.calls, [])

    def test_fails_with_1_before_asking_when_the_directory_does_not_exist(self):
        missing = os.path.join(self.root, "no-such-dir")

        code, _, err = self.run_main(directory=missing)

        self.assertEqual(code, 1)
        self.assertIn(f"no directory at {missing}", err)
        self.assertEqual(self.stub.calls + self.maker.calls, [])

    def test_refuses_an_author_it_has_no_adapter_for(self):
        code, _, err = self.run_main(author="nobody")

        self.assertEqual(code, 2)
        self.assertIn("nobody", err)
        self.assertEqual(self.stub.calls + self.maker.calls, [])

    def test_says_so_when_the_agent_reports_no_model(self):
        self.stub.returns(response=ANSWER, model="")

        code, out, _ = self.run_main()

        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[1], "From: stub, model not reported")

    def test_refuses_standard_input_without_a_question(self):
        for question in ("", "  \n"):
            with self.subTest(question=question):
                code, _, err = self.run_main(question=question)

                self.assertEqual(code, 2)
                self.assertIn("standard input is empty; give the question on standard input", err)
        self.assertEqual(self.stub.calls + self.maker.calls, [])

    def test_refuses_a_question_given_as_an_argument(self):
        code, _, err = self.run_main(QUESTION)

        self.assertEqual(code, 2)
        self.assertIn("unrecognized arguments", err)
        self.assertEqual(self.stub.calls + self.maker.calls, [])


class ScriptTest(OpinionTestCase):
    """The script run as a command, with stand-ins for agy and codex first on PATH."""

    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.root, "bin")
        os.makedirs(self.bin)
        for name in ("agy", "codex"):
            command = os.path.join(self.bin, name)
            with open(command, "w", encoding="utf-8") as f:
                f.write(FAKE_COMMAND.format(python=sys.executable))
            os.chmod(command, os.stat(command).st_mode | stat.S_IXUSR)
        self.config = os.path.join(self.root, "script-config.toml")
        with open(self.config, "w", encoding="utf-8") as f:
            f.write('[roles]\nreviewers = ["agy", "claude"]\n')

    def run_script(self, stdout, question=QUESTION):
        with open(os.path.join(self.bin, "plan.json"), "w", encoding="utf-8") as f:
            json.dump({"stdout": stdout, "stderr": "", "exit": 0, "sleep": 0}, f)
        script = os.path.join(os.path.dirname(os.path.abspath(opinion.__file__)), "opinion.py")
        command = shlex.join([sys.executable, script, "--author", "claude", "--config", self.config])
        # A shell and a quoted here-document, the way references/opinion.md has callers pass the question.
        return subprocess.run(
            ["/bin/sh", "-c", f"{command} <<'WISSEL_QUESTION'\n{question}\nWISSEL_QUESTION\n"], cwd=self.plain,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
            # HOME and CODEX_HOME, so that the adapter finds no agent's settings file of the machine that runs the test.
            env={**os.environ, "PATH": self.bin + os.pathsep + os.environ["PATH"], "HOME": self.root,
                 "CODEX_HOME": ""},
        )

    def test_gives_the_agent_a_question_from_a_here_document_as_it_is_written(self):
        question = "Isn't \"$HOME\" expanded by `sh`, or by $(date)?\nIt's 'quoted' \\ and $unset."

        result = self.run_script(agy_stream(response=ANSWER), question)

        self.assertEqual(result.returncode, 0, result.stdout)
        with open(os.path.join(self.bin, "call.json"), encoding="utf-8") as f:
            brief = json.loads(json.load(f)["stdin"])["message"]["content"]
        self.assertTrue(brief.endswith(f"The question:\n\n{question}"), brief[-200:])

    def test_prints_the_opinion_and_exits_zero(self):
        result = self.run_script(agy_stream(response=ANSWER))

        self.assertEqual(result.returncode, 0, result.stdout)
        # After the line that says the agent starts, which is on standard error.
        self.assertEqual(result.stdout.splitlines()[1:3], ["# Opinion", "From: agy, gemini-4-neon-xhigh"])

    @unittest.skipUnless(sys.platform == "darwin", "wissel runs codex only on macOS")
    def test_reports_no_model_when_it_left_the_choice_to_codex(self):
        self.config = self.configure(reviewers=("codex",))

        result = self.run_script(codex_stream(response=ANSWER))

        self.assertEqual(result.returncode, 0, result.stdout)
        # After the line that says the agent starts, which is on standard error.
        self.assertEqual(result.stdout.splitlines()[1:3], ["# Opinion", "From: codex, model not reported"])

    def test_leaves_no_bytecode_beside_the_script(self):
        self.run_script(agy_stream(response=ANSWER))

        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(os.path.abspath(opinion.__file__)),
                                                     "__pycache__")))


if __name__ == "__main__":
    unittest.main()
