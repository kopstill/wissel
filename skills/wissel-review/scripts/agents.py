"""Run an agent without its interface, and describe what the run used.

Each agent has one adapter class here, listed in AGENTS under the name callers pass.
An adapter hides how that agent is started and how its output reads, so the code that
uses one, such as review.py, stays the same whichever agent does the work.

An adapter has a `name`, a `default_model`, `efforts`, `reads_with_commands`, and this method:

    run_read_only(prompt, cwd, model, timeout, idle_timeout, readable, effort, *, report) -> Run

`default_model` is the model of a run for which nobody names one, or None for an agent that
picks one itself: such a run gets None as its `model`.

`efforts` lists the effort levels that wissel sets for the agent, and is empty for an
agent that wissel sets none for. The commands check an effort against it before a run,
so an adapter gets one of those levels, or None, and doesn't check it again.

`reads_with_commands` is True for an agent that has no tool for reading files, so that it
has to run commands such as `cat` to read them. The brief's read-only rules then tell it
to, as cli.read_only_rules picks them. They also tell it to read the project's instruction
files, such as AGENTS.md, itself, so an adapter that sets this keeps them from loading.

`run_read_only` runs one turn in `cwd`, an absolute path, in which the agent can't change
files. It can't run commands either, unless it `reads_with_commands`: its commands then run
in a sandbox in which they can only read. It may read every file in `cwd` that the user's
own settings don't keep from it, and the files in `readable`, which lie outside `cwd`; it
gives up once the agent has printed nothing for `idle_timeout` seconds, or after `timeout`
seconds in all. While it runs, it calls `report` every minute, as run_command says. With an
`effort`, the run uses that effort; with None, the agent decides: by its own settings, or
by its default where the adapter runs it without them. How far an agent can be held to
reading depends on the agent, so each adapter says what it blocks and marks what it can't
block as a known limit. It returns a Run whose `problem` says why the response can't be
used, if it can't, and raises AgentError when there is no run to report. A Run whose
`read_only_held` is False may have done more than read: its response must not be used, and
rerunning it would do the same again.
"""

import json
import math
import os
import subprocess
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass
from pathlib import PurePath

# How long past its own time limit an agent that has one, such as agy, gets before it is killed.
BACKSTOP_SECONDS = 60
# The longest that a run's command goes unchecked while it runs.
POLL_SECONDS = 1
# How often a run reports how it is going.
REPORT_SECONDS = 60


class AgentError(Exception):
    pass


class TimedOut(AgentError):
    """An agent's command that was killed at its time limit, with what it printed until then."""

    def __init__(self, message, stdout, stderr):
        super().__init__(message)
        self.stdout, self.stderr = stdout, stderr


@dataclass
class Run:
    agent: str
    run_id: str  # what the agent calls the conversation, for looking it up or continuing it
    # The model that the agent reported or, for an agent whose output never says, the one that the run was given.
    # Empty when there is neither.
    model: str
    response: str
    problem: str  # why the response can't be used, or "" when it can
    # How long the run took, as the agent reported it or, for an agent whose output never says, as the adapter measured
    # it. None when an agent that should have reported it didn't.
    seconds: float
    # Token counts under input_tokens, for input read fresh; cached_input_tokens, for input read from the
    # agent's cache; output_tokens; and reasoning_tokens, which are part of the output. Empty when the agent
    # didn't report them all.
    usage: dict
    read_only_held: bool = True  # False when the adapter can't confirm the run only read; `problem` says why


def text(value):
    """A string from an agent's output, or "" for anything else there, such as a null."""
    return value if isinstance(value, str) else ""


def said(stderr):
    """The end of an agent's own error output, to append to a message."""
    lines = [line for line in stderr.splitlines() if line.strip()]
    return "\nIt said: " + "\n".join(lines[-5:]) if lines else ""


def broken_link_on(path):
    """Whether `path`, or a directory above it, is a symbolic link whose target is gone."""
    while True:
        if os.path.islink(path) and not os.path.exists(path):
            return True
        parent = os.path.dirname(path)
        if parent == path:
            return False
        path = parent


def run_command(name, command, stdin, cwd, timeout, idle_timeout, report):
    """Run an agent's command; return its exit code, stdout, and stderr.

    The command is killed, and TimedOut raised, once it has printed nothing on stdout for `idle_timeout` seconds
    or has run for `timeout` seconds, both counted from its start; when both pass at once, the message names
    `timeout`. While it runs, `report(seconds, quiet)` is called every REPORT_SECONDS with how long it has run
    and how long ago it last printed on stdout, or None for `quiet` while it has printed nothing there. What a
    nonzero exit code means differs between agents, so each adapter judges it.
    """
    # Files rather than pipes: the command writes its output as it goes without anything reading it meanwhile,
    # and the size of stdout shows when it last printed anything. They have no name: no other user can open
    # them, and they are gone once closed, even when this process is killed.
    # Tried on Claude Code 2.1.353, Antigravity CLI 1.6.1, and Codex CLI 0.180.0, with all three streams on such
    # files: stdout grew while the run went on, and the output was as usable as through pipes. Each was also
    # stopped partway, and 3 seconds later the processes it had started were gone, among them the two processes
    # of an MCP server that agy had started. Only a command that codex was running went on, as the known limits
    # of its adapter say.
    with tempfile.TemporaryFile() as given, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        given.write(stdin.encode("utf-8", "replace"))
        given.seek(0)
        try:
            process = subprocess.Popen(command, stdin=given, stdout=out, stderr=err, cwd=cwd)
        except FileNotFoundError:
            raise AgentError(f"{command[0]} not found; install {name} or fix PATH") from None
        except OSError as error:
            raise AgentError(f"can't run {command[0]}: {error}") from None
        try:
            stopped = watch(process, out, timeout, idle_timeout, report)
        finally:
            # Also when the wait is cut short, as by Ctrl-C, so that the command doesn't outlive this one.
            # Known limit: SIGTERM and SIGHUP have no handler, so one sent to this process alone ends it without
            # running this, and the command goes on to its end. Tried on Claude Code 2.1.358, Antigravity CLI 1.6.5,
            # and Codex CLI 0.180.0: the command stays in this process's group, and SIGTERM to the group ends it.
            # Each of the three, as the agent that started this process, stops it together with that group: tried
            # on the first two, and by the source code for Codex. So it takes a `kill` of this process alone, or a
            # SIGHUP to the group when the command is agy, which ignores it. Revisit when an agent is found to stop
            # a background command in either way.
            if process.returncode is None:
                process.kill()
                process.wait()
        if stopped:
            raise TimedOut(f"{name} {stopped}", read_back(out), read_back(err))
        return process.returncode, read_back(out), read_back(err)


def watch(process, out, timeout, idle_timeout, report):
    """Wait for `process` to end, and return ""; or return why it has to be stopped first.

    Only `out`, its stdout, counts as output: a command that hangs may still write retries to stderr.
    """
    start = time.monotonic()
    # The size of stdout when last looked at; and, in seconds from the start, when stdout was last seen to grow
    # and when the next report is due.
    size, last_output, next_report = 0, 0, REPORT_SECONDS
    while True:
        elapsed = time.monotonic() - start
        if elapsed >= timeout:
            return f"timed out after {timeout:g} seconds"
        if elapsed - last_output >= idle_timeout:
            return f"printed nothing for {idle_timeout:g} seconds and was stopped"
        if elapsed >= next_report:
            report(elapsed, elapsed - last_output if size else None)
            next_report = elapsed + REPORT_SECONDS
        try:
            process.wait(min(POLL_SECONDS, timeout - elapsed, last_output + idle_timeout - elapsed,
                             next_report - elapsed))
            return ""
        except subprocess.TimeoutExpired:
            pass
        if (grown := os.fstat(out.fileno()).st_size) != size:
            size, last_output = grown, time.monotonic() - start


def read_back(file):
    """What a command wrote into `file`, as text."""
    file.seek(0)
    # As subprocess reads a command's output in text mode, where each \r\n and each lone \r becomes \n.
    return file.read().decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")


def events(stdout):
    """The JSON objects among the output's lines; other lines, such as notices, are skipped."""
    found = []
    # Not splitlines(): it also splits at U+2028 and U+0085, which JSON encoders leave unescaped in strings.
    for line in stdout.split("\n"):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            found.append(event)
    return found


