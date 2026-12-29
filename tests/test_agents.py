"""Tests for agents.py against a stand-in for each agent's command.

Run from anywhere: python3 -I -B -m unittest discover -s <this directory>
"""

import argparse
import contextlib
import io
import json
import os
import stat
import sys
import tempfile
import time
import tomllib
import unittest
from unittest import mock

import support  # noqa: F401 -- puts the skill's scripts on sys.path
import agents
import cli

RUN_ID = "01234567-89ab-4cde-8f01-23456789abcd"
AGY_USAGE = {"input_tokens": 16802, "output_tokens": 272, "thinking_tokens": 205,
             "cache_read_tokens": 12417, "total_tokens": 17074}

# Stands in for an agent's command: records how it was called, then replays the output the test prepared.
FAKE_COMMAND = """#!{python}
import json, os, sys, time
here = os.path.dirname(os.path.abspath(__file__))
plan = json.load(open(os.path.join(here, "plan.json")))
with open(os.path.join(here, "call.json"), "w") as f:
    json.dump({{"argv": sys.argv[1:], "cwd": os.getcwd(), "env": dict(os.environ), "stdin": sys.stdin.read()}}, f)
# What a command prints before it hangs, such as the init event of a run that then times out.
sys.stdout.write(plan.get("early", ""))
sys.stdout.flush()
# A line now and then while it works, such as the events of a run whose model reads and thinks, or the
# retries that a command that hangs writes on stderr.
for _ in range(plan.get("lines", 0)):
    time.sleep(plan["every"])
    print("working", file=getattr(sys, plan.get("lines_on", "stdout")), flush=True)
time.sleep(plan["sleep"])
sys.stdout.write(plan["stdout"])
sys.stderr.write(plan["stderr"])
sys.exit(plan["exit"])
"""
# Known limit: the tests of time limits and reports run the stand-in in real time, with margins of a few tenths of
# a second. On a machine so loaded that starting the stand-in, or waking this process, takes that long, one of them
# may fail. Revisit if one ever fails that way.


def ignore(seconds, quiet):
    """Takes the reports of a run whose progress the test doesn't look at."""


# The line after the first in agy's error for a step that waited for an approval and was denied, as on 1.6.0.
AGY_LINE_TO_THE_MODEL = ("Do not attempt to circumvent this denial by rephrasing the command, using alternative"
                         " tools/scripts (e.g. python, sh, curl), or accessing the same target resource."
                         " Proceed without performing this action.")


def agy_stream(response="All good.\n", status="SUCCESS", denied=None, result=True, usage=AGY_USAGE,
               run_id=RUN_ID, model="gemini-4-neon-xhigh", seconds=492.0, failed_reads=()):
    """agy's stream-json output for one turn, shaped like a real run's.

    `failed_reads` holds (path, error message) pairs, one for each read_file step that failed, after the other steps.
    """
    events = [
        {"event": "init", "conversation_id": RUN_ID,
         "init": {"model": model, "cwd": "/repo",
                  "tools": ["call_mcp_tool", "invoke_subagent", "read_url_content", "replace_file_content",
                            "run_command", "schedule", "search_web", "view_file", "write_to_file"],
                  "permission_mode": "request-review"}},
        {"event": "step_update",
         "step_update": {"conversation_id": RUN_ID, "step_index": 0, "state": "DONE", "step_type": "user_input"}},
        {"event": "step_update",
         "step_update": {"conversation_id": RUN_ID, "step_index": 1, "state": "DONE", "step_type": "tool",
                         "tool_name": "read_file", "duration_seconds": 1.07,
                         "tool_info": {"name": "read_file", "parameters": {"Path": "/repo/app.py"},
                                       "output": "2 lines, 32 bytes"}}},
        {"event": "step_update",
         "step_update": {"conversation_id": RUN_ID, "step_index": 2, "state": "DONE",
                         "step_type": "agent_response", "text_delta": response, "duration_seconds": 3.84,
                         "usage": {"input_tokens": 2328, "output_tokens": 48, "thinking_tokens": 46,
                                   "cache_read_tokens": 12417, "total_tokens": 2376}}},
    ]
    # agy documents a type beside the error's message; no value of it was seen, so it is left out.
    events += [{"event": "step_update",
                "step_update": {"conversation_id": RUN_ID, "step_index": index, "state": "ERROR", "step_type": "tool",
                                "tool_name": "read_file", "duration_seconds": 0.52,
                                "tool_info": {"name": "read_file", "parameters": {"Path": path},
                                              "error": {"message": message}}}}
               for index, (path, message) in enumerate(failed_reads, start=3)]
    if result:
        body = {"conversation_id": run_id, "status": status, "response": response,
                "duration_seconds": seconds, "num_turns": 1, "usage": usage}
        if denied:
            body["denied_actions"] = [{"action": action, "display_name": action.title()} for action in denied]
        events.append({"event": "result", "result": body})
    return "".join(json.dumps(event) + "\n" for event in events)


class AntigravityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.realpath(self.tmp.name)
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work)
        command = os.path.join(self.dir, "agy")
        with open(command, "w", encoding="utf-8") as f:
            f.write(FAKE_COMMAND.format(python=sys.executable))
        os.chmod(command, os.stat(command).st_mode | stat.S_IXUSR)
        self.agy = agents.Antigravity()
        self.agy.command = command
        # So that no test depends on the settings of the machine that runs it.
        self.agy.settings_file = os.path.join(self.dir, "settings.json")
        self.agy_prints(agy_stream())

    def agy_prints(self, stdout, stderr="", exit=0, sleep=0):
        with open(os.path.join(self.dir, "plan.json"), "w", encoding="utf-8") as f:
            json.dump({"stdout": stdout, "stderr": stderr, "exit": exit, "sleep": sleep}, f)

    def call(self):
        with open(os.path.join(self.dir, "call.json"), encoding="utf-8") as f:
            return json.load(f)

    def run_agy(self, prompt="Review this.", model="gemini-4-neon-low", timeout=60, idle_timeout=60, readable=(),
                report=ignore):
        return self.agy.run_read_only(prompt, self.work, model, timeout, idle_timeout, readable, effort=None,
                                      report=report)

    def settings(self):
        """The settings that agy got for the run."""
        argv = self.call()["argv"]
        return json.loads(argv[argv.index("--settings") + 1])

    def users_settings(self, content):
        """Write the user's own settings file, as text or as bytes."""
        with open(self.agy.settings_file, "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode("utf-8"))

    def assert_refused_before_agy_ran(self, message, prompt="Review this."):
        with self.assertRaises(agents.AgentError) as caught:
            self.run_agy(prompt=prompt)

        self.assertTrue(str(caught.exception).startswith(message), str(caught.exception))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "call.json")))

    def test_returns_the_response_of_a_finished_run(self):
        self.agy_prints(agy_stream(response="Looks right.\n"))

        run = self.run_agy()

        self.assertEqual(run.response, "Looks right.\n")
        self.assertEqual(run.problem, "")
        self.assertEqual(run.agent, "agy")

    def test_reports_what_the_run_used(self):
        run = self.run_agy()

        self.assertEqual(run.run_id, RUN_ID)
        self.assertEqual(run.model, "gemini-4-neon-xhigh")
        self.assertEqual(run.seconds, 492.0)
        self.assertEqual(run.usage, {"input_tokens": 16802, "cached_input_tokens": 12417,
                                     "output_tokens": 272, "reasoning_tokens": 205})

    def test_reports_no_usage_when_agy_leaves_a_count_out(self):
        self.agy_prints(agy_stream(usage={"input_tokens": 16802, "output_tokens": 272}))

        run = self.run_agy()

        self.assertEqual(run.usage, {})

    def test_sends_the_prompt_on_standard_input(self):
        self.run_agy(prompt="Review this.\nIt has two lines.")

        message = json.loads(self.call()["stdin"])
        self.assertEqual(message, {"event": "user", "message": {"content": "Review this.\nIt has two lines."}})

    def test_sends_a_brief_of_190_000_bytes(self):
        self.run_agy(prompt="x" * 190_000)

        message = json.loads(self.call()["stdin"])
        self.assertEqual(len(message["message"]["content"]), 190_000)

    def test_refuses_a_brief_of_more_than_190_000_bytes(self):
        self.assert_refused_before_agy_ran(
            "the brief is 190,001 bytes, and agy takes at most 190,000: it cuts a longer message off without an error",
            prompt="x" * 190_001)

    def test_measures_a_brief_in_bytes_and_not_in_characters(self):
        self.assert_refused_before_agy_ran(
            "the brief is 210,000 bytes, and agy takes at most 190,000: it cuts a longer message off without an error",
            prompt="\u20ac" * 70_000)

    def test_runs_in_the_given_directory(self):
        self.run_agy()

        self.assertEqual(self.call()["cwd"], self.work)

    def test_denies_commands_writes_mcp_tools_and_urls(self):
        self.run_agy()

        argv = self.call()["argv"]
        settings = json.loads(argv[argv.index("--settings") + 1])
        self.assertEqual(settings["permissions"]["deny"],
                         ["command(*)", "write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)"])

    def test_pins_agys_default_permission_mode(self):
        self.run_agy()

        argv = self.call()["argv"]
        settings = json.loads(argv[argv.index("--settings") + 1])
        self.assertEqual(settings["toolPermission"], "request-review")
        self.assertNotIn("--mode", argv)
        self.assertNotIn("--dangerously-skip-permissions", argv)

    def test_sets_the_default_mode_when_the_user_has_no_settings_file(self):
        self.run_agy()

        self.assertEqual(self.settings().get("agentMode"), "")

    def test_turns_off_access_outside_the_workspace_when_the_user_has_no_settings_file(self):
        self.run_agy()

        self.assertIs(self.settings().get("allowNonWorkspaceAccess"), False)

    def test_sets_the_default_mode_when_the_users_settings_save_auto_mode(self):
        self.users_settings('{"agentMode": "auto"}')

        self.run_agy()

        self.assertEqual(self.settings().get("agentMode"), "")

    def test_turns_off_access_outside_the_workspace_when_the_users_settings_turn_it_on(self):
        self.users_settings('{"allowNonWorkspaceAccess": true}')

        self.run_agy()

        self.assertIs(self.settings().get("allowNonWorkspaceAccess"), False)

    def test_reports_no_usage_when_a_count_is_negative(self):
        self.agy_prints(agy_stream(usage={**AGY_USAGE, "output_tokens": -1}))

        run = self.run_agy()

        self.assertEqual(run.usage, {})

    def test_treats_a_blank_run_id_as_missing(self):
        self.agy_prints(agy_stream(run_id="  "))

        run = self.run_agy()

        self.assertEqual(run.run_id, "")

    def test_treats_names_agy_left_empty_as_missing(self):
        self.agy_prints(agy_stream(run_id=None, model=None))

        run = self.run_agy()

        self.assertEqual(run.run_id, "")
        self.assertEqual(run.model, "")

    def test_flags_a_run_without_a_status(self):
        self.agy_prints(agy_stream(status=None))

        run = self.run_agy()

        self.assertIn("status missing", run.problem)

    def test_ignores_a_duration_that_is_not_a_real_number(self):
        self.agy_prints(agy_stream(seconds=float("nan")))

        run = self.run_agy()

        self.assertIsNone(run.seconds)

    def test_reports_a_command_it_may_not_execute(self):
        os.chmod(self.agy.command, 0o644)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_agy()

        self.assertIn("can't run", str(caught.exception))

    def test_allows_reading_the_directory_and_then_the_listed_files_outside_it(self):
        self.run_agy(readable=["/rules/engineering.md", "/rules/writing.md"])

        self.assertEqual(self.settings()["permissions"]["allow"],
                         [f"read_file({self.work})", "read_file(/rules/engineering.md)", "read_file(/rules/writing.md)"])

    def test_allows_reading_only_the_directory_when_no_files_are_listed(self):
        self.run_agy()

        self.assertEqual(self.settings()["permissions"]["allow"], [f"read_file({self.work})"])

    def test_passes_the_users_deny_rules_after_its_own(self):
        self.users_settings('{"permissions": {"deny": ["read_file(/repo/.env)", "read_file(/etc/shells)"],'
                            ' "allow": ["command(git status)"]}, "agentMode": "auto"}')

        self.run_agy()

        self.assertEqual(self.settings()["permissions"]["deny"],
                         ["command(*)", "write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)",
                          "read_file(/repo/.env)", "read_file(/etc/shells)"])

    def test_reads_the_users_deny_rules_from_agys_settings_file_in_the_home_directory(self):
        home = os.path.join(self.dir, "home")
        os.makedirs(os.path.join(home, ".gemini", "antigravity-cli"))
        with open(os.path.join(home, ".gemini", "antigravity-cli", "settings.json"), "w", encoding="utf-8") as f:
            f.write('{"permissions": {"deny": ["read_file(/repo/.env)"]}}')
        agy = agents.Antigravity()
        agy.command = self.agy.command

        with mock.patch.dict(os.environ, {"HOME": home}):
            agy.run_read_only("Review this.", self.work, "gemini-4-neon-low", 60, 60, (), effort=None, report=ignore)

        self.assertEqual(self.settings()["permissions"]["deny"],
                         ["command(*)", "write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)",
                          "read_file(/repo/.env)"])

    def test_leaves_out_the_users_allow_rules_and_other_settings(self):
        self.users_settings('{"permissions": {"deny": ["read_file(/repo/.env)"], "allow": ["command(git status)"]},'
                            ' "agentMode": "auto", "trustedWorkspaces": ["/elsewhere"]}')

        self.run_agy()

        self.assertEqual(self.settings()["permissions"]["allow"], [f"read_file({self.work})"])
        self.assertEqual(sorted(self.settings()),
                         ["agentMode", "allowNonWorkspaceAccess", "permissions", "toolPermission"])

    def test_passes_only_its_own_deny_rules_when_the_users_settings_have_no_permissions(self):
        self.users_settings('{"agentMode": "auto"}')

        self.run_agy()

        self.assertEqual(self.settings()["permissions"]["deny"],
                         ["command(*)", "write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)"])

    def test_passes_only_its_own_deny_rules_when_the_users_permissions_have_no_deny_rules(self):
        self.users_settings('{"permissions": {"ask": ["read_file(/repo/.env)"]}}')

        self.run_agy()

        self.assertEqual(self.settings()["permissions"]["deny"],
                         ["command(*)", "write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)"])

    def test_refuses_to_run_when_the_users_settings_file_cannot_be_opened(self):
        os.makedirs(self.agy.settings_file)

        self.assert_refused_before_agy_ran(f"can't read agy's settings at {self.agy.settings_file}: ")

    def test_refuses_to_run_when_the_users_settings_file_is_a_link_to_nothing(self):
        os.symlink(os.path.join(self.dir, "unmounted", "settings.json"), self.agy.settings_file)

        self.assert_refused_before_agy_ran(f"can't read agy's settings at {self.agy.settings_file}: ")

    def test_refuses_to_run_when_a_directory_above_the_users_settings_file_is_a_link_to_nothing(self):
        os.symlink(os.path.join(self.dir, "unmounted"), os.path.join(self.dir, "linked"))
        self.agy.settings_file = os.path.join(self.dir, "linked", "antigravity-cli", "settings.json")

        self.assert_refused_before_agy_ran(f"can't read agy's settings at {self.agy.settings_file}: ")

    def test_refuses_to_run_when_the_users_settings_file_is_not_utf_8(self):
        self.users_settings(b'{"permissions": {"deny": ["read_file(/repo/caf\xe9)"]}}')

        self.assert_refused_before_agy_ran(f"can't read agy's settings at {self.agy.settings_file}: ")

    def test_refuses_to_run_when_the_users_settings_file_is_not_json(self):
        self.users_settings('{"permissions": {"deny": ["read_file(/repo/.env)",]}}')

        self.assert_refused_before_agy_ran(f"can't read agy's settings at {self.agy.settings_file}: ")

    def test_refuses_to_run_when_the_users_settings_are_not_an_object(self):
        self.users_settings('["read_file(/repo/.env)"]')

        self.assert_refused_before_agy_ran(
            f"can't use agy's settings at {self.agy.settings_file}: it isn't a JSON object")

    def test_refuses_to_run_when_the_users_permissions_are_not_an_object(self):
        for value in ('["read_file(/repo/.env)"]', "null"):
            with self.subTest(permissions=value):
                self.users_settings(f'{{"permissions": {value}}}')

                self.assert_refused_before_agy_ran(
                    f"can't use agy's settings at {self.agy.settings_file}: permissions isn't an object")

    def test_refuses_to_run_when_the_users_deny_rules_are_not_a_list_of_strings(self):
        for value in ('"read_file(/repo/.env)"', '["read_file(/repo/.env)", 3]', "null"):
            with self.subTest(deny=value):
                self.users_settings(f'{{"permissions": {{"deny": {value}}}}}')

                self.assert_refused_before_agy_ran(
                    f"can't use agy's settings at {self.agy.settings_file}: permissions.deny isn't a list of strings")

    def test_uses_the_model_and_the_time_limit_it_is_given(self):
        self.run_agy(model="gemini-4-carbon-high", timeout=90)

        argv = self.call()["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "gemini-4-carbon-high")
        self.assertEqual(argv[argv.index("--print-timeout") + 1], "90s")

    def test_leaves_the_level_to_the_models_name(self):
        self.run_agy(model="gemini-4-neon-xhigh")

        argv = self.call()["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "gemini-4-neon-xhigh")
        self.assertNotIn("--effort", argv)

    def test_flags_a_run_that_agy_cut_short_after_denying_an_action(self):
        self.agy_prints(agy_stream(response="", denied=["command"]), stderr="jetski: no output produced\n")

        run = self.run_agy()

        self.assertIn("empty response after denying: command", run.problem)
        self.assertIn("jetski: no output produced", run.problem)
        self.assertEqual(run.usage["input_tokens"], 16802)

    def test_names_the_file_that_a_read_left_waiting_for_an_approval_was_aimed_at(self):
        # The model read a link in the repository; agy names the file that the link leads to.
        message = ('permission check failed for read_file "/repo/secret.md":'
                   " user denied permission for read_file(/elsewhere/secret.md)\n" + AGY_LINE_TO_THE_MODEL)
        self.agy_prints(agy_stream(response="", denied=["read_file"], failed_reads=[("/repo/secret.md", message)]))

        run = self.run_agy()

        self.assertEqual(run.problem, "agy returned an empty response after denying: read_file(/elsewhere/secret.md)")

    def test_names_only_the_action_when_the_failed_read_was_refused_by_a_deny_rule(self):
        message = ('permission check failed for read_file "/repo/.env":'
                   " Permission denied for read_file(/repo/.env). Matches user-configured deny rule.")
        self.agy_prints(agy_stream(response="", denied=["read_file"], failed_reads=[("/repo/.env", message)]))

        run = self.run_agy()

        self.assertEqual(run.problem, "agy returned an empty response after denying: read_file")

    def test_names_a_denied_action_that_no_failed_step_describes_by_its_name_alone(self):
        message = ('permission check failed for read_file "/elsewhere/secret.md":'
                   " user denied permission for read_file(/elsewhere/secret.md)\n" + AGY_LINE_TO_THE_MODEL)
        self.agy_prints(agy_stream(response="", denied=["read_file", "command"],
                                   failed_reads=[("/elsewhere/secret.md", message)]))

        run = self.run_agy()

        self.assertEqual(run.problem,
                         "agy returned an empty response after denying: read_file(/elsewhere/secret.md), command")

    def test_flags_a_run_that_did_not_succeed(self):
        self.agy_prints(agy_stream(status="TIMEOUT"))

        run = self.run_agy()

        self.assertIn("TIMEOUT", run.problem)

    def test_keeps_a_response_that_holds_a_next_line_character(self):
        # Go's encoding/json leaves U+0085 unescaped inside a string.
        self.agy_prints(agy_stream(response="One\x85two.\n").replace("\\u0085", "\x85"))

        run = self.run_agy()

        self.assertEqual(run.response, "One\x85two.\n")

    def test_skips_output_lines_that_are_not_events(self):
        self.agy_prints("Fetching available models...\n" + agy_stream(response="Looks right.\n"))

        run = self.run_agy()

        self.assertEqual(run.response, "Looks right.\n")

    def test_refuses_output_that_stops_before_the_result(self):
        self.agy_prints(agy_stream(result=False), stderr="connection lost\n")

        with self.assertRaises(agents.AgentError) as caught:
            self.run_agy()

        self.assertIn("no result", str(caught.exception))
        self.assertIn("connection lost", str(caught.exception))

    def test_refuses_a_command_that_exits_with_an_error(self):
        self.agy_prints("", stderr="not logged in\n", exit=3)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_agy()

        self.assertIn("exited with 3", str(caught.exception))
        self.assertIn("not logged in", str(caught.exception))

    def test_stops_waiting_for_a_command_that_hangs(self):
        self.agy_prints(agy_stream(), sleep=30)

        with mock.patch.object(agents, "BACKSTOP_SECONDS", 0), self.assertRaises(agents.AgentError) as caught:
            self.run_agy(timeout=0.5)

        self.assertIn("timed out", str(caught.exception))

    def test_stops_a_command_that_prints_nothing_for_the_idle_limit(self):
        self.agy_prints(agy_stream(), sleep=30)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_agy(timeout=60, idle_timeout=0.5)

        self.assertEqual(str(caught.exception), "agy printed nothing for 0.5 seconds and was stopped")

    def test_reports_how_the_run_is_going_while_it_runs(self):
        self.agy_prints(agy_stream(), sleep=0.7)
        reports = []

        with mock.patch.object(agents, "REPORT_SECONDS", 0.3):
            self.run_agy(report=lambda seconds, quiet: reports.append((seconds, quiet)))

        self.assertGreaterEqual(len(reports), 1)
        self.assertGreaterEqual(reports[0][0], 0.3)

    def test_reports_a_missing_command(self):
        self.agy.command = os.path.join(self.dir, "no-such-agy")

        with self.assertRaises(agents.AgentError) as caught:
            self.run_agy()

        self.assertIn("not found", str(caught.exception))


CLAUDE_USAGE = {"input_tokens": 2, "cache_creation_input_tokens": 18782, "cache_read_input_tokens": 3311,
                "output_tokens": 197, "output_tokens_details": {"thinking_tokens": 80},
                "server_tool_use": {"web_search_requests": 0, "web_fetch_requests": 0}, "service_tier": "standard"}


def claude_stream(response="Looks right.\n", tools=("Glob", "Grep", "Read"), init=True, result=True,
                  subtype="success", is_error=False, usage=CLAUDE_USAGE, session_id=RUN_ID,
                  model="claude-opus-5-5", duration_ms=492000, denials=()):
    """Claude Code's stream-json output for one turn, shaped like a real run's on 2.1.346.

    `tools=None` leaves the tool list out of the init event; `denials` holds (tool name, input) pairs.
    """
    events = []
    if init:
        event = {"type": "system", "subtype": "init", "cwd": "/repo", "session_id": session_id, "mcp_servers": [],
                 "model": model, "permissionMode": "dontAsk", "apiKeySource": "none",
                 "claude_code_version": "2.1.346"}
        if tools is not None:
            event["tools"] = list(tools)
        events.append(event)
    events.append({"type": "assistant", "session_id": session_id,
                   "message": {"role": "assistant", "content": [{"type": "text", "text": response}]}})
    if result:
        events.append({"type": "result", "subtype": subtype, "is_error": is_error, "duration_ms": duration_ms,
                       "num_turns": 1, "result": response, "session_id": session_id, "total_cost_usd": 0.12,
                       "usage": usage, "modelUsage": {model: {}},
                       "permission_denials": [{"tool_name": name, "tool_use_id": f"toolu_{index}", "tool_input": given}
                                              for index, (name, given) in enumerate(denials)]})
    return "".join(json.dumps(event) + "\n" for event in events)


class ClaudeCodeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.realpath(self.tmp.name)
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work)
        command = os.path.join(self.dir, "claude")
        with open(command, "w", encoding="utf-8") as f:
            f.write(FAKE_COMMAND.format(python=sys.executable))
        os.chmod(command, os.stat(command).st_mode | stat.S_IXUSR)
        self.claude = agents.ClaudeCode()
        self.claude.command = command
        self.claude_prints(claude_stream())

    def claude_prints(self, stdout, stderr="", exit=0, sleep=0, early="", lines=0, every=0, lines_on="stdout"):
        """Prepare the stand-in: `early` first, then `lines` lines `every` seconds apart on `lines_on`, then
        `sleep`, then the rest."""
        with open(os.path.join(self.dir, "plan.json"), "w", encoding="utf-8") as f:
            json.dump({"stdout": stdout, "stderr": stderr, "exit": exit, "sleep": sleep, "early": early,
                       "lines": lines, "every": every, "lines_on": lines_on}, f)

    def call(self):
        with open(os.path.join(self.dir, "call.json"), encoding="utf-8") as f:
            return json.load(f)

    def option(self, name):
        argv = self.call()["argv"]
        return argv[argv.index(name) + 1]

    def run_claude(self, prompt="Review this.", model="sonnet", timeout=60, idle_timeout=60, readable=(), effort=None,
                   report=ignore):
        return self.claude.run_read_only(prompt, self.work, model, timeout, idle_timeout, readable, effort=effort,
                                         report=report)

    def test_returns_the_response_of_a_finished_run(self):
        self.claude_prints(claude_stream(response="Verdict: approve\n"))

        run = self.run_claude()

        self.assertEqual(run.response, "Verdict: approve\n")
        self.assertEqual(run.problem, "")
        self.assertTrue(run.read_only_held)
        self.assertEqual(run.agent, "claude")

    def test_reports_the_run_id_the_model_and_the_duration(self):
        run = self.run_claude()

        self.assertEqual(run.run_id, RUN_ID)
        self.assertEqual(run.model, "claude-opus-5-5")
        self.assertEqual(run.seconds, 492.0)

    def test_counts_input_written_to_the_cache_as_fresh_input(self):
        run = self.run_claude()

        self.assertEqual(run.usage, {"input_tokens": 18784, "cached_input_tokens": 3311,
                                     "output_tokens": 197, "reasoning_tokens": 80})

    def test_reports_no_usage_when_claude_leaves_out_the_reasoning_count(self):
        self.claude_prints(claude_stream(usage={**CLAUDE_USAGE, "output_tokens_details": {}}))

        run = self.run_claude()

        self.assertEqual(run.usage, {})

    def test_reports_no_usage_when_a_count_is_negative(self):
        self.claude_prints(claude_stream(usage={**CLAUDE_USAGE, "cache_read_input_tokens": -1}))

        run = self.run_claude()

        self.assertEqual(run.usage, {})

    def test_treats_a_duration_that_is_not_a_number_as_missing(self):
        self.claude_prints(claude_stream(duration_ms="492000"))

        run = self.run_claude()

        self.assertIsNone(run.seconds)

    def test_treats_a_blank_session_id_as_missing(self):
        self.claude_prints(claude_stream(session_id="  "))

        run = self.run_claude()

        self.assertEqual(run.run_id, "")

    def test_sends_the_prompt_on_standard_input(self):
        self.run_claude(prompt="Review this.\nIt has two lines.")

        call = self.call()
        self.assertEqual(call["stdin"], "Review this.\nIt has two lines.")
        self.assertNotIn("Review this.\nIt has two lines.", call["argv"])

    def test_sends_a_prompt_too_long_for_a_command_line(self):
        prompt = "+ added line\n" * 200_000

        self.run_claude(prompt=prompt)

        self.assertEqual(len(self.call()["stdin"]), 2_600_000)

    def test_runs_in_the_given_directory(self):
        self.run_claude()

        self.assertEqual(self.call()["cwd"], self.work)

    def test_uses_the_model_it_is_given(self):
        self.run_claude(model="claude-sonnet-5-5")

        self.assertEqual(self.option("--model"), "claude-sonnet-5-5")

    def test_prints_without_an_interface_as_a_stream_of_events(self):
        self.run_claude()

        argv = self.call()["argv"]
        self.assertIn("-p", argv)
        self.assertEqual(self.option("--output-format"), "stream-json")
        self.assertIn("--verbose", argv)

    def test_gives_the_run_only_the_tools_that_read_files(self):
        self.run_claude()

        self.assertEqual(self.option("--tools"), "Read,Grep,Glob")

    def test_refuses_whatever_would_need_asking(self):
        self.run_claude()

        self.assertEqual(self.option("--permission-mode"), "dontAsk")

    def test_keeps_mcp_servers_and_their_tools_out(self):
        self.run_claude()

        self.assertIn("--strict-mcp-config", self.call()["argv"])
        self.assertEqual(self.option("--disallowedTools"), "mcp__*")

    def test_turns_off_hooks_for_this_run(self):
        self.run_claude()

        self.assertIs(json.loads(self.option("--settings"))["disableAllHooks"], True)

    def test_allows_reading_only_the_listed_files_outside_the_directory(self):
        self.run_claude(readable=["/rules/engineering.md", "/rules/writing.md"])

        settings = json.loads(self.option("--settings"))
        self.assertEqual(settings["permissions"], {"allow": ["Read(//rules/engineering.md)", "Read(//rules/writing.md)"]})

    def test_allows_no_file_outside_the_directory_when_none_is_listed(self):
        self.run_claude()

        self.assertEqual(json.loads(self.option("--settings"))["permissions"], {"allow": []})

    def test_sets_the_effort_it_is_given_in_the_settings_of_the_run(self):
        self.run_claude(effort="xhigh")

        self.assertEqual(json.loads(self.option("--settings"))["env"], {"CLAUDE_CODE_EFFORT_LEVEL": "xhigh"})
        self.assertNotIn("--effort", self.call()["argv"])

    def test_leaves_the_environment_as_it_is_when_it_sets_an_effort(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_EFFORT_LEVEL": "high"}):
            self.run_claude(effort="low")
            environment = dict(os.environ)

        self.assertEqual(self.call()["env"], environment)
        self.assertEqual(json.loads(self.option("--settings"))["env"], {"CLAUDE_CODE_EFFORT_LEVEL": "low"})

    def test_sets_no_effort_when_it_is_given_none(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("CLAUDE_CODE_EFFORT_LEVEL", None)
            self.run_claude()
            environment = dict(os.environ)

        self.assertNotIn("env", json.loads(self.option("--settings")))
        self.assertNotIn("--effort", self.call()["argv"])
        self.assertEqual(self.call()["env"], environment)

    def test_flags_a_run_that_had_a_tool_beyond_reading(self):
        self.claude_prints(claude_stream(tools=("Bash", "Glob", "Grep", "Read", "mcp__probe__probe_tool")))

        run = self.run_claude()

        self.assertFalse(run.read_only_held)
        self.assertIn("read-only", run.problem)
        self.assertIn("Bash, mcp__probe__probe_tool", run.problem)

    def test_flags_a_run_that_reported_no_tool_list(self):
        self.claude_prints(claude_stream(tools=None))

        run = self.run_claude()

        self.assertFalse(run.read_only_held)
        self.assertIn("no tool list", run.problem)

    def test_flags_a_run_that_printed_no_init_event(self):
        self.claude_prints(claude_stream(init=False))

        run = self.run_claude()

        self.assertFalse(run.read_only_held)
        self.assertIn("no tool list", run.problem)

    def test_flags_a_tool_beyond_reading_also_in_a_run_that_failed(self):
        self.claude_prints(claude_stream(tools=("Bash", "Read"), is_error=True, response="API Error: 500"))

        run = self.run_claude()

        self.assertFalse(run.read_only_held)
        self.assertIn("Bash", run.problem)

    def test_flags_a_tool_beyond_reading_in_a_run_that_stopped_before_its_result(self):
        self.claude_prints(claude_stream(tools=("Bash", "Read"), result=False), stderr="connection lost\n", exit=1)

        run = self.run_claude()

        self.assertFalse(run.read_only_held)
        self.assertIn("Bash", run.problem)
        self.assertEqual(run.run_id, RUN_ID)

    def test_flags_a_tool_beyond_reading_in_a_run_that_timed_out(self):
        self.claude_prints("", early=claude_stream(tools=("Bash", "Read"), result=False), sleep=30)

        run = self.run_claude(timeout=0.5)

        self.assertFalse(run.read_only_held)
        self.assertIn("Bash", run.problem)

    def test_refuses_a_run_that_timed_out_with_only_the_tools_that_read(self):
        self.claude_prints("", early=claude_stream(result=False), sleep=30)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude(timeout=0.5)

        self.assertIn("timed out after 0.5 seconds", str(caught.exception))

    def test_flags_a_tool_beyond_reading_in_an_init_event_other_than_the_last(self):
        first = claude_stream(tools=("Bash", "Read"), result=False).splitlines()[0] + "\n"
        self.claude_prints(first + claude_stream())

        run = self.run_claude()

        self.assertFalse(run.read_only_held)
        self.assertIn("Bash", run.problem)

    def test_accepts_a_run_with_fewer_tools_than_it_asked_for(self):
        self.claude_prints(claude_stream(tools=("Read",)))

        run = self.run_claude()

        self.assertTrue(run.read_only_held)
        self.assertEqual(run.problem, "")

    def test_flags_a_run_that_ended_with_an_error(self):
        self.claude_prints(claude_stream(is_error=True, response="API Error: 529 Overloaded"))

        run = self.run_claude()

        self.assertIn("ended the run with an error", run.problem)
        self.assertIn("API Error: 529 Overloaded", run.problem)
        self.assertTrue(run.read_only_held)

    def test_flags_a_run_whose_result_is_an_error_subtype_even_without_is_error(self):
        self.claude_prints(claude_stream(subtype="error_max_turns", is_error=False, response=""))

        run = self.run_claude()

        self.assertIn("error_max_turns", run.problem)

    def test_keeps_the_usage_of_a_run_that_exited_with_an_error_after_its_result(self):
        zero = {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
                "output_tokens": 0, "output_tokens_details": {"thinking_tokens": 0}}
        message = "There's an issue with the selected model (no-such-model). It may not exist."
        self.claude_prints(claude_stream(is_error=True, response=message, usage=zero),
                           stderr='[claude-code:unrecognized_model] {"model":"no-such-model"}\n', exit=1)

        run = self.run_claude()

        self.assertIn("exited with 1", run.problem)
        self.assertIn(message, run.problem)
        self.assertEqual(run.usage, {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0,
                                     "reasoning_tokens": 0})

    def test_flags_an_empty_response_and_names_what_was_refused(self):
        self.claude_prints(claude_stream(response="", denials=[("Read", {"file_path": "/elsewhere/secret.md"}),
                                                                ("Grep", {"pattern": "key", "path": "/elsewhere"})]))

        run = self.run_claude()

        self.assertIn("empty response after refusing: Read /elsewhere/secret.md, Grep /elsewhere", run.problem)

    def test_leaves_out_a_refusal_it_cannot_describe(self):
        self.claude_prints(claude_stream(response="", denials=[("", {})]))

        run = self.run_claude()

        self.assertIn("empty response", run.problem)
        self.assertNotIn("after refusing", run.problem)

    def test_keeps_a_response_that_holds_a_unicode_line_separator(self):
        # Node's JSON.stringify leaves U+2028 unescaped inside a string.
        self.claude_prints(claude_stream(response="One\u2028two.\n").replace("\\u2028", "\u2028"))

        run = self.run_claude()

        self.assertEqual(run.response, "One\u2028two.\n")

    def test_skips_output_lines_that_are_not_events(self):
        self.claude_prints("Update available.\n" + claude_stream(response="Looks right.\n"))

        run = self.run_claude()

        self.assertEqual(run.response, "Looks right.\n")

    def test_refuses_output_that_stops_before_the_result(self):
        self.claude_prints(claude_stream(result=False), stderr="connection lost\n")

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude()

        self.assertIn("no result", str(caught.exception))
        self.assertIn("connection lost", str(caught.exception))

    def test_refuses_a_command_that_exits_with_an_error_and_no_result(self):
        self.claude_prints("", stderr="Invalid API key\n", exit=3)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude()

        self.assertIn("exited with 3", str(caught.exception))
        self.assertIn("Invalid API key", str(caught.exception))

    def test_ends_a_run_that_outlasts_its_time_limit(self):
        self.claude_prints(claude_stream(), sleep=30)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude(timeout=0.5)

        self.assertIn("timed out after 0.5 seconds", str(caught.exception))

    def test_stops_a_run_that_prints_nothing_more_for_the_idle_limit(self):
        self.claude_prints(claude_stream(), early=claude_stream(result=False), sleep=30)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude(timeout=60, idle_timeout=0.5)

        self.assertEqual(str(caught.exception), "claude printed nothing for 0.5 seconds and was stopped")

    def test_waits_past_the_idle_limit_for_a_run_that_keeps_printing(self):
        self.claude_prints(claude_stream(response="Looks right.\n"), lines=15, every=0.1)

        run = self.run_claude(timeout=60, idle_timeout=1)

        self.assertEqual(run.response, "Looks right.\n")
        self.assertEqual(run.problem, "")

    def test_stops_a_run_that_keeps_printing_past_the_time_limit(self):
        self.claude_prints(claude_stream(), lines=100, every=0.1)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude(timeout=1.5, idle_timeout=1)

        self.assertEqual(str(caught.exception), "claude timed out after 1.5 seconds")

    def test_names_the_time_limit_when_both_limits_pass_at_once(self):
        self.claude_prints(claude_stream(), sleep=30)

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude(timeout=0.5, idle_timeout=0.5)

        self.assertEqual(str(caught.exception), "claude timed out after 0.5 seconds")

    def test_stops_a_run_that_writes_only_on_standard_error_for_the_idle_limit(self):
        self.claude_prints(claude_stream(), lines=100, every=0.1, lines_on="stderr")

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude(timeout=60, idle_timeout=0.5)

        self.assertTrue(str(caught.exception).startswith("claude printed nothing for 0.5 seconds and was stopped"),
                        str(caught.exception))

    def test_flags_a_tool_beyond_reading_in_a_run_stopped_for_printing_nothing(self):
        self.claude_prints("", early=claude_stream(tools=("Bash", "Read"), result=False), sleep=30)

        run = self.run_claude(timeout=60, idle_timeout=0.5)

        self.assertFalse(run.read_only_held)
        self.assertIn("Bash", run.problem)

    def test_reports_how_long_the_run_has_lasted_and_how_long_ago_it_last_printed(self):
        self.claude_prints(claude_stream(), early="Update available.\n", sleep=1)
        reports = []

        with mock.patch.object(agents, "REPORT_SECONDS", 0.3):
            run = self.run_claude(report=lambda seconds, quiet: reports.append((seconds, quiet)))

        self.assertEqual(run.response, "Looks right.\n")
        self.assertGreaterEqual(len(reports), 2, reports)
        self.assertGreaterEqual(reports[0][0], 0.3)
        self.assertGreaterEqual(reports[1][0], 0.6)
        seconds, quiet = reports[-1]
        self.assertIsNotNone(quiet, reports)
        self.assertLess(quiet, seconds)

    def test_reports_that_the_agent_has_printed_nothing_yet(self):
        self.claude_prints(claude_stream(), sleep=0.7)
        reports = []

        with mock.patch.object(agents, "REPORT_SECONDS", 0.3):
            self.run_claude(report=lambda seconds, quiet: reports.append((seconds, quiet)))

        self.assertGreaterEqual(len(reports), 1)
        self.assertGreaterEqual(reports[0][0], 0.3)
        self.assertIsNone(reports[0][1])

    def test_reports_a_missing_command(self):
        self.claude.command = os.path.join(self.dir, "no-such-claude")

        with self.assertRaises(agents.AgentError) as caught:
            self.run_claude()

        self.assertIn("not found", str(caught.exception))


CODEX_USAGE = {"input_tokens": 156706, "cached_input_tokens": 143783, "cache_write_input_tokens": 0,
               "output_tokens": 962, "reasoning_output_tokens": 403}


def codex_item(type_, event="item.completed", **fields):
    """An event of Codex's output that reports one item of a turn, such as a message or a call."""
    return {"type": event, "item": {"id": "item_0", "type": type_, **fields}}


def codex_failure(message):
    """The events that end a turn that failed, as on 0.180.0."""
    return [{"type": "error", "message": message}, {"type": "turn.failed", "error": {"message": message}}]


def codex_stream(*more, response="Looks right.\n", usage=CODEX_USAGE, end=None):
    """Codex's --json output for one turn, shaped like a real run's on 0.180.0.

    `more` holds events to add before the answer; `response=None` leaves the answer out; and `end` holds the events
    that end the output in place of the turn.completed event.
    """
    command = {"command": "/bin/zsh -lc 'cat app.py'", "aggregated_output": "", "exit_code": None,
               "status": "in_progress"}
    done = {**command, "aggregated_output": "print(1)\n", "exit_code": 0, "status": "completed"}
    events = [
        {"type": "thread.started", "thread_id": RUN_ID},
        {"type": "turn.started"},
        codex_item("agent_message", text="I'll read the changed file first.", phase="commentary"),
        codex_item("tool_call", "item.started", tool="exec"),
        codex_item("command_execution", "item.started", **command),
        codex_item("command_execution", **done),
        codex_item("tool_call", tool="exec"),
        *more,
    ]
    if response is not None:
        events.append(codex_item("agent_message", text=response, phase="final_answer"))
    events += [{"type": "turn.completed", "usage": usage}] if end is None else end
    return "".join(json.dumps(event) + "\n" for event in events)


class CodexTestCase(unittest.TestCase):
    """A home directory with a repository in it, and without Codex settings until a test writes them."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # realpath, because the adapter grants real paths.
        self.dir = os.path.realpath(tmp.name)
        self.home = os.path.join(self.dir, "home")
        self.work = os.path.join(self.home, "projects", "repo")
        os.makedirs(self.work)
        # So that no test depends on the settings of the machine that runs it.
        environment = mock.patch.dict(os.environ, {"HOME": self.home})
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("CODEX_HOME", None)
        os.environ.pop("TMPDIR", None)
        self.settings = os.path.join(self.home, ".codex", "config.toml")
        self.codex = agents.Codex()

    def file(self, name, content="text\n"):
        """Create a file under the test's directory and return its path; `content` may be bytes."""
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def users_settings(self, content):
        """Write the user's own Codex settings file."""
        self.file("home/.codex/config.toml", content)

    def user_sets(self, *entries):
        """Give the user a permission profile with these entries, each a line of TOML, and make it the default."""
        self.users_settings("\n".join(('default_permissions = "mine"', "[permissions.mine.filesystem]", *entries, "")))


class CodexTest(CodexTestCase):
    # What starts the reason of a run whose read-only boundary didn't hold.
    NOT_HELD = ("the read-only boundary of codex's run didn't hold: the run made calls that wissel doesn't count as"
                " reading: ")

    def setUp(self):
        super().setUp()
        self.codex.command = self.file("codex", FAKE_COMMAND.format(python=sys.executable))
        os.chmod(self.codex.command, os.stat(self.codex.command).st_mode | stat.S_IXUSR)
        # So that the tests run on any system; the adapter itself runs only on this one.
        platform = mock.patch.object(sys, "platform", "darwin")
        platform.start()
        self.addCleanup(platform.stop)
        self.codex_prints(codex_stream())

    def codex_prints(self, stdout, stderr="", exit=0, sleep=0, **more):
        """Prepare the stand-in; `more` is what else FAKE_COMMAND takes, such as what it prints `early`."""
        with open(os.path.join(self.dir, "plan.json"), "w", encoding="utf-8") as f:
            json.dump({"stdout": stdout, "stderr": stderr, "exit": exit, "sleep": sleep, **more}, f)

    def call(self):
        with open(os.path.join(self.dir, "call.json"), encoding="utf-8") as f:
            return json.load(f)

    def run_codex(self, prompt="Review this.", model="gpt-6-luna", timeout=60, idle_timeout=60, readable=(), effort=None,
                  report=ignore):
        return self.codex.run_read_only(prompt, self.work, model, timeout, idle_timeout, readable, effort=effort,
                                        report=report)

    def assert_no_run(self, message, **options):
        with self.assertRaises(agents.AgentError) as caught:
            self.run_codex(**options)

        self.assertEqual(str(caught.exception), message)

    def assert_refused_before_codex_ran(self, message, **options):
        with self.assertRaises(agents.AgentError) as caught:
            self.run_codex(**options)

        self.assertTrue(str(caught.exception).startswith(message), str(caught.exception))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "call.json")))

    # How it starts codex.

    def test_starts_codex_without_the_users_settings_in_a_sandbox_where_commands_only_read(self):
        rules = self.file("home/rules/engineering.md")

        self.run_codex(model="gpt-6-luna", effort="low", readable=(rules,))

        self.assertEqual(self.call()["argv"], [
            "exec", "--json", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
            "--no-subagents", "--web-search", "disabled", "--no-read-memories",
            "--disable", "hooks", "--disable", "apps", "--disable", "plugins", "--disable", "goals",
            "--disable", "image_generation", "--disable", "memories", "--disable", "shell_snapshot",
            "-c", 'approval_policy="never"',
            "-c", 'shell_environment_policy.inherit="core"',
            "-c", "project_doc_max_bytes=0",
            "-c", 'default_permissions="wissel"',
            "-c", 'permissions.wissel.filesystem={":minimal" = "read", "/private/tmp" = "deny",'
                  f' "/private/var/tmp" = "deny", "/dev/tty*" = "deny", "{self.work}" = "read", "{rules}" = "read"}}',
            "-c", "permissions.wissel.network={enabled=false}",
            "-m", "gpt-6-luna", "--effort", "low", "-"])

    def test_leaves_the_model_to_codex_when_it_is_given_none(self):
        self.run_codex(model=None, effort="high")

        argv = self.call()["argv"]
        self.assertNotIn("-m", argv)
        self.assertEqual(argv[-3:], ["--effort", "high", "-"])

    def test_leaves_the_effort_to_codex_when_it_is_given_none(self):
        self.run_codex(model="gpt-6-luna", effort=None)

        argv = self.call()["argv"]
        self.assertNotIn("--effort", argv)
        self.assertEqual(argv[-3:], ["-m", "gpt-6-luna", "-"])

    def test_carries_the_users_denials_into_the_run(self):
        self.user_sets('":workspace_roots" = {"**/*.env" = "deny"}')

        self.run_codex()

        self.assertIn('permissions.wissel.filesystem={":minimal" = "read", "/private/tmp" = "deny",'
                      f' "/private/var/tmp" = "deny", "/dev/tty*" = "deny", "{self.work}" = "read",'
                      ' ":workspace_roots" = {"**/*.env" = "deny"}}', self.call()["argv"])

    def test_sends_the_prompt_on_standard_input(self):
        self.run_codex(prompt="Review this.\nIt has two lines.")

        self.assertEqual(self.call()["stdin"], "Review this.\nIt has two lines.")

    def test_runs_in_the_given_directory(self):
        self.run_codex()

        self.assertEqual(self.call()["cwd"], self.work)

    def test_leaves_the_environment_of_codex_itself_as_it_is(self):
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "not-a-real-token"}):
            environment = dict(os.environ)
            self.run_codex()

        self.assertEqual(self.call()["env"], environment)

    # What keeps it from starting codex.

    def test_refuses_to_run_on_another_system_before_it_reads_the_users_settings(self):
        # These settings would stop the run too, with another message.
        self.users_settings("default_permissions = 3\n")
        for system in ("linux", "win32"):
            with self.subTest(system=system), mock.patch.object(sys, "platform", system):
                self.assert_refused_before_codex_ran(
                    "codex can review only on macOS in this version: its read-only run relies on Codex's sandbox, which"
                    " wissel has tried only there")

    def test_does_not_start_codex_with_settings_that_it_cannot_read(self):
        self.users_settings("default_permissions = mine\n")

        self.assert_refused_before_codex_ran(f"can't read codex's settings at {self.settings}: ")

    def test_does_not_start_codex_with_settings_that_it_cannot_use(self):
        self.users_settings('default_permissions = "mine"\n')

        self.assert_refused_before_codex_ran(f"can't use codex's settings at {self.settings}: default_permissions names"
                                             ' the profile "mine", which isn\'t in the file')

    def test_does_not_start_codex_with_a_denial_that_it_cannot_keep(self):
        cases = {
            '":minimal" = "deny"': '":minimal" = "deny" denies what commands need to run',
            '"~/projects" = "deny"': '"~/projects" = "deny" denies the directory that this run is in',
            '"secrets" = "deny"': 'wissel can\'t carry "secrets" = "deny" into a read-only run',
            r'"/a\u0000b" = "deny"': r"""can't check what "/a\u0000b" = "deny" denies: """,
        }
        for entry, problem in cases.items():
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assert_refused_before_codex_ran(f"can't use codex's settings at {self.settings}: {problem}")

    def test_does_not_start_codex_for_a_listed_file_that_it_cannot_let_it_read(self):
        rules = self.file("home/rules [old]/engineering.md")

        self.assert_refused_before_codex_ran(f"can't give codex {rules} to read: in this version, wissel doesn't grant"
                                             " Codex a path that has *, ?, [, or ] in it", readable=(rules,))

    # What it makes of the output.

    def test_returns_the_last_message_of_a_finished_run_as_its_response(self):
        self.codex_prints(codex_stream(response="Verdict: approve\n"))

        run = self.run_codex()

        self.assertEqual(run.response, "Verdict: approve\n")
        self.assertEqual(run.problem, "")
        self.assertTrue(run.read_only_held)
        self.assertEqual(run.agent, "codex")

    def test_reports_the_run_id_and_the_model_it_was_given(self):
        run = self.run_codex(model="gpt-6-luna")

        self.assertEqual(run.run_id, RUN_ID)
        self.assertEqual(run.model, "gpt-6-luna")

    def test_reports_how_long_the_command_took(self):
        self.codex_prints(codex_stream(), sleep=0.3)
        start = time.monotonic()

        run = self.run_codex()

        self.assertGreaterEqual(run.seconds, 0.3)
        self.assertLessEqual(run.seconds, time.monotonic() - start)

    def test_reports_no_model_when_it_was_given_none(self):
        run = self.run_codex(model=None)

        self.assertEqual(run.model, "")

    def test_takes_what_was_read_from_the_cache_out_of_the_input(self):
        run = self.run_codex()

        self.assertEqual(run.usage, {"input_tokens": 12923, "cached_input_tokens": 143783,
                                     "output_tokens": 962, "reasoning_tokens": 403})

    def test_adds_up_the_usage_of_every_turn(self):
        second = {"input_tokens": 1000, "cached_input_tokens": 400, "cache_write_input_tokens": 0, "output_tokens": 30,
                  "reasoning_output_tokens": 20}
        self.codex_prints(codex_stream({"type": "turn.completed", "usage": CODEX_USAGE}, {"type": "turn.started"},
                                       usage=second))

        run = self.run_codex()

        self.assertEqual(run.usage, {"input_tokens": 13523, "cached_input_tokens": 144183,
                                     "output_tokens": 992, "reasoning_tokens": 423})

    def test_reports_no_usage_when_codex_leaves_a_count_out(self):
        self.codex_prints(codex_stream(usage={"input_tokens": 156706, "cached_input_tokens": 143783,
                                              "output_tokens": 962}))

        run = self.run_codex()

        self.assertEqual(run.usage, {})
        self.assertEqual(run.problem, "")

    def test_reports_no_usage_when_a_count_is_negative(self):
        self.codex_prints(codex_stream(usage={**CODEX_USAGE, "output_tokens": -1}))

        run = self.run_codex()

        self.assertEqual(run.usage, {})

    def test_reports_no_usage_when_more_was_read_from_the_cache_than_there_was_input(self):
        self.codex_prints(codex_stream(usage={**CODEX_USAGE, "input_tokens": 143782}))

        run = self.run_codex()

        self.assertEqual(run.usage, {})

    def test_accepts_a_run_that_only_read(self):
        for tool in ("exec", "wait", "view_image"):
            with self.subTest(tool=tool):
                self.codex_prints(codex_stream(
                    codex_item("reasoning", text="The file adds two numbers."),
                    codex_item("todo_list", items=[{"text": "Read app.py", "completed": True}]),
                    codex_item("error", message="Model metadata not found.", severity="warning"),
                    codex_item("tool_call", "item.started", tool=tool), codex_item("tool_call", tool=tool)))

                run = self.run_codex()

                self.assertTrue(run.read_only_held)
                self.assertEqual(run.problem, "")

    def test_flags_a_run_that_made_a_call_beyond_reading(self):
        calls = {
            "mcp_tool_call codex.list_mcp_resources": codex_item(
                "mcp_tool_call", server="codex", tool="list_mcp_resources", arguments={}, result=None, error=None,
                status="completed"),
            "web_search": codex_item("web_search", call_id="ws_1", query="wissel", action={"type": "search"}),
            "file_change": codex_item("file_change", changes=[{"path": "app.py", "kind": "update"}], status="completed"),
            "collab_tool_call spawn_agent": codex_item(
                "collab_tool_call", tool="spawn_agent", sender_thread_id=RUN_ID, receiver_thread_ids=[], prompt=None,
                agents_states={}, status="completed"),
            "tool_call write_stdin": codex_item("tool_call", tool="write_stdin"),
            "browser_visit": codex_item("browser_visit", url="https://example.com"),
        }
        for name, event in calls.items():
            with self.subTest(call=name):
                self.codex_prints(codex_stream(event))

                run = self.run_codex()

                self.assertFalse(run.read_only_held)
                self.assertEqual(run.problem, self.NOT_HELD + name)

    def test_flags_an_item_that_does_not_say_what_it_is(self):
        for item in ("tool_call", None, {"id": "item_1"}, {"id": "item_1", "type": 7}):
            with self.subTest(item=item):
                self.codex_prints(codex_stream({"type": "item.completed", "item": item}))

                run = self.run_codex()

                self.assertFalse(run.read_only_held)
                self.assertEqual(run.problem, self.NOT_HELD + "unknown")

    def test_flags_a_call_beyond_reading_that_never_completed(self):
        for event in ("item.started", "item.updated"):
            with self.subTest(event=event):
                self.codex_prints(codex_stream(codex_item("web_search", event, call_id="ws_1", query="", action={})))

                run = self.run_codex()

                self.assertFalse(run.read_only_held)
                self.assertEqual(run.problem, self.NOT_HELD + "web_search")

    def test_names_each_call_beyond_reading_once_and_in_order(self):
        search = {"call_id": "ws_1", "query": "wissel", "action": {"type": "search"}}
        self.codex_prints(codex_stream(
            codex_item("web_search", "item.started", **search), codex_item("web_search", **search),
            codex_item("tool_call", tool="write_stdin"), codex_item("collab_tool_call", tool="wait")))

        run = self.run_codex()

        self.assertEqual(run.problem, self.NOT_HELD + "collab_tool_call wait, tool_call write_stdin, web_search")

    def test_keeps_the_run_id_the_duration_and_the_usage_of_a_run_that_did_more_than_read(self):
        self.codex_prints(codex_stream(codex_item("tool_call", tool="write_stdin")))

        run = self.run_codex()

        self.assertEqual(run.run_id, RUN_ID)
        self.assertGreater(run.seconds, 0)
        self.assertEqual(run.usage, {"input_tokens": 12923, "cached_input_tokens": 143783,
                                     "output_tokens": 962, "reasoning_tokens": 403})

    def test_flags_a_call_beyond_reading_also_in_a_run_that_failed(self):
        self.codex_prints(codex_stream(codex_item("tool_call", tool="write_stdin"), response=None,
                                       end=codex_failure("stream disconnected")), exit=1)

        run = self.run_codex()

        self.assertFalse(run.read_only_held)
        self.assertEqual(run.problem, self.NOT_HELD + "tool_call write_stdin")

    def test_flags_a_call_beyond_reading_in_a_run_that_was_stopped(self):
        self.codex_prints("", early=codex_stream(codex_item("tool_call", tool="write_stdin"), response=None, end=[]),
                          sleep=30)
        for limits in ({"timeout": 0.5}, {"idle_timeout": 0.5}):
            with self.subTest(limits=limits):
                run = self.run_codex(**limits)

                self.assertFalse(run.read_only_held)
                self.assertEqual(run.problem, self.NOT_HELD + "tool_call write_stdin")
                self.assertEqual((run.run_id, run.model), (RUN_ID, "gpt-6-luna"))
                self.assertGreaterEqual(run.seconds, 0.5)

    def test_stops_a_run_that_outlasts_its_time_limit_and_says_what_codex_last_said(self):
        self.codex_prints(codex_stream(), early=codex_stream(response=None, end=[]), lines=1, every=0,
                          lines_on="stderr", sleep=30)

        self.assert_no_run("codex timed out after 0.5 seconds\nIt said: working", timeout=0.5)

    def test_stops_a_run_that_prints_nothing_more_for_the_idle_limit(self):
        self.codex_prints(codex_stream(), early=codex_stream(response=None, end=[]), sleep=30)

        self.assert_no_run("codex printed nothing for 0.5 seconds and was stopped", idle_timeout=0.5)

    def test_reports_how_the_run_is_going_while_it_runs(self):
        self.codex_prints(codex_stream(), sleep=0.7)
        reports = []

        with mock.patch.object(agents, "REPORT_SECONDS", 0.3):
            self.run_codex(report=lambda seconds, quiet: reports.append((seconds, quiet)))

        self.assertGreaterEqual(len(reports), 1)
        self.assertGreaterEqual(reports[0][0], 0.3)

    def test_refuses_a_run_that_failed_and_says_why(self):
        self.codex_prints(codex_stream(response=None, end=codex_failure("The 'x' model is not supported.")), exit=1)

        self.assert_no_run("codex ended the run with an error (exited with 1): The 'x' model is not supported.")

    def test_refuses_a_run_that_failed_after_an_earlier_turn_finished(self):
        self.codex_prints(codex_stream(end=[{"type": "turn.completed", "usage": CODEX_USAGE}, {"type": "turn.started"},
                                            *codex_failure("stream disconnected")]))

        self.assert_no_run("codex ended the run with an error: stream disconnected")

    def test_refuses_output_without_the_end_of_a_turn_and_gives_the_exit_code(self):
        self.codex_prints("", stderr="error: unexpected argument '--web-search' found\n\nUsage: codex exec\n", exit=2)

        self.assert_no_run("codex printed no turn.completed event and exited with 2\n"
                           "It said: error: unexpected argument '--web-search' found\nUsage: codex exec")

    def test_refuses_output_that_stops_before_the_end_of_the_turn(self):
        self.codex_prints(codex_stream(end=[]))

        self.assert_no_run("codex printed no turn.completed event")

    def test_accepts_a_run_that_went_on_after_an_error_event(self):
        self.codex_prints(codex_stream({"type": "error", "message": "Reconnecting... 1/5"}))

        run = self.run_codex()

        self.assertEqual((run.response, run.problem), ("Looks right.\n", ""))

    def test_flags_a_finished_run_that_exited_with_an_error_and_keeps_its_usage(self):
        self.codex_prints(codex_stream({"type": "error", "message": "the log can't be written"}), stderr="disk full\n",
                          exit=1)

        run = self.run_codex()

        self.assertEqual(run.problem, "codex ended the run with an error (exited with 1): the log can't be written\n"
                                      "It said: disk full")
        self.assertTrue(run.read_only_held)
        self.assertEqual(run.usage["output_tokens"], 962)

    def test_flags_an_empty_response_and_keeps_the_usage(self):
        self.codex_prints(codex_stream(response=" \n"), stderr="no output\n")

        run = self.run_codex()

        self.assertEqual(run.problem, "codex returned an empty response\nIt said: no output")
        self.assertEqual(run.usage["output_tokens"], 962)


