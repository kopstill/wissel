"""What the review and opinion commands share: their common options, reading the text on standard
input, picking the reviewer, the rules of a read-only run, and reporting what a run used.

Callers import this after their Python version check, since config needs Python 3.11.
"""

import argparse
import math
import sys

import agents
import config

# The same for every agent that has tools of its own for reading files, whatever its adapter can enforce; agents.py
# lists what each one does.
READ_ONLY = """\
- Only read files. Don't run shell commands, not even `cat` or `git`, and don't edit, create, or delete anything: this run blocks both. Don't search the web, open URLs, or call MCP tools, and don't start subagents, workflows, or scheduled tasks either; this run needs none of them. Where your instructions tell you to read files with a shell command, read them with your file-reading tool.
- {outside}"""
# For an agent that has to run commands to read files, as its adapter's `reads_with_commands` says. Only the first rule
# differs. Its sentence on instruction files is there because the one adapter of this kind, Codex's, keeps them from
# loading; an adapter of this kind that lets them load needs the rule without that sentence.
READ_ONLY_WITH_COMMANDS = """\
- Only read files. This run gives you no file-reading tool, so read them with shell commands, such as `cat`, `sed -n`, `rg`, and `ls`, and run a command only to read. It doesn't load the project's instruction files, such as `AGENTS.md`, for you either: read the ones that apply yourself. Don't edit, create, or delete anything, and don't run a build, a test, an installer, or any other command that writes or reaches the network: the sandbox that your commands run in blocks both, so such a command fails. `git` fails in it too. Don't search the web, open URLs, or call MCP tools, and don't start subagents, workflows, or scheduled tasks either; this run needs none of them.
- {outside}"""


def not_blank(value):
    """An argument that must hold text, so that an unset shell variable fails instead of falling back to a default."""
    if not value.strip():
        raise argparse.ArgumentTypeError("the value is empty")
    return value


def positive_seconds(value):
    seconds = float(value)
    if not (math.isfinite(seconds) and seconds > 0):
        raise argparse.ArgumentTypeError("the time limit must be a positive number of seconds")
    return seconds


def add_common_arguments(parser):
    parser.add_argument("--author", required=True, choices=sorted(agents.AGENTS),
                        help="the agent running this command, which made the change or asks the question;"
                             " the configuration's list of reviewers decides which agent answers")
    parser.add_argument("-C", dest="directory", default=".", type=not_blank,
                        help="the directory to run in; for a review, any directory inside the repository, or outside"
                             " one, the directory that the reviewer runs in")
    from_configuration = ("the one that the configuration gives the reviewer for the change's tier, or for regular"
                          " changes in an opinion")
    parser.add_argument("--model", type=not_blank,
                        help=f"the reviewer's model for this run only; defaults to {from_configuration}, and else to"
                             " its adapter's default model, or where the adapter has none, to the one that the reviewer"
                             " picks itself")
    parser.add_argument("--effort",
                        help="the reviewer's effort for this run only, one of those that wissel sets for the reviewer;"
                             f" defaults to {from_configuration}, and else to none, which leaves it to the reviewer:"
                             " its own settings decide, or its default where wissel runs it without them")
    parser.add_argument("--timeout", type=positive_seconds, default=3600,
                        help="seconds the reviewer may take in all; %(default)s unless given")
    parser.add_argument("--idle-timeout", type=positive_seconds, default=1800,
                        help="seconds the reviewer may go without printing anything before it is stopped;"
                             " %(default)s unless given")
    parser.add_argument("--config", type=not_blank, help="the configuration file to read instead of the one in its default place")


def read_stdin(parser, what):
    """Return the text on standard input, which is how a caller passes `what`: the focus or the question.

    A command line can't carry such text safely, since a shell cuts it at a quote and runs what is between
    backticks. Without UTF-8 text there, this ends the command with 2, like the other mistakes in how it was
    called, and a terminal isn't waited on.
    """
    how = f"give the {what} on standard input, for example with a here-document"
    if sys.stdin is None:
        # Python leaves it unset when the caller started the command with the descriptor closed.
        parser.error(f"standard input is closed; {how}")
    if sys.stdin.isatty():
        parser.error(f"standard input is a terminal; {how}")
    try:
        # Bytes, decoded here, so that the locale doesn't decide the encoding.
        text = sys.stdin.buffer.read().decode("utf-8")
    except UnicodeDecodeError:
        parser.error(f"standard input is not UTF-8 text; {how}")
    if not text.strip():
        parser.error(f"standard input is empty; {how}")
    return text


