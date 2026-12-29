"""Ask a configured reviewer for its opinion in a run that may only read, and report what the run used.

Prints `# Opinion` and `From: <agent>, <model>`, which ends with `, effort <level>` when the command
set an effort for the agent, then the answer; it gives no verdict. Exits 1 when the run produced no
usable answer. It runs in any directory, a git repository or not.
"""

import argparse
import os
import sys

# Sessions in other repositories run this script, and they must not write into the skill's directory.
sys.dont_write_bytecode = True

# Before anything else from this directory, which may need a newer Python than the one running.
import python_version  # noqa: E402

python_version.check("opinion")

import agents  # noqa: E402
import cli  # noqa: E402
import config  # noqa: E402

BRIEF = """\
An agent in another session asks for your opinion on the question below, because its user wants a second opinion.

For this run:

{read_only}
- This run is in {directory}. Read whatever you need there to answer.

Reply in {language} with your judgment and the reasons for it, what you would check to confirm it, and where you aren't sure. Mark what you inferred rather than read as an inference. Don't hold back a judgment to stay neutral: the user weighs both opinions and decides.

The question:

{question}"""


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog="The question comes on standard input, shaped as references/opinion.md in this skill says.")
    cli.add_common_arguments(parser)
    args = parser.parse_args(argv)
    question = cli.read_stdin(parser, "question")

    directory = os.path.abspath(args.directory)
    try:
        # An opinion has no tier, so it runs with what the configuration gives the agent for regular changes.
        settings, agent, model, effort = cli.reviewer(parser, args, "regular")
        if not os.path.isdir(directory):
            cli.fail("opinion", f"no directory at {directory}")
        brief = BRIEF.format(read_only=cli.read_only_rules(agent, "the directory this run is in", ()),
                             directory=directory, language=settings.reply_language, question=question.strip())
        cli.announce_start("opinion", agent, args)
        run = agent.run_read_only(brief, directory, model, args.timeout, args.idle_timeout, (), effort=effort,
                                  report=cli.status_reporter("opinion", agent))
    except (config.ConfigError, agents.AgentError) as error:
        cli.fail("opinion", str(error))

    if not run.read_only_held:
        # The run may have done more than read, so nothing it wrote is shown, and a rerun would do the same.
        cli.report_usage("opinion", run)
        cli.fail("opinion", cli.not_held(run, "opinion"))
    problem = run.problem or ("" if run.response.strip() else f"{agent.name} returned an empty response")
    if problem:
        cli.report_usage("opinion", run)
        cli.fail("opinion", problem)
    print("# Opinion")
    print(f"From: {cli.answered_by(agent, run, effort)}")
    print()
    print(run.response.strip())
    print()
    cli.report_usage("opinion", run)


if __name__ == "__main__":
    main()
