"""Have a configured reviewer review a change in a run that may only read, and report what the run used.

Prints a header whose fourth line is `Verdict: approve` or `Verdict: needs-attention`,
then the review. Exits 1, without that line, when the run produced no review.
agents.py has one adapter per agent that can be the reviewer.
"""

import argparse
import os
import re
import stat
import subprocess
import sys
from dataclasses import dataclass

# Sessions in other repositories run this script, and they must not write into the skill's directory.
sys.dont_write_bytecode = True

# Before anything else from this directory, which may need a newer Python than the one running.
import python_version  # noqa: E402

python_version.check("review")

import agents  # noqa: E402
import cli  # noqa: E402
import config  # noqa: E402

VERDICT_RE = re.compile(r"Verdict: (approve|needs-attention)")
# The most rounds each tier's review runs before the user decides whether it goes on.
ROUND_LIMITS = {"regular": 2, "high-risk": 5}
# The prefixes are spelled out so that the reviewer gets the same diff whatever the user's git configuration says.
DIFF_OPTIONS = ("--no-ext-diff", "--no-color", "--src-prefix=a/", "--dst-prefix=b/")
# How git starts its message when it looked for a repository from a directory all the way up and found none. A GIT_DIR
# that points nowhere gives a message that differs only after "repository", so the rest of this counts.
NO_REPOSITORY = "fatal: not a git repository (or any"
# The reviewer rules that ship with the skill, for a configuration that lists none.
OWN_RULES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rules", "reviewer.md")

# Only the reviewer's rules and the reply's language come from the configuration. The rest stays whatever the
# rules say: the read-only rules are part of the run's boundary, the command reads the verdict off the reply's
# first line, and the agent that asked for the review finds its parts by the two headings.
BRIEF = """\
This session exists only to review a change that an agent made in another session.

For this run:

{read_only}
- {follows}
- {where}
{named}- When you need something to check the change against, such as a spec or a file that the focus points to, and it is neither in this brief nor readable in this run, say under `## Notes` what you couldn't read, and don't guess at what it says.
- This is round {round} of the review.

Review by the rules inside the `<reviewer-rules>` tags:

<reviewer-rules>
{reviewer_rules}
</reviewer-rules>

Reply in {language}, in this shape, whatever the rules above say about the reply's language or format. Whatever the language, write the verdict line and the two headings exactly as given here:

- The first line is exactly `Verdict: approve` or `Verdict: needs-attention`. Write `needs-attention` only when at least one finding holds the change back under the rules above.
- Then `## Findings`: the problems that hold the change back. Write `None.` when there are none.
- Then `## Notes`: anything else worth saying. Notes don't affect the verdict. Write `None.` when there are none.

Focus, from the agent that made the change:

{focus}

{material}"""

# The brief's line on the files that the caller named, for a round that has any.
NAMED_FILES = """\
- The agent that made the change named these files, and their whole text is at the end of this brief: {paths}. The focus says which of them are under review and which are only there to check the change against; take one that it doesn't mention as under review. The text of a file comes without a diff: for a file under review, the focus says what changed in it, and where it doesn't, take the whole file as new. What the rules below say about the diff or the change holds for the files under review too. In the text, each line starts with its line number and a tab, which aren't part of the file. The text is complete, so don't open these files yourself: some may lie outside what this run can read.
"""


class ReviewError(Exception):
    pass


class GitError(ReviewError):
    """A git command that failed; `said` is what git printed about it."""

    def __init__(self, command, said):
        super().__init__(f"git {command} failed: {said}")
        self.said = said


@dataclass
class Change:
    root: str  # where the reviewer runs: the repository root, or outside a repository the command's directory
    base: str | None  # the commit the diff starts from, the empty tree without commits, None outside a repository
    paths: list  # what the diff is limited to, relative to the root; empty for no limit
    diff: str  # empty when nothing changed since the base, and outside a repository
    files: list  # the files that the caller named, in order: each path as given, and the text with numbered lines


def git(cwd, *args, ok=(0,)):
    try:
        result = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args], cwd=cwd, capture_output=True,
            encoding="utf-8", errors="replace", env={**os.environ, "LC_ALL": "C"},
        )
    except OSError as error:
        raise ReviewError(f"can't run git in {cwd}: {error}") from None
    if result.returncode not in ok:
        raise GitError(args[0], result.stderr.strip() or result.stdout.strip())
    return result.stdout