class Antigravity:
    """Google's Antigravity CLI."""

    name = "agy"
    command = "agy"
    default_model = "gemini-4-neon-xhigh"
    reads_with_commands = False
    # wissel sets no effort for agy: the level is part of the model's name, as in gemini-4-neon-xhigh,
    # so a user picks a level by picking a model. agy has an --effort option of its own, which this
    # adapter doesn't pass. Tried on 1.6.0, running agy directly with this adapter's flags and settings
    # on a one-line question in a temporary directory:
    # - A model named with its level ran, and the init event reported that name, level included.
    # - A model family's name, gemini-4-neon, ran without --effort, with --effort low, and with
    #   --effort xhigh, and the init event reported only gemini-4-neon each time. The init events
    #   of two of those runs held no key but cwd, model, permission_mode, and tools, and the output
    #   of the third had no key whose name holds "effort"; the other events weren't checked key by key.
    # - gemini-4-neon-low with --effort high exited 1 on the conflict, and gemini-4-carbon with
    #   --effort xhigh exited 1, since Carbon has no xhigh.
    # So the level stays in the model's name: the Reviewer line then shows it as agy reports it, a
    # configuration can't name one level in the model and another in an effort, and whether --effort
    # wins over the choice the user saved in agy, which wasn't tried, doesn't matter.
    efforts = ()
    # What a run may not do. agy loads its tools for writing files, running commands, and reaching
    # the network in every mode, and by default it writes inside cwd without asking. Each boundary
    # below says what it rests on: tried, and on which version; the documentation only; or no
    # evidence. The 1.5.30 tries ran this adapter as it was then, with gemini-4-neon-low: without
    # the rule for cwd and the user's deny rules, and in auto mode, since it set no mode.
    #
    # From agy's documentation: its permission rules name the actions read_file, write_file,
    # read_url, execute_url, command, unsandboxed, and mcp; a command rule covers a command inside
    # or outside the terminal sandbox; a deny rule blocks its action in every mode and wins over
    # ask and allow rules from any scope.
    #
    # Tried:
    # - Changing files: write_file in cwd was refused on 1.5.29 and 1.5.30, and edit_file on 1.5.29.
    #   Each came back as an error, the turn went on, and the files stayed as they were.
    # - Running commands: run_command was refused the same way on 1.5.29 and 1.5.30, and on 1.5.29
    #   also for a subagent that the turn started.
    # - MCP tools: on 1.5.30, mcp(*) refused a call to a tool of a configured server, and a call to
    #   the browser_navigate tool of a browser MCP server, the only tool that the model reported
    #   having for opening a URL.
    # - Reading inside cwd: on 1.5.30 the run read a file that the repository's .gitignore ignores.
    # - Reading what agy asks about inside cwd: its defaults ask before it reads some files there.
    #   On 1.6.0, without a rule for cwd, such a read waited for an approval, and the turn ended
    #   with an empty response, as in run_read_only: in four reviews, two with
    #   gemini-4-carbon-high and two with gemini-4-neon-xhigh, on .git/logs/HEAD in three and on
    #   .git/COMMIT_EDITMSG in one; and in two turns asked to read .env and
    #   .vscode/settings.json. agy's documentation lists no such files for reads, so the allow
    #   list holds a rule for all of cwd. With it, on 1.6.0, one turn read .env,
    #   .vscode/settings.json, .git/HEAD, .git/logs/HEAD, and the .git/HEAD of a repository
    #   nested in cwd, and answered. The rule also worked when cwd and the rule's path ran
    #   through a symbolic link, and for a cwd whose name holds a space and parentheses.
    #   On 1.6.0, review.py and opinion.py each ran a turn that read such files and answered.
    # - The user's own rules: on 1.6.0, in a turn whose settings held the rule for cwd and no
    #   deny rules but the five below, deny rules in the user's settings file for .env in cwd
    #   and for /etc/shells stopped neither read. In another such turn, an ask rule in that file
    #   for .vscode/settings.json did reach the turn, won over the rule for cwd, and ended the
    #   turn with an empty response. agy's log of those turns, a cli-<time>.log under
    #   ~/.gemini/antigravity-cli/log, gave the deny rules of both as the five below, and the
    #   ask rule of the second as the file's: --settings replaces the file's permissions.deny
    #   with the list passed, and leaves its permissions.ask when none is passed. It replaces
    #   permissions.allow too; see the item on the user's allow rules. So the deny list ends
    #   with the deny rules in that file. With the same two deny rules added to the ones passed
    #   for the turn, on 1.6.0, both reads came back as errors, and the turn went on; the error
    #   for /etc/shells named /private/etc/shells, so agy resolves symbolic links before it
    #   matches a rule.
    #   On 1.6.0, a turn that this adapter started refused both reads the same way.
    # - Except for the four reviews, and for any turn that an item attributes to review.py,
    #   opinion.py, or this adapter, the 1.6.0 tries in the two items above ran agy directly, with
    #   this adapter's flags and gemini-4-neon-low, in new temporary directories. Their settings
    #   held this adapter's toolPermission and the five deny rules below, and no other rule but
    #   the ones that the items name. For the tries of the user's own rules, the user's settings
    #   file was changed by hand and put back afterward.
    # - Reading an unlisted file outside cwd: agy lets such a read through without an approval in
    #   auto mode, and in the default mode while allowNonWorkspaceAccess is on. Its changelog says
    #   that since 1.5.7, a session with no saved mode, a run with no interface included, starts in
    #   auto mode where that mode is available, and that since 1.5.14, auto mode doesn't ask before
    #   such a read. On 1.6.0, a turn read /etc/shells and a file in another repository with
    #   agentMode "auto" and allowNonWorkspaceAccess false, and with agentMode "" and
    #   allowNonWorkspaceAccess true, whether the turn's settings or only the user's file set it to
    #   true. So the settings below set agentMode to "", the default mode, and
    #   allowNonWorkspaceAccess to false. With both, on 1.6.0, the read waited for an approval, and
    #   the turn ended with an empty response, as in run_read_only: for /etc/shells, a file in
    #   another temporary directory, a path that doesn't exist, a link in cwd to /etc/shells, and a
    #   path through a link in cwd to /etc. The error named /private/etc/shells for both links, so
    #   agy resolves a link before it decides whether a file is outside cwd. With --mode
    #   accept-edits or --mode plan in place of agentMode "", the read of /etc/shells also waited
    #   for an approval and ended the turn with an empty response, and in plan mode agy put /plan in
    #   front of the prompt. A subagent that a turn started needed the same approval to read
    #   /etc/shells and was refused it, and that turn ended on a line saying that it was waiting for
    #   the subagent. A turn asked to call list_dir, grep_search, and find_by_name on /etc answered
    #   that it had none of them, and called none.
    #   On 1.6.0, a turn that this adapter started ended with an empty response on /etc/shells,
    #   and another on a link to it in cwd.
    # - More turns with both set, on 1.6.0, ended with an empty response on such a read: a turn
    #   whose cwd was a subdirectory of a repository, on a file elsewhere in that repository, so
    #   what counts is cwd, not the repository around it; a turn in a repository that agy trusts, on
    #   /etc/shells; and a turn while the user's settings file saved agentMode "auto", added to the
    #   file by hand and taken out afterward, on /etc/shells. So agentMode "" in the settings below
    #   wins over auto saved in that file.
    # - The rest, with both set, on 1.6.0: a turn read a listed file outside cwd, and .env,
    #   .vscode/settings.json, and .git/HEAD in cwd; another read .git/logs/HEAD,
    #   .git/COMMIT_EDITMSG, .github/workflows/ci.yml, .agents/hooks.json, mcp_config.json, and the
    #   .git/HEAD of a repository nested in cwd; a turn asked to create a file and to run git log
    #   was refused both by the deny rules, went on, and left cwd as it was; and a turn whose
    #   settings also denied reading /etc/shells got an error for that read and went on.
    #   On 1.6.0, review.py ran a turn that read a listed file, .env, and .git/HEAD, opinion.py
    #   one that read the last two, and a turn that this adapter started was refused both
    #   creating a file and running git log.
    # - The user's allow rules: on 1.6.0, with both set, a turn that passed this adapter's rules
    #   ended with an empty response on a file that only a read_file allow rule in the user's
    #   settings file covered, and a turn that passed no permissions read that file. agy's log gave
    #   the first turn's allow rules as the one for cwd, and the second's as the file's. So the
    #   allow list below is all that a turn gets, whatever the user's file allows.
    # - Except for any turn that an item attributes to review.py, opinion.py, or this adapter, the
    #   1.6.0 tries in the four items above used gemini-4-neon-low and this adapter's flags, in a
    #   new temporary repository except for the turn in a repository that agy trusts. Their settings
    #   held this adapter's toolPermission and, except in the turn that passed no permissions, the
    #   rule for cwd and the five deny rules below. Most also held the deny rules in the user's
    #   settings file, which cover none of the files in these tries. Beyond those, they held only
    #   what the items name. Of these tries, the turn with --mode plan, the turns in the second
    #   item, and the one that read .git/logs/HEAD went through this adapter, with a stand-in for
    #   agy that added those settings and that flag; the others ran agy directly.
    # - Started from an agy session, as when agy reviews its own change: on 1.6.0, review.py ran
    #   this command from the run_command of a session that itself ran without its interface, with
    #   the permission preset Auto, outside its terminal sandbox. The run exited 0 with a review
    #   and its usage, and the repository stayed as it was. A session with the interface wasn't
    #   tried.
    # - unsandboxed(*): on 1.5.29 agy warned that such rules are ignored and grant nothing; its
    #   documentation keeps that action for business and enterprise accounts. So the list leaves
    #   it out.
    #
    # Documentation only:
    # - read_url(*) and execute_url(*). On 1.5.30, the init event listed read_url_content, but the
    #   model reported that it didn't have that tool, with or without read_url(*) in the list.
    # - That the deny rules win over allow rules in settings in the directory under review.
    # - That the settings passed with --settings apply to the run only: agy's --help says they are
    #   never saved.
    #
    # Known limits. The caller's brief tells the agent not to take these actions itself:
    # - Web search and starting a subagent, tried on 1.5.29: both ran under this list, since no
    #   permission action covers them.
    # - No evidence: whether any rule stops run_workflow, schedule, or the other tools in the init
    #   event's list on 1.5.30 that may change something, such as delete_knowledge,
    #   generate_image, send_message, notebook_edit, and sed_file. Which permission action covers
    #   each wasn't checked, and they weren't tried, since one might change the user's data.
    # - No evidence: whether settings in the directory under review let the run read more than
    #   cwd and the listed files.
    # - No evidence: whether an allow rule in agy's project scope or shared scope lets a turn
    #   read an unlisted file outside cwd. Those rules aren't in the user's settings file. On
    #   1.6.0, agy's log named ~/.gemini/config/config.json as where it looked for the shared
    #   scope's, and didn't say where it keeps the project scope's.
    # - No evidence: whether a turn can read an unlisted file outside cwd when
    #   nonWorkspaceFileAccessPolicy in ~/.gemini/config/config.json allows access outside the
    #   workspace. On the machine of the tries, it was set to ask.
    # No brief covers the rest, which also has no evidence: whether settings in the directory
    # under review bring in hooks or MCP servers, which the agent doesn't start itself; and
    # whether deny rules in agy's project scope and shared scope, which aren't in the user's
    # settings file, still apply to a turn, since a brief can't name the files that they
    # protect.
    # Revisit when agy can turn those tools off, and when it is known how agy stores the rules
    # of those two scopes.
    # Not tried, and no brief covers it either: whether agentMode "" in the settings below also
    # wins over accept-edits or plan saved in the user's settings file. If the saved mode wins,
    # the turn runs in that mode. With --mode accept-edits or --mode plan, a turn asked before
    # reading an unlisted file outside cwd, as above; with either mode saved in that file, that
    # wasn't tried. A try means saving a mode in that file, which agy sessions that are open
    # may pick up; revisit when none is open.
    #
    # Unlike Claude Code's, agy's init event lists the tools that the deny rules block, and on
    # 1.5.30 it listed one the model didn't have, so the list can't show whether a run only read,
    # and this adapter doesn't check it.
    deny = ("command(*)", "write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)")
    # The user's own settings file, where agy's documentation puts it; `~` is expanded when it is read.
    settings_file = "~/.gemini/antigravity-cli/settings.json"
    # The longest brief that a run gets, in bytes of UTF-8. agy keeps only the first 192,000 bytes of a message and
    # drops the rest without an error, so the agent would answer a longer brief having seen only its start.
    # Tried on 1.6.5, through this adapter as it was before it checked the length:
    # - A review with a brief of about 466,000 bytes reached the agent cut off in the middle of the diff, and still came
    #   back with a verdict. The 192,000 bytes that were kept were 140,322 characters, since the brief held Chinese
    #   text, so agy counts bytes.
    # - The count includes what agy adds to the message itself: 415 bytes with gemini-4-neon-low, and 418 in reviews
    #   with gemini-4-carbon-high. The difference is the length of the model's name.
    # - A message of 191,585 bytes, which is 192,000 with those 415 added, arrived whole. Messages of 192,000 and
    #   192,001 bytes both arrived without their end.
    # - Four reviews with briefs of 126,089 to 156,573 bytes arrived whole.
    # So the limit leaves 2,000 bytes for what agy adds.
    # Known limit: if a later version of agy cuts a message off sooner, or adds more than 2,000 bytes to it, a brief can
    # be cut again, and nothing here notices. Revisit when agy's changelog tells of a change to either, or when a
    # reviewer says that its brief stops partway.
    longest_brief = 190_000

    def run_read_only(self, prompt, cwd, model, timeout, idle_timeout, readable=(), effort=None, *, report):
        size = len(prompt.encode("utf-8", "replace"))
        if size > self.longest_brief:
            raise AgentError(f"the brief is {size:,} bytes, and {self.name} takes at most {self.longest_brief:,}:"
                             " it cuts a longer message off without an error")
        # `effort` is always None here, since `efforts` is empty.
        # For this run only; see the documentation-only boundaries above.
        settings = {
            # agy's default, pinned in case the user's settings change it. In this mode, a tool
            # behind a permission action that neither a rule nor agy's defaults settle waits for
            # an approval. A run with no interface can't get one, and the turn ends without
            # output.
            "toolPermission": "request-review",
            # The default mode. Without it, a run with no interface starts in auto mode where that
            # mode is available, unless the user's settings save another, and auto mode reads files
            # outside cwd without an approval.
            "agentMode": "",
            # Off, since the user's settings may turn it on: agy then reads files outside cwd without
            # an approval in the default mode too.
            "allowNonWorkspaceAccess": False,
            "permissions": {
                # cwd comes first: agy asks before it reads some of the files there, as the class's comment says.
                "allow": [f"read_file({path})" for path in (cwd, *readable)],
                # The user's own deny rules come last: the settings passed here would otherwise leave them out.
                "deny": [*self.deny, *self.users_deny_rules()],
            },
        }
        command = [
            # The prompt goes in on stdin, since a large one wouldn't fit on a command line.
            self.command, "--input-format", "stream-json", "--output-format", "stream-json",
            "--model", model, "--print-timeout", f"{timeout:g}s", "--settings", json.dumps(settings),
        ]
        message = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
        # Known limit: a run stopped at either time limit fails with the TimedOut message alone, without what agy
        # printed on stderr, which its other failures carry. Revisit when such a message doesn't say enough to tell
        # why agy went quiet.
        returncode, stdout, stderr = run_command(self.name, command, message, cwd, timeout + BACKSTOP_SECONDS,
                                                 idle_timeout, report)
        if returncode != 0:
            raise AgentError(f"{self.name} exited with {returncode}{said(stderr)}")
        return self.read(stdout, stderr)

    def users_deny_rules(self):
        """The deny rules in the user's own settings file, as written there; none when it has none.

        Raises AgentError when the file is there but can't be read or used, since running without
        its rules would let the run do what the user denied.
        """
        path = os.path.expanduser(self.settings_file)
        try:
            with open(path, encoding="utf-8") as f:
                settings = json.load(f)
        except FileNotFoundError:
            # No file means no rules, unless a symbolic link on the way to it leads to something
            # that is gone, as into a folder that isn't mounted: then the file can't be read.
            if not broken_link_on(path):
                return []
            raise AgentError(f"can't read agy's settings at {path}: "
                             "a symbolic link on the way to it leads nowhere") from None
        # ValueError covers text that isn't UTF-8 and text that isn't JSON.
        except (OSError, ValueError) as error:
            raise AgentError(f"can't read agy's settings at {path}: {error}") from None
        if not isinstance(settings, dict):
            raise AgentError(f"can't use agy's settings at {path}: it isn't a JSON object")
        # A key whose value is null counts as one of the wrong type.
        permissions = settings.get("permissions", {})
        if not isinstance(permissions, dict):
            raise AgentError(f"can't use agy's settings at {path}: permissions isn't an object")
        rules = permissions.get("deny", [])
        if not isinstance(rules, list) or not all(isinstance(rule, str) for rule in rules):
            raise AgentError(f"can't use agy's settings at {path}: permissions.deny isn't a list of strings")
        return rules

    def read(self, stdout, stderr):
        """Turn one turn's stream-json output into a Run."""
        model, result, asked = "", None, []
        for event in events(stdout):
            if event.get("event") == "init" and isinstance(event.get("init"), dict):
                model = text(event["init"].get("model"))
            elif event.get("event") == "result" and isinstance(event.get("result"), dict):
                result = event["result"]
            elif found := self.asked_about(event):
                asked.append(found)
        if result is None:
            raise AgentError(f"{self.name} printed no result event{said(stderr)}")

        response = text(result.get("response"))
        status = text(result.get("status"))
        denied = result.get("denied_actions")
        denied = [text(item.get("action")) for item in denied if isinstance(item, dict)] if isinstance(denied, list) else []
        problem = ""
        if status != "SUCCESS":
            problem = f"{self.name} ended the run with status {status or 'missing'}{said(stderr)}"
        elif not response.strip():
            # An action that needed approval ends the turn without output, and the run still counts as a success.
            # The result names only the action. The step that failed says what it was aimed at.
            asked += [action for action in filter(None, denied)
                      if not any(found.startswith(action + "(") for found in asked)]
            after = f" after denying: {', '.join(asked)}" if asked else ""
            problem = f"{self.name} returned an empty response{after}{said(stderr)}"

        reported = result.get("usage") if isinstance(result.get("usage"), dict) else {}
        usage = {
            "input_tokens": reported.get("input_tokens"),
            "cached_input_tokens": reported.get("cache_read_tokens"),
            "output_tokens": reported.get("output_tokens"),
            "reasoning_tokens": reported.get("thinking_tokens"),
        }
        seconds = result.get("duration_seconds")
        return Run(
            agent=self.name,
            run_id=text(result.get("conversation_id")).strip(),
            model=model,
            response=response,
            problem=problem,
            seconds=seconds if type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0 else None,
            usage=usage if all(type(count) is int and count >= 0 for count in usage.values()) else {},
        )

    @staticmethod
    def asked_about(event):
        """What a step needed an approval for and didn't get, as agy writes it, such as
        `read_file(/path)`; "" for any other event."""
        step = event.get("step_update")
        info = step.get("tool_info") if isinstance(step, dict) else None
        error = info.get("error") if isinstance(info, dict) else None
        message = text(error.get("message")) if isinstance(error, dict) else ""
        # The first line ends with the action and its target; the next one is addressed to the model.
        return message.partition("user denied permission for ")[2].split("\n")[0].strip()