class CodexPermissionsTest(CodexTestCase):
    """What a run of Codex may read, and what of it the user's own Codex settings deny."""

    def setUp(self):
        super().setUp()
        self.rules = os.path.join(self.home, "rules")
        self.engineering, self.writing = self.file("home/rules/engineering.md"), self.file("home/rules/writing.md")
        # What a run in self.work may do when the caller lists no file and the user denies nothing.
        self.own = {":minimal": "read", "/private/tmp": "deny", "/private/var/tmp": "deny", "/dev/tty*": "deny",
                    self.work: "read"}

    def granted(self, *readable):
        return self.codex.filesystem(self.work, readable)

    def refusal(self, *readable, cwd=None):
        """The message of the error that stops a run before it starts."""
        with self.assertRaises(agents.AgentError) as caught:
            self.codex.filesystem(cwd or self.work, readable)
        return str(caught.exception)

    def assert_settings_refused(self, problem):
        self.assertEqual(self.refusal(), f"can't use codex's settings at {self.settings}: {problem}")

    # What the run may read when the user's settings deny nothing.

    def test_lets_a_run_read_its_directory_the_listed_files_and_what_commands_need(self):
        self.assertEqual(self.granted(self.engineering, self.writing), {
            ":minimal": "read", "/private/tmp": "deny", "/private/var/tmp": "deny", "/dev/tty*": "deny",
            self.work: "read", self.engineering: "read", self.writing: "read"})

    def test_lets_a_run_in_a_directory_that_it_denies_otherwise_read_it(self):
        self.assertEqual(self.codex.filesystem("/private/tmp", ()), {
            ":minimal": "read", "/private/tmp": "read", "/private/var/tmp": "deny", "/dev/tty*": "deny"})

    def test_grants_the_real_path_of_a_directory_and_of_a_file_given_through_links(self):
        os.symlink(self.work, os.path.join(self.dir, "linked-repo"))
        os.symlink(self.rules, os.path.join(self.dir, "linked-rules"))

        table = self.codex.filesystem(os.path.join(self.dir, "linked-repo"),
                                      (os.path.join(self.dir, "linked-rules", "engineering.md"),))

        self.assertEqual(table, {**self.own, self.engineering: "read"})

    def test_refuses_a_directory_whose_real_path_reads_as_a_pattern(self):
        os.symlink(os.path.join(self.dir, "app"), os.path.join(self.dir, "linked"))
        for name in ("[id]", "a*b", "q?m", "x]"):
            with self.subTest(name=name):
                os.makedirs(os.path.join(self.dir, "app", name))

                message = self.refusal(cwd=os.path.join(self.dir, "linked", name))

                self.assertEqual(message, f"can't give codex {self.dir}/app/{name} to read: in this version, wissel"
                                          " doesn't grant Codex a path that has *, ?, [, or ] in it")

    def test_refuses_a_listed_file_whose_real_path_reads_as_a_pattern(self):
        listed = self.file("rules [old]/engineering.md")

        self.assertEqual(self.refusal(self.engineering, listed),
                         f"can't give codex {listed} to read: in this version, wissel doesn't grant Codex a path that"
                         " has *, ?, [, or ] in it")

    def test_writes_a_table_that_toml_reads_back_unchanged(self):
        table = {'/a "quoted" name': "read", "/规则/é": "deny", "/del\x7f": "deny", "/back\\slash\ttab\nline": "read",
                 ":workspace_roots": {"**/*.env": "deny", "a b": "deny"}}

        self.assertEqual(tomllib.loads("table = " + agents.toml(table)), {"table": table})

    # Which of the user's entries count as denials.

    def test_adds_no_denial_to_its_own_when_the_user_has_no_settings_file(self):
        self.assertEqual(self.granted(), self.own)

    def test_adds_no_denial_to_its_own_when_the_user_picked_no_profile_of_their_own(self):
        profile = '\n[permissions.mine.filesystem]\n"~/rules" = "deny"\n'
        for settings in ('model = "gpt-6-luna"\n', 'default_permissions = ":workspace"\n' + profile, profile):
            with self.subTest(settings=settings):
                self.users_settings(settings)

                self.assertEqual(self.granted(), self.own)

    def test_takes_over_both_spellings_of_a_denial(self):
        self.user_sets('"/secrets" = "deny"', '"/keys" = "none"', '"/vault" = {"a" = "none", "b" = "deny"}')

        self.assertEqual(self.granted(), {**self.own, "/secrets": "deny", "/keys": "deny", "/vault/a": "deny",
                                          "/vault/b": "deny"})

    def test_leaves_out_what_the_user_lets_codex_read_or_write(self):
        self.user_sets('":minimal" = "read"', '"/data" = "write"', '":workspace_roots" = {"." = "write", "x" = "read"}',
                       '"relative" = "read"')

        self.assertEqual(self.granted(), self.own)

    def test_ignores_the_users_limit_on_how_deep_a_pattern_is_searched(self):
        for value in ("3", '"deny"'):
            with self.subTest(value=value):
                self.user_sets(f"glob_scan_max_depth = {value}", '"/secrets" = "deny"')

                self.assertEqual(self.granted(), {**self.own, "/secrets": "deny"})

    def test_refuses_an_entry_whose_access_codex_does_not_know(self):
        entries = {
            '"/secrets" = "dney"': '"/secrets"',
            '"/secrets" = false': '"/secrets"',
            '":workspace_roots" = {"a.env" = "dney"}': '":workspace_roots"."a.env"',
            # A file name without its quotes, which TOML reads as a table in the table.
            '":workspace_roots" = {secrets.env = "deny"}': '":workspace_roots"."secrets"',
        }
        for entry, item in entries.items():
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assert_settings_refused(
                    f'permissions."mine".filesystem.{item} isn\'t "read", "write", "deny", or "none"')

    # Which denials it carries into the run, and how.

    def test_refuses_a_denial_of_what_commands_need_to_run(self):
        for entry in ('":minimal" = "deny"', '":minimal" = "none"', '":minimal" = {"." = "deny"}',
                      '":minimal" = {"usr/lib" = "deny"}'):
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assert_settings_refused(f"{entry} denies what commands need to run")

    def test_refuses_a_denial_when_it_cannot_tell_what_it_points_at(self):
        entries = (
            # A key that is neither an absolute path, nor a path in the home directory, nor a place that wissel knows.
            '"secrets" = "deny"', '"./secrets" = "deny"', '"~other/secrets" = "deny"', '":secrets" = "deny"',
            '":workspace_roots/x" = "deny"', '"secrets" = {"a" = "deny"}', '":secrets" = {"." = "deny"}',
            # A table under a key that would be a pattern on its own.
            '"/app/[id]" = {"." = "deny"}', '"/app/[id]" = {"x" = "deny"}', '"/app/*" = {"**/*.env" = "deny"}',
            '"~/q?m" = {"x" = "none"}', '"/app/[id]" = {"~/x" = "deny"}',
            # A path under a place that takes none.
            '":root" = {"x" = "deny"}', '":slash_tmp" = {"x" = "deny"}', '":tmpdir" = {"x" = "deny"}',
            '":root" = {"~/x" = "deny"}',
            # A path under a key that Codex refuses.
            '"/vault" = {"" = "deny"}', '"/vault" = {"/x" = "deny"}', '"/vault" = {"./x" = "deny"}',
            '"/vault" = {"./" = "deny"}', '"/vault" = {".." = "deny"}', '"/vault" = {"a/../b" = "deny"}',
            '"/vault" = {"~/../x" = "deny"}', '":workspace_roots" = {"../x" = "deny"}',
        )
        for entry in entries:
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assert_settings_refused(f"wissel can't carry {entry} into a read-only run")

    def test_writes_a_denial_as_codex_reads_it(self):
        entries = {
            '"/secrets" = "deny"': {"/secrets": "deny"},
            '"/secrets/" = "deny"': {"/secrets/": "deny"},
            '"~/secrets" = "deny"': {"~/secrets": "deny"},
            '"/secrets" = {"." = "deny"}': {"/secrets": "deny"},
            '"/secrets" = {"a" = "deny", "b/c" = "deny"}': {"/secrets/a": "deny", "/secrets/b/c": "deny"},
            '"/secrets/" = {"a" = "deny"}': {"/secrets/a": "deny"},
            '"/" = {"secrets" = "deny"}': {"/secrets": "deny"},
            '"~" = {"secrets" = "deny"}': {"~/secrets": "deny"},
            '"~/vault" = {"a" = "deny"}': {"~/vault/a": "deny"},
            # Patterns.
            '"/secrets/**/*.env" = "deny"': {"/secrets/**/*.env": "deny"},
            '"~/clients/*" = "deny"': {"~/clients/*": "deny"},
            '"/secrets" = {"**/*.env" = "deny"}': {"/secrets/**/*.env": "deny"},
            '"~" = {"*.key" = "deny"}': {"~/*.key": "deny"},
            # What follows the directory of the run stays under its key.
            '":workspace_roots" = {".env" = "deny", "**/*.key" = "deny"}':
                {":workspace_roots": {".env": "deny", "**/*.key": "deny"}},
            '":project_roots" = {".env" = "deny"}': {":project_roots": {".env": "deny"}},
            '":slash_tmp" = "deny"': {":slash_tmp": "deny"},
            '":slash_tmp" = {"." = "deny"}': {":slash_tmp": "deny"},
            '":tmpdir" = {"." = "deny"}': {":tmpdir": "deny"},
            # A path in the home directory counts from there, whatever key it is under.
            '"/vault" = {"~/secrets" = "deny"}': {"~/secrets": "deny"},
            '":workspace_roots" = {"~/secrets" = "deny"}': {"~/secrets": "deny"},
            '"/vault" = {"~/secrets/*.env" = "deny"}': {"~/secrets/*.env": "deny"},
        }
        for entry, written in entries.items():
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assertEqual(self.granted(), {**self.own, **written})

    def test_writes_the_same_denial_only_once(self):
        self.user_sets('"/vault/a" = "deny"', '"/vault" = {"a" = "none"}')

        self.assertEqual(self.granted(), {**self.own, "/vault/a": "deny"})

    def test_denies_the_terminals_only_once_when_the_user_denies_them_too(self):
        for entry in ('"/dev/tty*" = "deny"', '"/dev" = {"tty*" = "deny"}'):
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assertEqual(self.granted(), self.own)

    def test_refuses_a_table_of_the_users_on_the_key_of_its_own_denial_of_the_terminals(self):
        # One TOML table can't hold both a denial and a table on the same key.
        self.user_sets('"/dev/tty*" = {"x" = "deny"}')

        self.assert_settings_refused('wissel can\'t carry "/dev/tty*" = {"x" = "deny"} into a read-only run')

    def test_keeps_its_own_denial_when_the_user_has_a_table_for_the_same_place(self):
        self.user_sets('"/private/tmp" = {"x" = "deny", "y" = "read"}')

        self.assertEqual(self.granted(), {**self.own, "/private/tmp/x": "deny"})

    # A denial of the directory that the run is in, or of a listed file.

    def test_refuses_to_run_in_a_directory_that_the_user_denies(self):
        os.environ["TMPDIR"] = os.path.join(self.home, "projects")
        os.symlink("..", os.path.join(self.work, "up"))
        entries = (
            f'"{self.work}" = "deny"', f'"{self.home}/projects" = "none"', f'"{self.home}/projects/" = "deny"',
            f'"{self.work}" = {{"." = "deny"}}', f'"{self.home}" = {{"projects" = "deny"}}',
            '"~" = "deny"', '"~/projects" = "deny"', '"~" = {"." = "deny"}', '"~" = {"projects/repo" = "deny"}',
            '"~/projects" = {"repo" = "deny"}', '"/" = "deny"', '":root" = "deny"', '":root" = {"." = "deny"}',
            '":workspace_roots" = "deny"', '":workspace_roots" = {"." = "deny"}', '":project_roots" = {"." = "deny"}',
            '":workspace_roots" = {"up" = "deny"}', '":tmpdir" = "deny"', '":tmpdir" = {"." = "deny"}',
            '"/vault" = {"~" = "deny"}', '"/vault" = {"~/projects" = "deny"}',
            '":workspace_roots" = {"~/projects" = "deny"}',
        )
        for entry in entries:
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assert_settings_refused(f"{entry} denies the directory that this run is in")

    def test_refuses_to_run_in_the_temporary_directory_when_the_user_denies_it(self):
        directory = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(directory.cleanup)
        for entry in ('":slash_tmp" = "deny"', '":slash_tmp" = {"." = "deny"}'):
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assertEqual(self.refusal(cwd=directory.name), f"can't use codex's settings at {self.settings}:"
                                                                   f" {entry} denies the directory that this run is in")

    def test_knows_a_denied_directory_that_is_written_through_a_link(self):
        os.symlink(os.path.join(self.home, "projects"), os.path.join(self.dir, "linked"))
        self.user_sets(f'"{self.dir}/linked" = "deny"')

        self.assert_settings_refused(f'"{self.dir}/linked" = "deny" denies the directory that this run is in')

    def test_knows_a_denied_directory_that_is_written_in_another_case(self):
        if not os.path.exists(os.path.join(self.home, "PROJECTS")):
            self.skipTest("the volume tells upper case from lower case")
        self.user_sets('"~/PROJECTS" = "deny"')

        self.assert_settings_refused('"~/PROJECTS" = "deny" denies the directory that this run is in')

    def test_drops_a_parent_segment_with_the_name_before_it_as_codex_does(self):
        # On disk, linked/.. is the directory that holds `elsewhere`; Codex takes it as the one that holds the link.
        os.makedirs(os.path.join(self.dir, "far", "elsewhere"))
        os.symlink(os.path.join(self.dir, "far", "elsewhere"), os.path.join(self.home, "linked"))
        self.user_sets('"~/linked/../projects" = "deny"')

        self.assert_settings_refused('"~/linked/../projects" = "deny" denies the directory that this run is in')

    def test_does_not_take_a_directory_whose_name_only_starts_the_same_for_the_denied_one(self):
        os.makedirs(os.path.join(self.home, "proj"))
        self.user_sets('"~/proj" = "deny"')

        self.assertEqual(self.granted(), {**self.own, "~/proj": "deny"})

    def test_does_not_compare_a_pattern_with_the_directory_of_the_run(self):
        entries = {
            f'"{self.home}/*" = "deny"': {f"{self.home}/*": "deny"},
            '"~/projects/**" = "deny"': {"~/projects/**": "deny"},
            f'"{self.home}" = {{"projects/*" = "deny"}}': {f"{self.home}/projects/*": "deny"},
            '"~" = {"**" = "deny"}': {"~/**": "deny"},
            '":workspace_roots" = {"**" = "deny"}': {":workspace_roots": {"**": "deny"}},
            '"/vault" = {"~/project?" = "deny"}': {"~/project?": "deny"},
        }
        for entry, written in entries.items():
            with self.subTest(entry=entry):
                self.user_sets(entry)

                self.assertEqual(self.granted(self.engineering), {**self.own, self.engineering: "read", **written})

    def test_compares_the_users_temporary_directory_only_when_it_points_somewhere(self):
        self.user_sets('":tmpdir" = "deny"')
        for tmpdir in ({}, {"TMPDIR": ""}, {"TMPDIR": "projects"}):
            with self.subTest(tmpdir=tmpdir), mock.patch.dict(os.environ, tmpdir):
                with contextlib.chdir(self.home):
                    self.assertEqual(self.granted(), {**self.own, ":tmpdir": "deny"})

    def test_compares_a_temporary_directory_whose_name_reads_as_a_pattern(self):
        os.symlink(os.path.join(self.home, "projects"), os.path.join(self.dir, "t[mp]"))
        os.environ["TMPDIR"] = os.path.join(self.dir, "t[mp]")
        self.user_sets('":tmpdir" = "deny"')

        self.assert_settings_refused('":tmpdir" = "deny" denies the directory that this run is in')

    def test_passes_on_a_denial_of_something_that_does_not_exist(self):
        # The second one goes on past a file as if it were a directory.
        self.user_sets('"~/gone" = "deny"', '"~/rules/engineering.md/x" = "deny"')

        self.assertEqual(self.granted(self.engineering), {**self.own, self.engineering: "read", "~/gone": "deny",
                                                          "~/rules/engineering.md/x": "deny"})

    def test_refuses_a_denial_that_it_cannot_check(self):
        os.symlink("loop", os.path.join(self.home, "loop"))
        for entry, reason in (('"~/loop/x" = "deny"', "Too many levels of symbolic links"),
                              (r'"/a\u0000b" = "deny"', "embedded null")):
            with self.subTest(entry=entry):
                self.user_sets(entry)

                message = self.refusal()

                self.assertTrue(message.startswith(
                    f"can't use codex's settings at {self.settings}: can't check what {entry} denies: "), message)
                self.assertIn(reason, message)

    def test_leaves_out_a_listed_file_in_a_directory_that_the_user_denies(self):
        kept = self.file("home/more-rules/writing.md")
        self.user_sets('"~/rules" = "deny"')

        self.assertEqual(self.granted(self.engineering, kept, self.writing),
                         {**self.own, kept: "read", "~/rules": "deny"})

    def test_leaves_out_a_listed_file_that_the_user_denies(self):
        self.user_sets(f'"{self.engineering}" = "deny"')

        self.assertEqual(self.granted(self.engineering, self.writing),
                         {**self.own, self.engineering: "deny", self.writing: "read"})

    def test_leaves_out_a_listed_file_that_lies_under_a_denied_path_of_the_directory(self):
        listed = self.file("home/projects/repo/private/RULES.md")
        self.user_sets('":workspace_roots" = {"private" = "deny"}')

        self.assertEqual(self.granted(listed), {**self.own, ":workspace_roots": {"private": "deny"}})

    # Profiles that extend others.

    def test_takes_over_the_denials_of_the_profiles_that_the_users_profile_extends(self):
        self.users_settings("""\
default_permissions = "strict"
[permissions.base.filesystem]
"/secrets" = "deny"
[permissions.middle]
extends = "base"
[permissions.strict]
extends = "middle"
[permissions.strict.filesystem]
"/keys" = "deny"
[permissions.unused.filesystem]
"/unused" = "deny"
""")

        self.assertEqual(self.granted(), {**self.own, "/keys": "deny", "/secrets": "deny"})

    def test_keeps_a_denial_that_a_later_profile_takes_back(self):
        self.users_settings("""\
default_permissions = "loose"
[permissions.base.filesystem]
"/secrets" = "deny"
"/vault" = {"a" = "deny"}
[permissions.loose]
extends = "base"
[permissions.loose.filesystem]
"/secrets" = "read"
"/vault" = {"a" = "write"}
""")

        self.assertEqual(self.granted(), {**self.own, "/secrets": "deny", "/vault/a": "deny"})

    def test_keeps_both_denials_when_two_profiles_write_the_same_key_in_different_ways(self):
        self.users_settings("""\
default_permissions = "strict"
[permissions.base.filesystem]
"/vault" = "deny"
[permissions.strict]
extends = "base"
[permissions.strict.filesystem]
"/vault" = {".env" = "deny"}
""")

        self.assertEqual(self.granted(), {**self.own, "/vault": "deny", "/vault/.env": "deny"})

    def test_stops_at_a_profile_of_codexs_own(self):
        self.users_settings('default_permissions = "mine"\n[permissions.mine]\nextends = ":read-only"\n'
                            'filesystem = {"/secrets" = "deny"}\n')

        self.assertEqual(self.granted(), {**self.own, "/secrets": "deny"})

    def test_refuses_profiles_that_extend_each_other_in_a_circle(self):
        for settings in ('[permissions.mine]\nextends = "mine"\n',
                         '[permissions.mine]\nextends = "other"\n[permissions.other]\nextends = "mine"\n'):
            with self.subTest(settings=settings):
                self.users_settings('default_permissions = "mine"\n' + settings)

                self.assert_settings_refused('the profile "mine" extends itself, directly or through others')

    # The settings file itself.

    def test_reads_the_settings_in_the_directory_that_codex_home_names(self):
        self.user_sets('"/not-this-one" = "deny"')
        elsewhere = self.file("elsewhere/config.toml", 'default_permissions = "mine"\n[permissions.mine.filesystem]\n'
                                                       '"/secrets" = "deny"\n')
        os.environ["CODEX_HOME"] = os.path.dirname(elsewhere)

        self.assertEqual(self.granted(), {**self.own, "/secrets": "deny"})

    def test_reads_the_settings_in_the_home_directory_when_codex_home_is_empty(self):
        self.user_sets('"/secrets" = "deny"')
        os.environ["CODEX_HOME"] = ""

        self.assertEqual(self.granted(), {**self.own, "/secrets": "deny"})

    def test_takes_a_relative_codex_home_from_the_directory_of_the_run_as_codex_does(self):
        self.file("home/projects/codex-home/config.toml", 'default_permissions = "mine"\n'
                                                          '[permissions.mine.filesystem]\n"/secrets" = "deny"\n')
        os.environ["CODEX_HOME"] = "../codex-home"

        self.assertEqual(self.granted(), {**self.own, "/secrets": "deny"})

    def test_refuses_settings_that_it_cannot_read(self):
        os.makedirs(self.settings)

        message = self.refusal()

        self.assertTrue(message.startswith(f"can't read codex's settings at {self.settings}: "), message)

    def test_refuses_settings_behind_a_link_to_nothing(self):
        os.makedirs(os.path.dirname(self.settings))
        os.symlink(os.path.join(self.dir, "unmounted", "config.toml"), self.settings)

        self.assertEqual(self.refusal(), f"can't read codex's settings at {self.settings}: a symbolic link on the way to"
                                         " it leads nowhere")

    def test_refuses_settings_in_a_directory_behind_a_link_to_nothing(self):
        os.symlink(os.path.join(self.dir, "unmounted"), os.path.dirname(self.settings))

        self.assertEqual(self.refusal(), f"can't read codex's settings at {self.settings}: a symbolic link on the way to"
                                         " it leads nowhere")

    def test_refuses_settings_that_are_not_toml(self):
        for content in ("default_permissions = mine\n", b'default_permissions = "caf\xe9"\n',
                        '[permissions.mine]\n"/a" = "deny"\n"/a" = "deny"\n'):
            with self.subTest(content=content):
                self.users_settings(content)

                message = self.refusal()

                self.assertTrue(message.startswith(f"can't read codex's settings at {self.settings}: "), message)

    def test_refuses_settings_that_name_a_profile_that_they_do_not_have(self):
        cases = {
            'default_permissions = "mine"\n': 'default_permissions names the profile "mine"',
            'default_permissions = "mine"\n[permissions.other]\n': 'default_permissions names the profile "mine"',
            'default_permissions = "mine"\n[permissions.mine]\nextends = "base"\n':
                'permissions."mine".extends names the profile "base"',
        }
        for settings, problem in cases.items():
            with self.subTest(settings=settings):
                self.users_settings(settings)

                self.assert_settings_refused(problem + ", which isn't in the file")

    def test_refuses_settings_whose_values_have_the_wrong_type(self):
        cases = {
            "default_permissions = 3\n": "default_permissions isn't a string",
            'default_permissions = "mine"\npermissions = "mine"\n': "permissions isn't a table",
            'default_permissions = "mine"\npermissions = {mine = "deny"}\n': 'permissions."mine" isn\'t a table',
            'default_permissions = "mine"\n[permissions.mine]\nfilesystem = "deny"\n':
                'permissions."mine".filesystem isn\'t a table',
            'default_permissions = "mine"\n[permissions.mine]\nextends = ["base"]\n':
                'permissions."mine".extends isn\'t a string',
        }
        for settings, problem in cases.items():
            with self.subTest(settings=settings):
                self.users_settings(settings)

                self.assert_settings_refused(problem)


