"""Read wissel's configuration file, check it strictly, and work out which agent reviews whose work.

The callers pass in the supported agents' names, each with the effort levels that its adapter sets,
which come from the adapters, so that this module never lists them itself.
"""

import os
import tomllib
from dataclasses import dataclass

ROLE_KEYS = ("reviewers",)
# What an agent runs with: in its table for regular changes and opinions, and in a tier's table.
RUN_KEYS = ("model", "effort")
# The tiers that may have a table of their own under an agent's table. Each name is a value of
# review.py's --tier, which a test checks.
TIER_TABLES = ("high-risk",)
AGENT_KEYS = (*RUN_KEYS, *TIER_TABLES)
RULE_KEYS = ("reviewer", "implementer")
REPLY_KEYS = ("language", "show")
# The commands take the language from Config and never default it themselves.
DEFAULT_REPLY_LANGUAGE = "English"
HANDOFF_KEYS = ("directory",)
TABLES = ("roles", "agents", "rules", "reply", "handoff")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    path: str  # the file this configuration was read from
    reviewers: tuple  # the agents that may review, in the order the file lists them
    # Agent name to the keys of RUN_KEYS that its table sets, and under a tier's name, those that the tier's
    # table sets; only for the agents that the file has a table for.
    agents: dict
    reviewer_rules: tuple  # absolute paths of the files that say how to review; empty for the skill's own rules
    implementer_rules: tuple  # absolute paths of the files with the rules a change must follow
    # The language of a review's body and of an opinion, the same for every reviewer, as the file names it.
    reply_language: str

    def reviewer_for(self, agent):
        """Return the agent that reviews this one's work: the first one listed that isn't it, or itself when
        it is the only one listed."""
        return next((name for name in self.reviewers if name != agent), agent)

    def model_and_effort(self, agent, tier):
        """Return the model and the effort that the file gives `agent` for a change of `tier`, each None when
        it gives none.

        A tier with a table of its own takes each key from that table, and one that the table leaves out
        from the agent's table; any other tier takes both from the agent's table.
        """
        table = self.agents.get(agent, {})
        own = table.get(tier, {}) if tier in TIER_TABLES else {}
        return tuple(own.get(key, table.get(key)) for key in RUN_KEYS)


def default_path():
    return os.path.join(_base_directory("XDG_CONFIG_HOME", ".config"), "wissel", "config.toml")


def _base_directory(variable, fallback):
    value = os.environ.get(variable, "")
    # The XDG Base Directory specification says to ignore a relative path. Taking it would
    # resolve against the current directory and could read a file inside a repository.
    if os.path.isabs(value):
        return value
    return os.path.join(os.path.expanduser("~"), fallback)


def load(path, efforts):
    """Read and check the configuration at `path`, or at the default location when `path` is None.

    `efforts` maps each supported agent's name to the effort levels that its adapter sets, which are
    none for an agent that wissel sets no effort for. Raises ConfigError, naming the file and the item
    at fault, for anything it can't use.
    """
    path = path or default_path()
    supported = sorted(efforts)
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        raise ConfigError(_missing_file_message(path, supported)) from None
    except OSError as error:
        raise ConfigError(f"{path}: can't read the file: {error.strerror}") from None
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        raise ConfigError(f"{path}: not UTF-8 text") from None
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{path}: not valid TOML: {error}") from None
    return _parse(_Checker(path, efforts), data)


def _missing_file_message(path, supported):
    example = ", ".join(f'"{name}"' for name in supported)
    return (f"{path}: no configuration file. Create it with at least:\n\n[roles]\nreviewers = [{example}]\n\n"
            "The list names the agents that may review, in order: the first one that didn't make the change"
            f" reviews it. Supported agents: {', '.join(supported)}.")