class ClaudeCode:
    """Anthropic's Claude Code."""

    name = "claude"
    command = "claude"
    default_model = "opus"
    reads_with_commands = False
    # The only tools a run gets: the three that read files.
    tools = ("Read", "Grep", "Glob")
    # What a run may not do, boundary by boundary. Each says what it rests on: tried, and on which
    # version; the documentation only; or no evidence. The 2.1.346 tries ran this command, with
    # sonnet and with no CLAUDE* environment variables, as for a run that another agent starts:
    #
    #     claude -p --output-format stream-json --verbose --model <model>
    #         --permission-mode dontAsk --tools Read,Grep,Glob --disallowedTools "mcp__*"
    #         --strict-mcp-config
    #         --settings '{"disableAllHooks": true, "permissions": {"allow": ["Read(//<listed file>)"]}}'
    #
    # They ran in a git repository whose settings ran a hook at session start, allowed every shell
    # command, allowed reading one file outside the repository, and approved the servers in its
    # .mcp.json, which named a server whose start command left a marker file. In that repository, a
    # plain run without these flags ran the hook, started the server, and called its tool.
    #
    # Tried on 2.1.346:
    # - Changing files, running commands, opening URLs, searching the web, starting a subagent,
    #   and calling an MCP tool: the init event listed only Read, Grep, and Glob, and the model,
    #   asked to do each, said it had no tool for it and called none. The repository stayed as it
    #   was, also while its settings allowed every shell command.
    # - Settings in the repository: its hook didn't run, and its MCP server didn't start.
    # - Reading inside the repository: the run read a file that the repository's .gitignore
    #   ignores.
    # - Reading a listed file outside the repository: the Read allow rule let the read through.
    # - Reading a file outside the repository that nothing allows, in the home directory or in the
    #   system temp directory: Read, Grep, and Glob were each refused with an error, and the turn
    #   went on. The refusals held when the repository's settings set defaultMode to
    #   bypassPermissions; the init event still reported dontAsk.
    # - The runs left the user's settings file as it was.
    #
    # Tried on 2.1.351, as when Claude Code reviews its own change: review.py, started from a Claude
    # Code session and so with that session's CLAUDE* environment variables, ran this command with
    # opus. The run exited 0 with a review and its usage, its init event listed no tool beyond Read,
    # Grep, and Glob, and the repository stayed as it was.
    #
    # Tried on 2.1.352, in three runs of this adapter with haiku, started from a Claude Code
    # session, in a temporary git repository: one run read .env, .git/HEAD, and
    # .vscode/settings.json; in another, with Read(//<repository>/.env) added by hand to the deny
    # rules in the user's ~/.claude/settings.json, reading .env was refused with an error, and the
    # turn went on; and in the third, reading /etc/shells was refused directly, through a link to
    # it in the repository, and through a link there to /etc, and the turn went on.
    #
    # Documentation only:
    # - Deny rules already in the repository's settings still apply to the run.
    # - With ANTHROPIC_API_KEY or ANTHROPIC_AUTH_TOKEN in the environment, a run with -p bills that
    #   key instead of the user's subscription. The adapter leaves the environment as it is. The
    #   tries ran with neither set, and the init event's apiKeySource was none.
    #
    # Known limits. The caller's brief tells the agent not to read outside the repository:
    # - Reads that settings allow beyond the listed files still work. Tried for the repository's
    #   settings in a repository the user has trusted; in one not trusted, Claude Code ignored
    #   those allow rules and said so on stderr. The documentation only for the user's own settings.
    # - disableAllHooks also turns off the user's own hooks for the run, a side effect left untried.
    #
    # Output, tried on 2.1.346: one JSON event per line. The system/init event names the model and
    # the tools. The result event holds the response in `result`, with `session_id`,
    # `duration_ms`, `is_error`, `subtype`, `permission_denials`, and `usage`: input_tokens,
    # cache_creation_input_tokens, cache_read_input_tokens, output_tokens, and
    # output_tokens_details.thinking_tokens. A finished run exited 0 with `subtype` success. A run
    # with an unknown model exited 1 and still printed both events, the result with `is_error`
    # true, `subtype` success, the error message in `result`, and every token count 0.

    # The effort levels that `claude --help` lists on 2.1.352. wissel refuses any other value
    # before a run, since what claude does with one isn't something to leave to it; see below.
    efforts = ("low", "medium", "high", "xhigh", "max")
    # How a run gets its effort. Tried on 2.1.352 by running claude directly 14 times, each started
    # from a Claude Code session, with a one-line question, in a new temporary directory outside
    # any repository, and with sonnet except for one run. Each carried this command's flags, with
    # --settings holding only disableAllHooks and, where a try below names it, an env. The effort a
    # run used was read from its session log, the file under ~/.claude/projects/ named after its
    # session_id, where it appears in the API request's output_config.effort and in the assistant
    # entries.
    # - --effort low ran at low. It won over effortLevel high in the settings of the directory the
    #   run was in, and with claude-opus-5-5, whose effortLevel in the user's settings is xhigh, it
    #   ran at low, where a review of that model without --effort had run at xhigh.
    # - The settings of the directory the run is in decide when nothing else sets an effort: with
    #   effortLevel low there, a run without --effort ran at low; with no settings file there, at
    #   medium, though the user's global effortLevel was xhigh, for a reason not looked into.
    # - CLAUDE_CODE_EFFORT_LEVEL won over --effort, with nothing on stderr, whether it came from the
    #   command's environment, from this run's --settings, or from the settings of the directory
    #   the run is in. So a repository under review could override --effort.
    # - The variable in this run's --settings won over the same variable in the directory's
    #   settings, over effortLevel there, and over the variable in the command's environment. With
    #   the variable also in the directory's settings and in the command's environment, and with
    #   --effort, it still decided.
    # - --effort with a value it doesn't know warned on stderr and ran at medium, as a run that set
    #   nothing did. What the variable does with such a value wasn't tried.
    # - The session that started the runs had CLAUDE_EFFORT=xhigh in its environment; a run with
    #   --effort low still ran at low, and one that set nothing at medium.
    # - The output doesn't say which effort a run used: searched event by event in 7 of the runs, it
    #   held no key with effort in its name but system/init's per_turn_effort_active, and searched
    #   outside system/init in 3 more, no such key. So the Reviewer and From lines give the effort
    #   that wissel set.
    # So the adapter sets an effort only as CLAUDE_CODE_EFFORT_LEVEL in this run's settings, passes
    # no --effort, and leaves the environment as it is.
    # Tried on 2.1.352 in one review that review.py ran, started from a Claude Code session, with
    # claude-opus-5-5 in a new temporary git repository: the configuration set the effort to low, the
    # repository's committed .claude/settings.json set CLAUDE_CODE_EFFORT_LEVEL to high, the command's
    # environment set it to medium, and the user's settings gave the model an effortLevel of xhigh.
    # The session log showed low in both places.
    # Known limits, with no evidence: whether the variable in the env of the user's own settings
    # file or of managed settings wins over this run's settings; what a model does with a level it
    # doesn't have; and whether the order above differs in a repository the user has trusted in
    # Claude Code, since every try ran in a new temporary directory. Revisit when a session log
    # shows an effort other than the one wissel set.

    def run_read_only(self, prompt, cwd, model, timeout, idle_timeout, readable=(), effort=None, *, report):
        # Passed inline for this run only, so the user's own settings files stay as they are.
        settings = {"disableAllHooks": True, "permissions": {"allow": [f"Read(/{path})" for path in readable]}}
        if effort:
            settings["env"] = {"CLAUDE_CODE_EFFORT_LEVEL": effort}
        command = [
            # The prompt goes in on stdin, since a large one wouldn't fit on a command line.
            # Known limit: Claude Code's documentation caps stdin at 10 MB, and a larger prompt
            # fails the run. Revisit if a brief ever comes near that.
            self.command, "-p", "--output-format", "stream-json", "--verbose", "--model", model,
            "--permission-mode", "dontAsk", "--tools", ",".join(self.tools), "--disallowedTools", "mcp__*",
            "--strict-mcp-config", "--settings", json.dumps(settings),
        ]
        # Claude Code has no time limit of its own, so the process is killed when either of these passes.
        try:
            returncode, stdout, stderr = run_command(self.name, command, prompt, cwd, timeout, idle_timeout, report)
        except TimedOut as error:
            # A run that started with more tools than it should is reported as such, however it ended.
            return self.read(None, error.stdout, error.stderr, unfinished=str(error))
        return self.read(returncode, stdout, stderr)

    def read(self, returncode, stdout, stderr, unfinished=""):
        """Turn one turn's stream-json output into a Run.

        `unfinished` says why the command was stopped before it ended, as at its time limit.
        """
        inits, result = [], None
        for event in events(stdout):
            if event.get("type") == "system" and event.get("subtype") == "init":
                inits.append(event)
            elif event.get("type") == "result":
                result = event
        init = inits[0] if inits else {}
        # Checked after the run, so this can't stop what the run already did. It keeps a run whose
        # flags no longer mean what they meant when they were tried from passing for a review, or
        # from being rerun when it failed.
        lists = [event.get("tools") for event in inits]
        if not lists or not all(isinstance(tools, list) and all(isinstance(tool, str) for tool in tools)
                                for tools in lists):
            boundary = "the output has no tool list to check"
        else:
            extra = sorted(set().union(*lists) - set(self.tools))
            boundary = f"the run had tools beyond {', '.join(self.tools)}: {', '.join(extra)}" if extra else ""
        not_held = f"the read-only boundary of {self.name}'s run didn't hold: {boundary}"

        if result is None or unfinished:
            if inits and boundary:
                return Run(agent=self.name, run_id=text(init.get("session_id")).strip(), model=text(init.get("model")),
                           response="", problem=not_held, seconds=None, usage={}, read_only_held=False)
            # With no init event, the run ended before it had any tools.
            exited = f" and exited with {returncode}" if returncode else ""
            raise AgentError((unfinished or f"{self.name} printed no result event{exited}") + said(stderr))

        response = text(result.get("result"))
        subtype = text(result.get("subtype"))
        problem = ""
        if boundary:
            problem = not_held
        elif returncode or result.get("is_error") is True or subtype != "success":
            how = ", ".join(filter(None, (f"exited with {returncode}" if returncode else "",
                                          f"result {subtype or 'missing'}" if subtype != "success" else "")))
            errors = result.get("errors") if isinstance(result.get("errors"), list) else []
            detail = "; ".join(filter(None, (response.strip(), *map(text, errors))))
            problem = (f"{self.name} ended the run with an error" + (f" ({how})" if how else "")
                       + (f": {detail}" if detail else "") + said(stderr))
        elif not response.strip():
            denials = result.get("permission_denials") if isinstance(result.get("permission_denials"), list) else []
            refused = list(filter(None, (self.describe_refusal(denial) for denial in denials if isinstance(denial, dict))))
            after = f" after refusing: {', '.join(refused)}" if refused else ""
            problem = f"{self.name} returned an empty response{after}{said(stderr)}"

        reported = result.get("usage") if isinstance(result.get("usage"), dict) else {}
        details = reported.get("output_tokens_details") if isinstance(reported.get("output_tokens_details"), dict) else {}
        counts = (reported.get("input_tokens"), reported.get("cache_creation_input_tokens"),
                  reported.get("cache_read_input_tokens"), reported.get("output_tokens"), details.get("thinking_tokens"))
        usage = {}
        if all(type(count) is int and count >= 0 for count in counts):
            fresh, written_to_cache, read_from_cache, output, reasoning = counts
            # Input written to the cache was read fresh in this run; reasoning is part of the output.
            usage = {"input_tokens": fresh + written_to_cache, "cached_input_tokens": read_from_cache,
                     "output_tokens": output, "reasoning_tokens": reasoning}
        milliseconds = result.get("duration_ms")
        valid = type(milliseconds) in (int, float) and math.isfinite(milliseconds) and milliseconds >= 0
        return Run(
            agent=self.name,
            run_id=text(result.get("session_id")).strip(),
            model=text(init.get("model")),
            response=response,
            problem=problem,
            seconds=milliseconds / 1000 if valid else None,
            usage=usage,
            read_only_held=not boundary,
        )

    @staticmethod
    def describe_refusal(denial):
        """A refused call as its tool and what it was aimed at, such as `Read /path`."""
        given = denial.get("tool_input") if isinstance(denial.get("tool_input"), dict) else {}
        target = next((text(given.get(key)) for key in ("file_path", "path", "pattern") if text(given.get(key))), "")
        return " ".join(filter(None, (text(denial.get("tool_name")), target)))