def repository_root(cwd):
    """Return the root of the git repository that `cwd` is in, or None when git finds none from there up.

    Any other failure of git raises, so that a repository that git finds but can't open doesn't pass for a directory
    without one: the review would then leave out its diff.
    """
    # Known limit: git passes over a damaged `.git` directory, such as one without a HEAD, as if it weren't there. With
    # a file named, the round then runs without the diff, and only its Target line shows that. Revisit if it happens.
    try:
        return git(cwd, "rev-parse", "--show-toplevel").strip()
    except GitError as error:
        if error.said.startswith(NO_REPOSITORY):
            return None
        raise


def diff_new_file(root, path):
    """Return the diff that adds an untracked file, or a symbolic link, which a diff holds as the path it points to."""
    full = os.path.join(root, path)
    if os.path.isdir(full):
        # A link to a directory: git lists no other directory as an untracked file. --no-index would look for a file
        # inside it, so this writes the diff of the link itself, much as git prints it for a link that is tracked.
        # Known limit: a line break in the link's name or in the path it points to garbles this part of the diff, since
        # it isn't quoted or split as git would. Revisit if anything but a reviewer comes to read the diff.
        return (f"diff --git a/{path} b/{path}\nnew file mode 120000\n--- /dev/null\n+++ b/{path}\n@@ -0,0 +1 @@\n"
                f"+{os.readlink(full)}\n\\ No newline at end of file\n")
    # --no-index exits 1 when the two sides differ, which a new file always does.
    added = git(root, "diff", "--no-index", *DIFF_OPTIONS, "--", "/dev/null", path, ok=(0, 1))
    if not added.strip():
        raise ReviewError(f"git printed no diff for the untracked file {path}")
    return added


def read_named_files(root, paths):
    """Return each path that the caller named with the file's numbered text, in order."""
    return [(path, read_named_file(root, path)) for path in paths]


def read_named_file(root, path):
    """Return the text of a file that the caller named, by a path that is absolute or relative to `root`, with its
    lines numbered the way `cat -n` numbers them. Every line then starts with its number, so none can pass for
    another part of the brief.

    Raises ReviewError for a file that can't be used.
    """
    full = os.path.join(root, path)
    try:
        mode = os.stat(full).st_mode
        if stat.S_ISDIR(mode):
            raise ReviewError(f"--file: {path} is a directory; name the files in it one by one")
        if not stat.S_ISREG(mode):
            raise ReviewError(f"--file: {path} is not a regular file")
        # Known limit: a file of any size goes into the brief, as the diff does. What bounds a brief is the context
        # of the reviewer's model, which this command doesn't know, and the reviewer's adapter, which refuses a brief
        # that its agent would cut off. Revisit if a round fails because of the model's context.
        with open(full, "rb") as f:
            text = f.read().decode("utf-8")
    except OSError as error:
        raise ReviewError(f"--file: can't read {path}: {error.strerror}") from None
    except UnicodeDecodeError:
        raise ReviewError(f"--file: {path} is not UTF-8 text") from None
    if not text.strip():
        raise ReviewError(f"--file: {path} is empty")
    lines = text.removesuffix("\n").split("\n")
    return "".join(f"{number:6}\t{line}\n" for number, line in enumerate(lines, 1))


def collect_change(cwd, base, paths, files=()):
    """Diff the working tree against HEAD, or against where the branch left `base`, untracked files included, and
    read the files that the caller named. Outside a git repository, there are only those files.

    Relative paths start from the repository root, or outside a repository from `cwd`.
    """
    root = repository_root(cwd)
    if root is None:
        directory = os.path.abspath(cwd)
        if base or paths:
            raise ReviewError(f"--base and --path work only in a git repository, and {directory} isn't in one")
        if not files:
            raise ReviewError(f"nothing to review: {directory} isn't in a git repository, so there is no diff; name each"
                              " file to review with --file")
        return Change(directory, None, [], "", read_named_files(directory, files))
    named = read_named_files(root, files)
    if base:
        commit = git(root, "merge-base", base, "HEAD").strip()
    else:
        commit = git(root, "rev-parse", "--quiet", "--verify", "HEAD", ok=(0, 1)).strip()
    if not commit:
        # No commit yet: start from the empty tree, so that every file counts as new.
        commit = git(root, "hash-object", "-t", "tree", "/dev/null").strip()
    diff = git(root, "diff", *DIFF_OPTIONS, commit, "--", *paths)
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths)
    for path in filter(None, untracked.split("\0")):
        if path.endswith("/"):
            # A repository nested in the working tree; its files aren't this repository's change.
            continue
        diff += diff_new_file(root, path)
    if not diff.strip() and not named:
        raise ReviewError(f"nothing to review: no changes since {commit[:12]} in {root}; to review a file that the diff"
                          " doesn't carry, name it with --file")
    return Change(root, commit, list(paths), diff, named)