def _parse(check, data):
    expected = "expected tables: " + ", ".join(f"[{name}]" for name in TABLES)
    for key, value in data.items():
        if key not in TABLES:
            if isinstance(value, dict):
                check.fail(f"[{key}]", f"unknown table; {expected}")
            check.fail(key, f"unknown key; {expected}")
        check.table(f"[{key}]", value)

    if "roles" not in data:
        check.fail("[roles]", "missing; it lists the agents that may review")
    roles = data["roles"]
    check.keys("[roles]", roles, ROLE_KEYS)
    if "reviewers" not in roles:
        check.fail("[roles] reviewers", "missing")
    reviewers = roles["reviewers"]
    if not isinstance(reviewers, list):
        check.fail("[roles] reviewers", "must be a list of agents")
    if not reviewers:
        check.fail("[roles] reviewers", "must list at least one agent")
    for name in reviewers:
        check.agent("[roles] reviewers", name)
        if reviewers.count(name) > 1:
            check.fail("[roles] reviewers", f"{name!r} is listed more than once")

    agents = {}
    for name, table in data.get("agents", {}).items():
        item = f"[agents.{name}]"
        check.agent(item, name)
        check.table(item, table)
        check.keys(item, table, AGENT_KEYS)
        agents[name] = check.run_keys(item, name, table)
        for tier in TIER_TABLES:
            if tier in table:
                tier_item = f"[agents.{name}.{tier}]"
                check.table(tier_item, table[tier])
                check.keys(tier_item, table[tier], RUN_KEYS)
                agents[name][tier] = check.run_keys(tier_item, name, table[tier])

    rules = data.get("rules", {})
    check.keys("[rules]", rules, RULE_KEYS)
    reviewer_rules, implementer_rules = (check.paths(f"[rules] {key}", rules[key]) if key in rules else ()
                                         for key in RULE_KEYS)

    # The value goes into the briefs as it is: the model reads it, so wissel keeps no list of languages.
    reply = data.get("reply", {})
    check.keys("[reply]", reply, REPLY_KEYS)
    reply_language = (check.string("[reply] language", reply["language"]) if "language" in reply
                      else DEFAULT_REPLY_LANGUAGE)
    # Whether the user sees the reviewer's replies as written is up to the agent that runs the commands, which
    # reads this key itself, so the commands only check it and keep no value or default for it.
    # Known limit: a command given --config checks that file, while the agent reads the key from the default
    # location. Revisit if the skill ever has the agent pass --config.
    if "show" in reply and not isinstance(reply["show"], bool):
        check.fail("[reply] show", "must be true or false")

    # The wissel-handoff skill reads this table itself, and the commands have no use for its value: they only
    # check it, as strictly as the other tables. The directory need not exist, since the skill creates it.
    # Known limit: like the paths in [rules], a bare "~" passes here, while the skill takes only paths that
    # start with ~/ and uses /tmp for it. Revisit if a user ever writes it.
    handoff = data.get("handoff", {})
    check.keys("[handoff]", handoff, HANDOFF_KEYS)
    if "directory" in handoff:
        check.path("[handoff] directory", handoff["directory"])

    return Config(check.file, tuple(reviewers), agents, reviewer_rules, implementer_rules, reply_language)


class _Checker:
    """Raises ConfigError for an item of one file, naming the file, the item, and the problem."""

    def __init__(self, file, efforts):
        self.file = file
        self.efforts = efforts
        self.supported = sorted(efforts)

    def fail(self, item, problem):
        raise ConfigError(f"{self.file}: {item}: {problem}")

    def table(self, item, value):
        if not isinstance(value, dict):
            self.fail(item, "must be a table")

    def keys(self, item, table, known):
        for key in table:
            if key not in known:
                self.fail(f"{item} {key}", f"unknown key; expected: {', '.join(known)}")

    def string(self, item, value):
        if not isinstance(value, str):
            self.fail(item, "must be a string")
        # Known limit: a value of only spaces, such as a model, passes here, though the command line
        # rejects one; the agent then fails on it. Revisit if that ever happens in practice.
        if not value:
            self.fail(item, "must not be empty")
        return value

    def agent(self, item, value):
        name = self.string(item, value)
        if name not in self.supported:
            self.fail(item, f"{name!r} has no adapter; use one of: {', '.join(self.supported)}")
        return name

    def run_keys(self, item, agent, table):
        """Return the model and the effort that `table`, a table of `agent`'s, sets, leaving out a key it doesn't."""
        found = {}
        if "model" in table:
            found["model"] = self.string(f"{item} model", table["model"])
        if "effort" in table:
            found["effort"] = self.effort(f"{item} effort", agent, table["effort"])
        return found

    def effort(self, item, agent, value):
        levels = self.efforts[agent]
        if not levels:
            self.fail(item, f"wissel sets no effort for {agent}; leave the key out and choose a model instead")
        level = self.string(item, value)
        if level not in levels:
            self.fail(item, f"{level!r} isn't an effort that wissel sets for {agent}; use one of: {', '.join(levels)}")
        return level

    def paths(self, item, value):
        """Return the list's paths as `path` returns each; refuse an empty list."""
        if not isinstance(value, list):
            self.fail(item, "must be a list of paths")
        if not value:
            # An empty list could mean either "none" or "the default", so the file has to say which.
            self.fail(item, "is empty; list at least one file, or leave the key out")
        return tuple(self.path(item, entry) for entry in value)

    def path(self, item, value):
        """Return the path with a leading ~ expanded to the home directory; refuse a relative one."""
        path = self.string(item, value)
        if path == "~" or path.startswith("~/"):
            path = os.path.expanduser(path)
        if not os.path.isabs(path):
            self.fail(item, f"{value!r} is relative; write an absolute path or one that starts with ~/")
        return path