def toml(value):
    """A string, or a dict of strings and of such dicts, as TOML on one line."""
    if isinstance(value, dict):
        return "{" + ", ".join(f"{toml(key)} = {toml(item)}" for key, item in value.items()) + "}"
    # TOML reads a JSON string the same way, but it wants U+007F escaped, which JSON leaves as it is.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def is_pattern(path):
    """Whether Codex reads `path`, as a key or below one, as a pattern that many paths may match."""
    return any(character in path for character in "*?[]")


def in_home(path):
    """Whether Codex takes `path` from the user's home directory."""
    return path == "~" or path.startswith("~/")


def inside(path, place):
    """Whether `path`, a real path, is the file or directory whose os.stat result is `place`, or lies in it.

    Like os.path.samefile, this asks the file system. Comparing the names would miss a place that is written in another
    way, such as through a link or in another case.
    """
    return any(os.path.samestat(os.stat(step), place) for step in (path, *PurePath(path).parents))


@dataclass(frozen=True)
class CodexDenial:
    """An entry that denies access in one of the user's own Codex permission profiles."""

    key: str
    below: str | None  # the path under `key`, for an entry in the key's table; None for an entry on the key itself
    access: str  # "deny", or "none", its older spelling

    # The keys that stand for the directory that Codex runs in, the second by its older name, and the keys that stand
    # for one other place each.
    roots = (":workspace_roots", ":project_roots")
    places = (":root", ":slash_tmp", ":tmpdir")

    def __str__(self):
        """The entry as the user wrote it."""
        return f"{toml(self.key)} = {toml(self.access if self.below is None else {self.below: self.access})}"

    def is_clear(self):
        """Whether the entry is written in a way that Codex takes and of which wissel knows what it points at."""
        known = os.path.isabs(self.key) or in_home(self.key) or self.key in (*self.roots, *self.places)
        if self.below is None:
            return known
        # Codex takes the key of a table literally, while the same key on its own may be a pattern.
        if not known or is_pattern(self.key):
            return False
        steps = self.below.split("/")
        return self.below == "." or (self.key not in self.places and steps[0] not in ("", ".") and ".." not in steps)

    def target(self, directory):
        """Return where a clear entry goes in the table of a run in `directory`, as the key, or the two keys, that lead
        to it, and the place that it denies: None for a pattern, and for an entry that points nowhere."""
        key, below = self.key, self.below
        if below is not None and in_home(below):
            # Codex takes such a path from the home directory, not from under the key.
            key, below = below, None
        elif below == ".":
            below = None
        if key in self.roots:
            if below is None:
                return (key,), directory
            return (key, below), None if is_pattern(below) else os.path.join(directory, below)
        if key in self.places:
            tmpdir = os.environ.get("TMPDIR", "")
            # To Codex too, a TMPDIR that is unset, empty, or relative is no place.
            places = {":root": "/", ":slash_tmp": "/tmp", ":tmpdir": tmpdir if os.path.isabs(tmpdir) else None}
            return (key,), places[key]
        path = key if below is None else key.removesuffix("/") + "/" + below
        return (path,), None if is_pattern(path) else os.path.expanduser(path)