class SupportedAgentsTest(unittest.TestCase):
    """The adapters in agents.AGENTS, as the commands pick a reviewer and its model from them."""

    def pick(self, configuration, author, effort=None):
        """Return the adapter and the model that the commands pick to answer `author` under `configuration`, when they
        are given `effort` on the command line."""
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.toml")
            with open(path, "w", encoding="utf-8") as f:
                f.write(configuration)
            args = argparse.Namespace(config=path, author=author, model=None, effort=effort)
            _, agent, model, _ = cli.reviewer(argparse.ArgumentParser(), args, "regular")
        return agent, model

    def test_supports_antigravity_cli_claude_code_and_codex_cli(self):
        self.assertEqual(sorted(agents.AGENTS), ["agy", "claude", "codex"])

    def test_runs_claude_with_its_adapters_default_model_when_the_configuration_names_none(self):
        agent, model = self.pick('[roles]\nreviewers = ["claude"]\n', author="agy")

        self.assertEqual((agent.name, model), ("claude", "opus"))

    def test_runs_agy_with_the_model_that_the_configuration_names(self):
        agent, model = self.pick('[roles]\nreviewers = ["agy"]\n[agents.agy]\nmodel = "gemini-4-carbon-high"\n',
                                 author="claude")

        self.assertEqual((agent.name, model), ("agy", "gemini-4-carbon-high"))

    def test_leaves_the_model_to_codex_when_the_configuration_names_none(self):
        agent, model = self.pick('[roles]\nreviewers = ["codex"]\n', author="claude")

        self.assertEqual((agent.name, model), ("codex", None))

    def test_lists_the_effort_levels_that_each_adapter_sets(self):
        self.assertEqual(agents.AGENTS["claude"].efforts, ("low", "medium", "high", "xhigh", "max"))
        self.assertEqual(agents.AGENTS["codex"].efforts, ("low", "medium", "high", "xhigh", "max"))
        self.assertEqual(agents.AGENTS["agy"].efforts, ())

    def test_ends_the_command_with_2_for_an_effort_that_wissel_does_not_set_for_codex(self):
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught:
            self.pick('[roles]\nreviewers = ["codex"]\n', author="claude", effort="minimal")

        self.assertEqual(caught.exception.code, 2)
        self.assertIn("'minimal' isn't an effort that wissel sets for codex, the reviewer here; use one of: low, medium,"
                      " high, xhigh, max", err.getvalue())