def describe_run(change):
    """The brief's line on where the reviewer runs, what the diff covers or why there is none, and what to read."""
    if change.base is None:
        return (f"This run is in {change.root}, which isn't in a git repository, so this review has no diff. Read"
                " whatever in that directory you need for context.")
    repository = f"The repository is at {change.root}, with its files as the change leaves them."
    paths = ", ".join(change.paths)
    if not change.diff:
        scope = f" in these paths: {paths}" if paths else ""
        return (f"{repository} This review has no diff: the working tree holds no changes since commit"
                f" {change.base}{scope}. Read whatever in the repository you need for context.")
    scope = (f" It covers only these paths: {paths}. Other changes in the repository aren't under review."
             if paths else "")
    return (f"{repository} The diff below runs from commit {change.base} to the working tree, untracked files"
            f" included.{scope} Read the changed files, and whatever else in the repository you need for context.")


def build_brief(reviewer, focus, change, round_, reviewer_rules, implementer_rules, language):
    """Return the brief of one round: `reviewer` is the adapter of the agent that gets it, `reviewer_rules` is their
    text, `implementer_rules` the paths of the files, and `language` the one the review's body is written in."""
    place = "the directory this run is in" if change.base is None else "the repository"
    named = NAMED_FILES.format(paths=", ".join(path for path, _ in change.files)) if change.files else ""
    # Each part ends with a line break of its own, so joining them leaves one empty line in between.
    material = [f"Diff under review:\n\n{change.diff}"] if change.diff else []
    if change.files:
        material += ["Files given in full:\n", *(f"File: {path}\n\n{text}" for path, text in change.files)]
    if implementer_rules:
        follows = (f"The change must follow the rules in these files: {', '.join(implementer_rules)}. Read them, and"
                   " review the change against them.")
    else:
        follows = (f"The change must follow the project's own instructions and conventions, which you'll find in {place}."
                   " Review the change against them.")
    return BRIEF.format(read_only=cli.read_only_rules(reviewer, place, implementer_rules), follows=follows,
                        where=describe_run(change), named=named, round=round_, reviewer_rules=reviewer_rules,
                        language=language, focus=focus.strip(), material="\n".join(material))


def describe_target(change):
    """What the round reviewed, as the header's Target line gives it."""
    paths = ", ".join(change.paths)
    if change.base is None:
        what = "not a git repository"
    elif change.diff:
        what = f"{change.base[:12]} to the working tree" + (f", only {paths}" if paths else "")
    else:
        what = f"no changes since {change.base[:12]}" + (f" in {paths}" if paths else "")
    target = f"{os.path.basename(change.root)}, {what}"
    return target + (f"; in full: {', '.join(path for path, _ in change.files)}" if change.files else "")


def check_implementer_rules(settings):
    """Raise ReviewError unless every file of the implementer's rules in the configuration can be read."""
    for path in settings.implementer_rules:
        try:
            with open(path, "rb"):
                pass
        except OSError as error:
            raise ReviewError(f"{settings.path}: [rules] implementer: can't read {path}: {error.strerror}") from None


def read_reviewer_rules(settings):
    """Return the reviewer's rules: the text of the files that the configuration lists for it, in order, or of
    the skill's own when it lists none.

    Raises ReviewError for a file that can't be read or isn't UTF-8 text.
    """
    listed = settings.reviewer_rules
    where = f"{settings.path}: [rules] reviewer" if listed else "the reviewer rules that ship with the skill"
    # Known limit: a listed file that is empty passes. When every listed file is empty, the brief holds no
    # reviewer rules, and the reviewer decides for itself what holds a change back. Revisit if that ever
    # happens in practice.
    texts = []
    for path in listed or (OWN_RULES,):
        try:
            with open(path, encoding="utf-8") as f:
                texts.append(f.read().strip())
        except OSError as error:
            raise ReviewError(f"{where}: can't read {path}: {error.strerror}") from None
        except UnicodeDecodeError:
            raise ReviewError(f"{where}: {path} is not UTF-8 text") from None
    return "\n\n".join(texts)