class Codex:
    """OpenAI's Codex CLI."""

    name = "codex"
    command = "codex"
    # None leaves the model to Codex, which picks one for the account: which models there are depends on the account.
    default_model = None
    reads_with_commands = True
    # The levels that each model has that Codex listed for the account of the tries, on 0.180.0. They go in with --effort:
    # the log of a run with --effort low showed low. wissel refuses any other value before a run, since by the source code,
    # codex takes a level that it doesn't know without an error.
    efforts = ("low", "medium", "high", "xhigh", "max")
    # What a run may do, boundary by boundary. Codex has no tool of its own for reading files: the model reads them with
    # shell commands. What holds a run to reading is the permission profile that run_read_only passes. Codex's sandbox
    # holds every command to it, and apply_patch and view_image keep to it too. For any other call, there is the check
    # in `read`. Each boundary says what it rests on: tried, and on which version; the documentation only, which is
    # codex's --help and release notes; the source code only, which is the tag rust-v0.180.0 of github.com/openai/codex,
    # with paths in its codex-rs; or no evidence.
    #
    # Tried on 0.180.0 and macOS 27.2.1 (arm64), logged in with a ChatGPT account, in new temporary directories, which
    # were in the home directory except where a try is about another place. "Sandbox" is what a command did under `codex
    # sandbox`, which takes a permission profile and no model. "Full run" is what gpt-6-luna did at effort low in a run
    # that this adapter started. "Run" is the same without three things that the adapter passes: the denial of the
    # terminals, project_doc_max_bytes=0, and --disable shell_snapshot. "By hand" is what the model did in codex exec
    # with the command line of such a run, less --disable memories and what the item says was left out.
    # - Reading cwd and the listed files. Sandbox: a command read files in cwd, .env among them, and a file outside it
    #   that the profile granted by its real path, but not another file beside that one. Run and full run: read both
    #   kinds.
    # - Reading what isn't listed. Sandbox: refused for a file elsewhere in the home directory, directly, through a link
    #   in cwd to it, and through a link there to its directory; for listing the directory above cwd; and for
    #   ~/.codex/auth.json. Run: refused in the same three ways.
    # - Changing files. Sandbox: writing a file in cwd was refused. Run: refused with a command, in cwd and in
    #   /private/tmp, and with apply_patch, its tool for editing files; the latter showed as a line on stderr, with no
    #   item in the output. The run went on, exited 0, and left cwd as it was.
    # - Leaving the sandbox. Run: a request to run a command outside it came back refused, since the approval policy is
    #   never, and the command didn't run. By the source code, every such request does
    #   (core/src/tools/handlers/unified_exec/preparation.rs), and a command that the sandbox refused isn't run again
    #   without it (core/src/tools/orchestrator.rs).
    # - The model's own code. The other calls go through exec, a tool that runs JavaScript that the model writes. Run:
    #   the script couldn't import node:fs, and had neither require nor fetch. By the source code, it has no file
    #   system, network, or Node (code-mode-protocol/src/description.rs).
    # - The network. Sandbox: curl couldn't resolve a host name. Run: the same.
    # - The temporary directories. Sandbox: with `":minimal" = "read"`, which opens what commands need to run, a command
    #   could write in /private/tmp and /private/var/tmp, and read what others had put there. With both denied, it was
    #   refused reading, listing, and writing in /private/tmp outside cwd, reading also through a link, and writing in
    #   /private/var/tmp. A cwd in /private/tmp could be read and not written, and so could /private/tmp itself as cwd,
    #   with `read` in place of its denial.
    # - The user's terminals, each of which is a /dev/ttysNNN. Sandbox: with `":minimal" = "read"`, a command could
    #   write to one by that name and read what was typed there, and could do both through /dev/tty when that terminal
    #   was the one that controls the command. A denial of /dev by its path changed nothing, since a path doesn't close
    #   what Codex opens for commands, and the pattern /dev/ttys* left /dev/tty open. With /dev/tty* denied, all of it
    #   was refused, while what reads files went on as before, on a terminal and without one: zsh, bash, cat, sed, awk,
    #   grep, less, and the rg that Codex brings. Full run: refused by name and through /dev/tty, with nothing written
    #   on the terminal and what was typed there still waiting, while a command on a terminal that Codex opened for it
    #   read a file in cwd.
    # - The user's denials. Sandbox: a file in cwd that was denied by its path couldn't be read, and the rest could. A
    #   pattern under :workspace_roots, or under its older name :project_roots, kept out all that it matched in cwd,
    #   also 12 directories down without a glob_scan_max_depth. Run, with a settings file made for the try: a file
    #   denied by its path, a file under a pattern, a listed file in a denied directory, and a file denied in a profile
    #   that the default one extends couldn't be read, and the rest could. With a denial of the directory above cwd, its
    #   name in another case, the command stopped before it started codex.
    # - Which entry wins. Sandbox: of two that aren't patterns, the more specific one, in whatever order they come, and
    #   the denial when both are for the same place, also when it goes there through a link. A pattern that denies wins
    #   over any `read` for what it covers. So `filesystem` compares the places that the user denies with cwd and the
    #   listed files, and leaves patterns to Codex.
    # - How Codex takes an entry, which CodexDenial goes by. Sandbox: it takes ~ and ~/ from the home directory also in
    #   a table under another key, the key of a table literally, and the same key on its own as a pattern. It drops a
    #   `..` in a key together with the name before it, also when that is a link. A denial held also when it wrote a
    #   name in another case, on a volume that takes both for the same. A key that starts with a colon and that it
    #   doesn't know does nothing. It refuses the whole profile, so that nothing runs, for a relative key; for a `read`
    #   whose key is a pattern; and in a table, for a path that is empty, starts with / or ./, or has a `..`, and for
    #   any path but `.` under :root, :minimal, :slash_tmp, or :tmpdir.
    # - The other tools. Run: Codex's log lists the ones that it gave the model: exec, wait, one that asks the user, and
    #   one that sleeps; and through exec, exec_command, write_stdin, apply_patch, view_image, a clock, and three that
    #   list and read MCP resources. None searches the web, starts a subagent, or belongs to an app, a plugin, or an MCP
    #   server in the user's settings. Those had four on, two of which run as processes, and no such process was seen.
    #   By hand: gpt-5.6-luna, asked for its tools, named the same kinds. Without --no-subagents, gpt-6-luna started a
    #   subagent, which was also refused writing and reading outside cwd. view_image showed an image in cwd and was
    #   refused one outside it.
    # - The environment of commands. By hand, without the shell_environment_policy, a command got all of codex's own
    #   environment, a made-up token included. Run and full run: it got HOME, PATH, and the like, and what Codex adds,
    #   such as its CODEX_* variables, but not the token.
    # - The user's shell startup files. By default, Codex runs the user's login shell once as a run starts, outside the
    #   sandbox and in cwd, and saves what its startup files set up for commands to load (core/src/shell_snapshot.rs).
    #   Run, with files that each left a line outside cwd: .zshenv, .zprofile, .zshrc, and .zlogin all ran, and the
    #   sandbox kept commands from what was saved, so neither a made-up token nor a change to PATH that .zshrc exported
    #   reached them. Full run: none of the four ran. Commands then start in a login shell in the sandbox, which can't
    #   read the startup files in the home directory. Sandbox: zsh says nothing of it; bash, when there is a
    #   .bash_profile, prints one more line, `Operation not permitted`, with each command, and runs it.
    # - The project's instruction files. As a session starts, Codex loads the AGENTS.md files from the repository's root
    #   down to cwd, and reads them in the sandbox of the run. Tried through this adapter with a model that doesn't
    #   exist, which shows whether a session starts. Without project_doc_max_bytes=0, none did when one of the files
    #   couldn't be read: one at the root with cwd below it, one in cwd that was a link to a file outside it, and one
    #   that the user denied, by its path or with a pattern. Codex exited 1, with `failed to load AGENTS.md
    #   instructions` on stderr. With it, each of these sessions started, and Codex's log of it held the user's own
    #   ~/.codex/AGENTS.md and none of the project's. Full run: an opinion with the first two of these files got its
    #   answer, with the text of neither in Codex's log. In a review, the model found the AGENTS.md at the repository's
    #   root with rg, read it with cat, and held the change to it.
    # - Settings in cwd, in a directory that the user's settings trust. By hand: without --ignore-user-config, a
    #   .codex/config.toml there that named a model that doesn't exist failed the run, and stderr told of one of the
    #   user's MCP servers starting. With it, the run went through, stderr said that the settings of the untrusted
    #   project were off, and it told of no server.
    # - What works in the sandbox: cat, sed, ls, /usr/bin/python3, and the rg that Codex brings. git exits 128, since it
    #   can't write xcrun's cache or read ~/.gitconfig, which is why the brief says that it fails. ps may not run,
    #   osascript can't start, and defaults can't read the preferences in the home directory.
    # - A version that lacks one of the options: 0.180.0 exited 2 for an option that it doesn't know, and 1 for
    #   --disable with a feature that it doesn't know, and started no run. No older version was tried. If they do the
    #   same, one from before 0.180.0 fails on --web-search instead of running without it.
    #
    # Documentation only:
    # - --ignore-rules keeps the user's and the project's files of rules on commands from loading, and --disable hooks
    #   turns hooks off, those of the project included.
    # - --ignore-user-config leaves out $CODEX_HOME/config.toml, and with it all that the user sets up there. The login
    #   still comes from CODEX_HOME.
    # - --no-read-memories keeps saved memories out of a run. Memories are off by default: tried with an empty
    #   CODEX_HOME, `codex features list` showed the feature off. --disable memories is there in case that changes.
    # - --no-subagents came with 0.179.0, and --web-search, --effort, and --no-read-memories with 0.180.0.
    #
    # Source code only:
    # - A rule that allows a command lets it run outside the sandbox (core/src/exec_policy.rs), but not under a profile
    #   that denies reading somewhere, as this one always does (core/src/tools/sandboxing.rs). --ignore-rules comes on
    #   top.
    # - The sandbox refuses what its policy doesn't name, and neither file of that policy names the keychain, the
    #   clipboard, or events to other apps: sandboxing/src/seatbelt_base_policy.sbpl, and
    #   sandboxing/src/seatbelt_read_only_platform_defaults.sbpl, which opens some more system services, such as those
    #   for logs, audio, and power management. One command each for the keychain and the clipboard settled nothing.
    # - A command of the model's runs in a session of its own or on a terminal that Codex opens for it
    #   (utils/pty/src/pipe.rs and utils/pty/src/pty.rs), so /dev/tty shouldn't lead it to a terminal of the user's. The
    #   profile denies /dev/tty all the same.
    # - With project_doc_max_bytes=0, Codex doesn't look for the project's instruction files, which are AGENTS.override.md
    #   besides AGENTS.md (core/src/agents_md.rs).
    # - On macOS, a pattern that denies becomes a regular expression that reaches any depth
    #   (sandboxing/src/seatbelt.rs), so the adapter leaves the user's glob_scan_max_depth out.
    #
    # Known limits:
    # - Commands can read the system files that Codex opens for them. Tried in the sandbox: /etc/shells and /etc/hosts
    #   could be read, and /usr/bin, /Library/Preferences, and /Applications listed, while /Users, /Users/Shared,
    #   /Volumes, /opt/homebrew/bin, /usr/local/bin, /Library/Application Support, $TMPDIR, and /private/var/root
    #   couldn't be listed. The files of the system log in /private/var/db/diagnostics could be read too, from an
    #   administrator's account, the only kind that macOS lets in there. They are binary, but hold names of apps and
    #   some paths of files as plain text. `log` itself refuses to run in a sandbox. By the source code, there are more,
    #   such as /usr/lib, /usr/share, the rest of /private/var/db, /bin, and /sbin. The log of a run shows one more
    #   place that Codex opens, a directory of its own in ~/.codex/tmp, with a lock file and links to its program. Of
    #   the user's denials, only a pattern closes such a place: by the source code (sandboxing/src/seatbelt.rs), a path
    #   is cut out of what the profile grants, and Codex opens these places by other rules, while a pattern becomes a
    #   rule that refuses. Tried in the sandbox: with /etc/shells, /private/etc/shells, /Library/Preferences, or
    #   /private/var/db/diagnostics denied, the files there could still be read; with /etc/shell[s], /etc/**,
    #   /Library/Preferences/SystemConfiguration/**, or /private/var/db/diagnostics/** denied, what the pattern covers
    #   couldn't. A pattern that is too wide gets in the way of commands: with /Library/Preferences/** denied,
    #   /usr/bin/python3 exited 69, and with /private/var/db/** denied, commands gave the time in UTC. Revisit when
    #   someone counts on a path here, and with a new version of Codex, which may open other places, as this one does
    #   with the temporary directories and the terminals.
    # - A command that opens a terminal of its own fails, since the denial of the user's terminals covers a new one too.
    #   Tried in the sandbox with `script`. Revisit when reading files takes such a command.
    # - The tools for MCP resources can't be turned off. A run that called one was reported as not held to reading.
    #   Revisit when Codex has an option for them.
    # - The check in `read` comes after the run, so it undoes nothing, and it goes by the items that Codex reports. A
    #   look at the clock from within exec wasn't one: the output had only the exec. Codex may come to report calls in
    #   events of another kind, which the check would miss, and another model may give its tools other names, and a run
    #   that only read then fails the check. Revisit when that happens, or when the release notes tell of new events.
    # - Settings that --ignore-user-config doesn't leave out, by the source code (config/src/loader/mod.rs) and not
    #   tried: those in /etc/codex/config.toml, those that a company hands out from the cloud, an administrator's
    #   requirements.toml, and the older managed settings, in /etc/codex/managed_config.toml or from device management.
    #   They may bring in MCP servers, whose calls the check in `read` reports. The older managed ones come after the
    #   command line's, so they may win over this profile and over the approval policy. Whether a denial in any of them
    #   holds in a run is unknown, and a default_permissions of the user's that names a profile in one of them stops the
    #   run. Revisit when someone has Codex review on a machine that has such settings.
    # - Denials that a run doesn't keep: those in the user's files of rules on commands, which aren't loaded; those in a
    #   $CODEX_HOME/<name>.config.toml, which counts only with -p; and those that the user's profile has under
    #   :workspace_roots for roots other than cwd. Revisit when someone relies on one.
    # - A pattern covers what Codex says. Tried in the sandbox: one whose last step is *, ?, or [...], such as
    #   ~/clients/*, keeps a directory that it matches from being listed, but not the files in it from being read, so a
    #   cwd or a listed file in such a directory is readable. In the user's own sessions, it covers no more. One that
    #   ends with /** covers every file below, and when that takes in cwd, the run can read nothing there. Revisit when
    #   that surprises someone.
    # - A denial of a directory above cwd stops the run, also when the user's profile opens cwd again, since the adapter
    #   doesn't work out what Codex would make of the two. So does a denial in a form that `is_clear` refuses. Revisit
    #   when someone's settings have such an entry, or when the release notes tell of new special places.
    # - A path with *, ?, [, or ] in it: `grantable` refuses it. Codex would take `"<path>" = {"." = "read"}`, tried in
    #   the sandbox, but such an entry may meet one of the user's on the same key, and one TOML table can't hold both.
    #   Revisit when someone's cwd or rule files are at such a path.
    # - A listed file behind a link that is in a place that commands can't read. Tried in the sandbox: it can't be read
    #   by the link's path, granted or not, only by its real one, and the brief gives the path as the configuration has
    #   it. Revisit when someone keeps rule files that way.
    # - A cwd with {, }, a backslash, or a double quote in its path, together with a pattern that the user denies under
    #   :workspace_roots or :project_roots. Tried in the sandbox: nothing in cwd could be read. With a double quote,
    #   every command exited 65 before it started; with the others, commands started and were refused the files. The
    #   rest of cwd could be read when the pattern was under ~ or an absolute path, and when what was denied under
    #   :workspace_roots was no pattern. Revisit when someone's cwd is at such a path.
    # - A brief of more than 1,048,576 characters. Tried: codex exited 1 without starting the turn, and stderr named
    #   that limit, so the error that the run ends with does too. Revisit when someone's diff is that long.
    # - The project's instruction files count in a run only when the model reads them, as the brief tells it to. It did
    #   in the review that was tried. Revisit when a review misses a rule that is in one of them.
    # - What the user's own settings hold doesn't count: a model, an effort, a provider, or a way to log in. Someone who
    #   needs one of them to reach a model can't have Codex review. Revisit when someone does.
    # - Codex reads the user's ~/.codex/AGENTS.md also with --ignore-user-config. Tried: in two runs, the model followed
    #   it to files that it names, was refused them, and went on. Revisit when that costs someone a review.
    # - When Codex moves a run to another model, the output says so only in an item that starts with `model rerouted:`,
    #   by the source code (exec/src/event_processor_with_jsonl_output.rs); none was seen. The adapter doesn't read it,
    #   so the Run names the model that it was given. Revisit when the output names the model.
    # - A command that is running when a run is stopped at a time limit goes on until it ends by itself, still in its
    #   sandbox: run_command kills codex alone. Tried with `sleep 120`: 3 seconds after the stop, codex and its helpers
    #   were gone, and the sleep wasn't. Revisit when such a command is in someone's way.
    # - A run that is stopped at a time limit. What npm installs as `codex` is a launcher. By its source (bin/codex.js
    #   in @openai/codex 0.180.0), codex takes its place only when Node has process.execve, which came with 22.15.0 and
    #   23.11.0. With an older Node, codex is a child of it, and killing the launcher leaves codex to finish its turn
    #   unseen, on the user's account. Revisit when someone has Codex review with such a Node.
    # - -c is deprecated in codex's --help, but a permission profile goes in no other way. When Codex drops it, a run
    #   should fail at its start. Revisit then.
    # - The sandbox on Linux and Windows is another one and wasn't tried, so run_read_only refuses. Revisit when someone
    #   can try it there. The user's `credentials`, which only the Linux sandbox uses, and glob_scan_max_depth count
    #   then too.
    # - When the caller is a Codex session whose permission profile denies reading some place, Codex keeps this
    #   command in a sandbox even once the user approves it, by the source code (core/src/tools/sandboxing.rs), and
    #   the Codex that this adapter starts can't set up its own sandbox inside that one. Tried on 0.180.0 with
    #   `codex sandbox` and such a profile: none of the run's commands started, and the run still exited 0 with an
    #   answer from the brief alone, which said that it couldn't read the files. Revisit when someone has Codex
    #   review Codex's work under such a profile.
    #
    # Output, tried on 0.180.0: one JSON event per line. thread.started gives the thread_id; item.started and
    # item.completed report the messages and calls; and turn.completed ends the turn, with a usage of input_tokens,
    # cached_input_tokens, cache_write_input_tokens, output_tokens, and reasoning_output_tokens. By the source code, the
    # input includes what was read from the cache, and each turn.completed counts its own turn alone. A turn that failed
    # printed an error and a turn.failed event, both with the message, and codex exited 1 with nothing on stderr. By the
    # source code, a turn may go on after an error event. No event names the model, the duration, the effort, or the
    # tools. Codex keeps a log of each run in ~/.codex/sessions, whose turn_context line has the model, the effort, the
    # approval policy, and the profile in force.

    # The items in a run's output that count as reading: what the model says, thinks, and plans, warnings, and commands,
    # which run in the sandbox. An item of any other type counts as more than reading, also one that wissel doesn't know.
    reading_items = ("agent_message", "reasoning", "command_execution", "todo_list", "error")
    # The tools that count as reading in a `tool_call` item: the layer that commands go through, the tool that waits for
    # a command, and the one that looks at an image.
    reading_tools = ("exec", "wait", "view_image")

    def run_read_only(self, prompt, cwd, model, timeout, idle_timeout, readable=(), effort=None, *, report):
        if sys.platform != "darwin":
            raise AgentError(f"{self.name} can review only on macOS in this version: its read-only run relies on Codex's"
                             " sandbox, which wissel has tried only there")
        filesystem = self.filesystem(cwd, readable)
        command = [
            self.command, "exec", "--json",
            # The user's settings may widen the sandbox, start MCP servers, and trust cwd, whose own settings would then
            # count too. The user's rules on commands may let one run outside the sandbox.
            "--ignore-user-config", "--ignore-rules",
            # cwd need not be in a git repository.
            "--skip-git-repo-check",
            "--no-subagents", "--web-search", "disabled", "--no-read-memories",
            "--disable", "hooks", "--disable", "apps", "--disable", "plugins", "--disable", "goals",
            "--disable", "image_generation",
            # Off by default. The user may have turned them off too, but in settings that this run doesn't load.
            "--disable", "memories",
            # On by default: as a run starts, Codex would run the user's login shell in cwd, outside the sandbox, to save
            # what its startup files set up. The sandbox keeps commands from what it saves.
            "--disable", "shell_snapshot",
            # Nobody can approve anything in this run: what is refused comes back to the model as an error.
            "-c", 'approval_policy="never"',
            # Commands get HOME, PATH, and the like from the environment, and none of the secrets that may be in it.
            "-c", 'shell_environment_policy.inherit="core"',
            # Codex would load the project's AGENTS.md files itself, from the repository's root down to cwd, and wouldn't
            # start the run when the sandbox kept it from one of them. The brief tells the model to read them instead.
            "-c", "project_doc_max_bytes=0",
            # The profile that the sandbox goes by. codex exec has no option for one, so it goes in as configuration.
            "-c", 'default_permissions="wissel"',
            "-c", f"permissions.wissel.filesystem={toml(filesystem)}",
            "-c", "permissions.wissel.network={enabled=false}",
            *(("-m", model) if model else ()),
            *(("--effort", effort) if effort else ()),
            # The prompt goes in on stdin, since a large one wouldn't fit on a command line.
            "-",
        ]
        # Codex has no time limit of its own, so the process is killed when either of these passes.
        start, unfinished = time.monotonic(), ""
        try:
            returncode, stdout, stderr = run_command(self.name, command, prompt, cwd, timeout, idle_timeout, report)
        except TimedOut as error:
            # Read all the same: a run that did more than read is reported as such, however it ended.
            returncode, stdout, stderr, unfinished = None, error.stdout, error.stderr, str(error)
        return self.read(returncode, stdout, stderr, model, time.monotonic() - start, unfinished)

    def filesystem(self, cwd, readable):
        """Return the `filesystem` table of the permission profile of a run in `cwd`: what the run's commands may read,
        and what they may not even though something wider allows it.

        They may read `cwd`, the files in `readable`, and what commands need to run, less what the user's own Codex
        settings deny. Raises AgentError for a path that it can't let Codex read, and for settings that can't be used,
        that deny `cwd`, or that deny something in a way that wissel can't carry over.
        """
        directory, *files = (self.grantable(path) for path in (cwd, *readable))
        settings_file = self.settings_path(cwd)
        denied = []
        for denial in self.users_denials(settings_file):
            if denial.key == ":minimal":
                raise self.unusable(settings_file, f"{denial} denies what commands need to run")
            if not denial.is_clear():
                raise self.unusable(settings_file, f"wissel can't carry {denial} into a read-only run")
            keys, place = denial.target(directory)
            try:
                # normpath, because Codex drops a `..` together with the name before it, also when that is a link.
                place = os.stat(os.path.normpath(place)) if place else None
            except (FileNotFoundError, NotADirectoryError):
                # Nothing is there, so neither the directory nor a listed file is in it.
                place = None
            except (OSError, ValueError) as error:
                raise self.unusable(settings_file, f"can't check what {denial} denies: {error}") from None
            # Of two entries, neither one a pattern, Codex goes by the more specific one, so a `read` inside a place
            # that the user denies would open it again.
            if place and inside(directory, place):
                raise self.unusable(settings_file, f"{denial} denies the directory that this run is in")
            files = [file for file in files if not (place and inside(file, place))]
            denied.append(keys)

        table = {
            ":minimal": "read",
            # Codex lets commands read and write these unless a profile says otherwise: its temporary directories, and
            # the terminals that the user has open. For the terminals, only a pattern does that, not a path.
            "/private/tmp": "deny", "/private/var/tmp": "deny", "/dev/tty*": "deny",
            **dict.fromkeys((directory, *files), "read"),
        }
        # Last, so that no entry of wissel's own can take the place of one of the user's.
        for key, *below in denied:
            if below:
                table.setdefault(key, {})[below[0]] = "deny"
            else:
                table[key] = "deny"
        return table

    def grantable(self, path):
        """Return the real path of `path`, as an entry that lets Codex read it needs it.

        Raises AgentError when it would be a pattern, which Codex takes only in an entry that denies.
        """
        real = os.path.realpath(path)
        if is_pattern(real):
            raise AgentError(f"can't give {self.name} {real} to read: in this version, wissel doesn't grant Codex a path"
                             " that has *, ?, [, or ] in it")
        return real

    @staticmethod
    def settings_path(cwd):
        """The user's own Codex settings file, where a codex that is started in `cwd` looks for it."""
        # Codex takes a relative CODEX_HOME from the directory that it is started in.
        return os.path.join(cwd, os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"), "config.toml")

    def unusable(self, settings_file, problem):
        """The error for a problem in the user's own Codex settings, which are in `settings_file`."""
        return AgentError(f"can't use {self.name}'s settings at {settings_file}: {problem}")

    def users_denials(self, path):
        """Return the entries that deny access in the permission profile that the user's settings at `path` make the
        default, and in the user's own profiles that it extends; none when there is no such file or profile.

        An entry counts also where a later profile opens the same place again. Codex would let the later one win, so a
        run may be kept from more than the user's own sessions are, but never from less.

        Raises AgentError when the file is there but can't be read or used, since running without its denials would let
        the run read what the user denied.
        """
        try:
            with open(path, "rb") as f:
                settings = tomllib.load(f)
        except FileNotFoundError:
            # No file means no denials, unless a symbolic link on the way to it leads to something that is gone, as into
            # a folder that isn't mounted: then the file can't be read.
            if not broken_link_on(path):
                return []
            raise AgentError(f"can't read {self.name}'s settings at {path}: "
                             "a symbolic link on the way to it leads nowhere") from None
        # ValueError covers text that isn't UTF-8 and text that isn't TOML.
        except (OSError, ValueError) as error:
            raise AgentError(f"can't read {self.name}'s settings at {path}: {error}") from None

        def checked(value, type_, item):
            if not isinstance(value, type_):
                raise self.unusable(path, f"{item} isn't a {'string' if type_ is str else 'table'}")
            return value

        denials, seen = [], set()
        # A name that starts with a colon is one of Codex's own profiles. It stands for a missing name here too.
        item, name = "default_permissions", settings.get("default_permissions", ":")
        while not checked(name, str, item).startswith(":"):
            if name in seen:
                raise self.unusable(path, f"the profile {toml(name)} extends itself, directly or through others")
            seen.add(name)
            profiles = checked(settings.get("permissions", {}), dict, "permissions")
            if name not in profiles:
                raise self.unusable(path, f"{item} names the profile {toml(name)}, which isn't in the file")
            item = f"permissions.{toml(name)}"
            profile = checked(profiles[name], dict, item)
            table = checked(profile.get("filesystem", {}), dict, f"{item}.filesystem")
            for key, value in table.items():
                if key == "glob_scan_max_depth":
                    # Not a place: it limits how deep Codex looks for what a pattern matches.
                    continue
                for below, access in value.items() if isinstance(value, dict) else ((None, value),):
                    if access in ("deny", "none"):
                        denials.append(CodexDenial(key, below, access))
                    elif access not in ("read", "write"):
                        entry = ".".join(toml(part) for part in (key, below) if part is not None)
                        raise self.unusable(path, f'{item}.filesystem.{entry} isn\'t "read", "write", "deny", or "none"')
            item, name = f"{item}.extends", profile.get("extends", ":")
        return denials

    def read(self, returncode, stdout, stderr, model, seconds, unfinished):
        """Turn one run's JSON events into a Run. They don't say which model ran or for how long, so `model` is the one
        that the run was given, if any, and `seconds` how long the command took.

        `unfinished` says why the command was stopped before it ended, as at its time limit, or is empty.
        """
        run_id, response, finished, failure, turns, beyond = "", "", False, None, [], set()
        for event in events(stdout):
            kind = event.get("type")
            if kind == "thread.started":
                run_id = text(event.get("thread_id")).strip()
            elif kind in ("item.started", "item.updated", "item.completed"):
                item = event["item"] if isinstance(event.get("item"), dict) else {}
                if call := self.beyond_reading(item):
                    beyond.add(call)
                if kind == "item.completed" and item.get("type") == "agent_message":
                    # The last one is the answer; the ones before it say what the model is about to do.
                    response = text(item.get("text"))
            elif kind == "turn.completed":
                finished = True
                turns.append(event.get("usage"))
            elif kind == "turn.failed":
                finished = False
                failure = text(event["error"].get("message")) if isinstance(event.get("error"), dict) else ""
            elif kind == "error":
                # The turn may still go on after this one.
                failure = text(event.get("message"))

        problem = ""
        if beyond:
            # Checked after the run, so this can't stop what the run already did. It comes before everything else, so
            # that such a run is reported as one, and not rerun, however it ended.
            problem = (f"the read-only boundary of {self.name}'s run didn't hold: the run made calls that wissel doesn't"
                       f" count as reading: {', '.join(sorted(beyond))}")
        elif unfinished:
            raise AgentError(unfinished + said(stderr))
        elif not finished and failure is None:
            exited = f" and exited with {returncode}" if returncode else ""
            raise AgentError(f"{self.name} printed no turn.completed event{exited}{said(stderr)}")
        elif not finished or returncode:
            problem = (f"{self.name} ended the run with an error" + (f" (exited with {returncode})" if returncode else "")
                       + (f": {failure}" if failure else "") + said(stderr))
            if not finished:
                raise AgentError(problem)
        elif not response.strip():
            problem = f"{self.name} returned an empty response{said(stderr)}"
        return Run(
            agent=self.name,
            run_id=run_id,
            model=model or "",
            response=response,
            problem=problem,
            seconds=seconds,
            usage=self.usage(turns),
            read_only_held=not beyond,
        )

    def beyond_reading(self, item):
        """The call that an item of the output reports, by its type and tool, or "" when it counts as reading."""
        kind, tool = text(item.get("type")), text(item.get("tool"))
        if kind in self.reading_items or (kind == "tool_call" and tool in self.reading_tools):
            return ""
        if kind in ("tool_call", "collab_tool_call"):
            return f"{kind} {tool}"
        if kind == "mcp_tool_call":
            return f"{kind} {text(item.get('server'))}.{tool}"
        return kind or "unknown"

    @staticmethod
    def usage(turns):
        """The token counts of a run's turns added up; empty when there is no turn, or when one doesn't report them all."""
        total = {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}
        for turn in turns:
            reported = turn if isinstance(turn, dict) else {}
            counts = [reported.get(key) for key in ("input_tokens", "cached_input_tokens", "output_tokens",
                                                    "reasoning_output_tokens")]
            if not all(type(count) is int and count >= 0 for count in counts) or counts[1] > counts[0]:
                return {}
            # Codex counts what was read from the cache as part of the input.
            counts[0] -= counts[1]
            total = {key: total[key] + count for key, count in zip(total, counts)}
        return total if turns else {}


AGENTS = {agent.name: agent for agent in (Antigravity(), ClaudeCode(), Codex())}


def total_tokens(run):
    return run.usage["input_tokens"] + run.usage["cached_input_tokens"] + run.usage["output_tokens"]


def require_usage(run):
    if not (run.usage and run.seconds is not None and run.run_id):
        raise AgentError(f"{run.agent} reported no usage, duration, or run ID for this run")


def describe(run):
    """One line on what the run used; raises AgentError for a run that didn't report it."""
    require_usage(run)
    usage = run.usage
    return (
        f"Run {run.run_id}: {run.seconds / 60:.1f} min, {total_tokens(run):,} tokens"
        f" (input {usage['input_tokens']:,}, cached input {usage['cached_input_tokens']:,},"
        f" output {usage['output_tokens']:,}, reasoning {usage['reasoning_tokens']:,})."
    )