def reviewer(parser, args, tier):
    """Read the configuration; return it, the adapter of the agent that reviews the author's work or answers
    its question, and the model and the effort to run it with for a change of `tier`.

    That agent is the author itself when the configuration lists no other. The model is None when nothing names
    one and the adapter has no default, and the effort is None when nothing sets one: the agent then decides.
    Raises config.ConfigError for a configuration it can't use, and ends the command through `parser`, with 2, for
    an --effort that wissel doesn't set for that agent.
    """
    settings = config.load(args.config, {name: agent.efforts for name, agent in agents.AGENTS.items()})
    agent = agents.AGENTS[settings.reviewer_for(args.author)]
    if args.effort is not None and args.effort not in agent.efforts:
        if agent.efforts:
            parser.error(f"--effort: {args.effort!r} isn't an effort that wissel sets for {agent.name}, the reviewer"
                         f" here; use one of: {', '.join(agent.efforts)}")
        parser.error(f"--effort: wissel sets no effort for {agent.name}, the reviewer here; choose a model with"
                     " --model instead")
    model, effort = settings.model_and_effort(agent.name, tier)
    return settings, agent, args.model or model or agent.default_model, args.effort or effort


def answered_by(agent, run, effort):
    """Who answered, as the header's Reviewer or From line gives it: the agent, the model that the run gives, which
    is the one that the command set for an agent that reports none, and the effort that the command set, if any."""
    who = f"{agent.name}, {run.model or 'model not reported'}"
    return f"{who}, effort {effort}" if effort else who


def read_only_rules(agent, place, readable):
    """The brief's rules for a run of `agent`, an adapter, that may only read, in `place`, and outside it the files
    in `readable`."""
    if readable:
        outside = (f"Outside {place}, this run may read these files: {', '.join(readable)}. Read no other file"
                   f" outside {place}: nobody can approve that in this run.")
    else:
        outside = f"Read no files outside {place}: nobody can approve that in this run."
    return (READ_ONLY_WITH_COMMANDS if agent.reads_with_commands else READ_ONLY).format(outside=outside)


def not_held(run, command):
    """The reason to give for a run whose read-only boundary didn't hold: its answer is unused, and no rerun."""
    return f"{run.problem}. Don't rerun this {command}: tell the user, since the run may have done more than read."


def tell(command, message):
    # What was printed so far comes first, also when both streams go to one file.
    sys.stdout.flush()
    print(f"{command}: {message}", file=sys.stderr, flush=True)


def announce_start(command, agent, args):
    """Say on standard error which agent the command starts, and when the command stops it."""
    tell(command, f"starting {agent.name}, which is stopped after {args.idle_timeout:g} seconds without output"
                  f" or after {args.timeout:g} seconds in all")


def status_reporter(command, agent):
    """Return the function that a run of `agent` calls every minute, as agents.run_command says, to say on
    standard error how the run is going."""
    def report(seconds, quiet):
        if quiet is None:
            tell(command, f"{agent.name} has run for {duration(seconds)} and has printed nothing yet")
        else:
            tell(command, f"{agent.name} has run for {duration(seconds)}; its last output came {duration(quiet)} ago")
    return report


def duration(seconds):
    """A status line's way of giving a duration: whole seconds under a minute, else whole minutes, rounded down."""
    return f"{int(seconds)} s" if seconds < 60 else f"{int(seconds // 60)} min"


def fail(command, message):
    tell(command, message)
    sys.exit(1)


def report_usage(command, run):
    """Print one line on what the run used; a run that didn't report it only gets a warning."""
    try:
        print(agents.describe(run))
    except agents.AgentError as error:
        tell(command, f"no usage to report: {error}")