class ReadOnlyRulesTest(unittest.TestCase):
    """The rules of a read-only run in the brief, which cli.py picks by the adapter of the agent that gets them."""

    def test_gives_claude_and_agy_the_same_rules_which_forbid_commands(self):
        claude, agy = (cli.read_only_rules(agents.AGENTS[name], "the repository", ()) for name in ("claude", "agy"))

        self.assertEqual(claude, agy)
        self.assertEqual(claude, (
            "- Only read files. Don't run shell commands, not even `cat` or `git`, and don't edit, create, or delete"
            " anything: this run blocks both. Don't search the web, open URLs, or call MCP tools, and don't start"
            " subagents, workflows, or scheduled tasks either; this run needs none of them. Where your instructions tell"
            " you to read files with a shell command, read them with your file-reading tool.\n"
            "- Read no files outside the repository: nobody can approve that in this run."))

    def test_tells_codex_to_read_files_with_commands_and_to_run_them_only_to_read(self):
        rules = cli.read_only_rules(agents.AGENTS["codex"], "the repository", ("/rules/engineering.md",))

        self.assertEqual(rules, (
            "- Only read files. This run gives you no file-reading tool, so read them with shell commands, such as `cat`,"
            " `sed -n`, `rg`, and `ls`, and run a command only to read. It doesn't load the project's instruction files,"
            " such as `AGENTS.md`, for you either: read the ones that apply yourself. Don't edit, create, or delete"
            " anything, and don't run a build, a test, an installer, or any other command that writes or reaches the"
            " network: the sandbox that your commands run in blocks both, so such a command fails. `git` fails in it too."
            " Don't search the web, open URLs, or call MCP tools, and don't start subagents, workflows, or scheduled tasks"
            " either; this run needs none of them.\n"
            "- Outside the repository, this run may read these files: /rules/engineering.md. Read no other file outside the"
            " repository: nobody can approve that in this run."))


class UsageTest(unittest.TestCase):
    def run_of(self, **changes):
        fields = {"agent": "agy", "run_id": RUN_ID, "model": "gemini-4-neon-xhigh", "response": "ok", "problem": "",
                  "seconds": 492.0, "usage": {"input_tokens": 16802, "cached_input_tokens": 12417,
                                              "output_tokens": 272, "reasoning_tokens": 205}}
        return agents.Run(**{**fields, **changes})

    def test_describes_what_a_run_used(self):
        text = agents.describe(self.run_of())

        self.assertEqual(text, f"Run {RUN_ID}: 8.2 min, 29,491 tokens (input 16,802, cached input 12,417,"
                               " output 272, reasoning 205).")

    def test_refuses_to_describe_a_run_that_reported_no_usage(self):
        with self.assertRaises(agents.AgentError) as caught:
            agents.describe(self.run_of(usage={}))

        self.assertIn("no usage", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