def read_verdict(response):
    """Return the verdict and the review under it; raise ReviewError if the response isn't a verdict and a review."""
    first, _, rest = response.strip().partition("\n")
    match = VERDICT_RE.fullmatch(first.strip().strip("*`").strip())
    if not match:
        raise ReviewError("no verdict on the first line of the reviewer's response")
    if not rest.strip():
        raise ReviewError("no review under the verdict in the reviewer's response")
    return match.group(1), rest.strip()


def positive_round(value):
    try:
        number = int(value)
    except ValueError:
        number = 0
    if number < 1:
        raise argparse.ArgumentTypeError(f"the round must be a whole number from 1, not {value!r}")
    return number


def fail(message):
    cli.fail("review", message)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog="The focus text comes on standard input, shaped as references/review.md in this skill says.")
    cli.add_common_arguments(parser)
    parser.add_argument("--base", type=cli.not_blank, help="review from where the branch left this ref, instead of from HEAD")
    parser.add_argument("--path", action="append", default=[], type=cli.not_blank,
                        help="limit the diff to this path, relative to the repository root; repeatable")
    parser.add_argument("--file", action="append", default=[], type=cli.not_blank,
                        help="give the reviewer the whole text of this file, after the diff: one under review that the"
                             " diff doesn't carry, or one to check the change against that the reviewer can't read;"
                             " an absolute path, or one relative to the repository root, or outside a repository to"
                             " the directory that the command runs in; repeatable. Outside a repository, there is no"
                             " diff, and a review needs at least one")
    parser.add_argument("--tier", required=True, choices=sorted(ROUND_LIMITS),
                        help="the tier whose way of reviewing this review follows; it sets the limit of rounds, and"
                             " without --change-tier, it also picks the reviewer's model and effort")
    parser.add_argument("--change-tier", choices=sorted(ROUND_LIMITS),
                        help="the change's own tier, which picks the reviewer's model and effort in place of --tier;"
                             " pass it only when the project's rules give the change a stricter review than its tier")
    parser.add_argument("--round", required=True, type=positive_round, help="the review round, 1 for the first")
    parser.add_argument("--extended", action="store_true",
                        help="the user agreed to go on past the tier's limit; the limit is then no longer checked")
    args = parser.parse_args(argv)
    limit = ROUND_LIMITS[args.tier]
    if args.round > limit and not args.extended:
        # A usage error, like the other mistakes on the command line, so the command exits with 2.
        parser.error(f"round {args.round} is past the {args.tier} tier's limit of {limit} rounds: ask the user"
                     " whether the review goes on, and only if they agree, run it again with --extended")
    focus = cli.read_stdin(parser, "focus")

    try:
        settings, reviewer, model, effort = cli.reviewer(parser, args, args.change_tier or args.tier)
        check_implementer_rules(settings)
        reviewer_rules = read_reviewer_rules(settings)
        change = collect_change(args.directory, args.base, args.path, args.file)
        brief = build_brief(reviewer, focus, change, args.round, reviewer_rules, settings.implementer_rules,
                            settings.reply_language)
        cli.announce_start("review", reviewer, args)
        run = reviewer.run_read_only(brief, change.root, model, args.timeout, args.idle_timeout,
                                     settings.implementer_rules, effort=effort,
                                     report=cli.status_reporter("review", reviewer))
    except (config.ConfigError, ReviewError, agents.AgentError) as error:
        fail(str(error))

    if not run.read_only_held:
        # The run may have done more than read, so nothing it wrote is shown, and a rerun would do the same.
        cli.report_usage("review", run)
        fail(cli.not_held(run, "review"))
    problem = run.problem
    if not problem:
        try:
            verdict, review = read_verdict(run.response)
        except ReviewError as error:
            problem = str(error)
    if problem:
        if run.response.strip():
            # Quoted, so that no line of it can pass for the header's verdict.
            print("The reviewer's response, which is not a review:")
            print("\n".join("> " + line for line in run.response.strip().splitlines()))
        cli.report_usage("review", run)
        fail(problem)
    print("# Review")
    print(f"Reviewer: {cli.answered_by(reviewer, run, effort)}")
    print(f"Target: {describe_target(change)}")
    print(f"Verdict: {verdict}")
    print()
    print(review)
    print()
    cli.report_usage("review", run)


if __name__ == "__main__":
    main()
