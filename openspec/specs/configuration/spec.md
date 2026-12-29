# configuration Specification

## Purpose

One global configuration file says which agents may review and in what order, how each agent runs, which rule files the reviewer and implementer roles have, which language the reviewer replies in, whether the user sees its replies as written, and which directory handoff files go in. Switching to another main agent then needs no change to the configuration, and changing the reviewer, the rules, the reply language, or the handoff directory means changing only this one place.

## Requirements

### Requirement: One global configuration file

The configuration SHALL be one TOML file at `$XDG_CONFIG_HOME/wissel/config.toml` when `XDG_CONFIG_HOME` is set to an absolute path, and at `~/.config/wissel/config.toml` otherwise, which includes a value that is empty or a relative path. The command SHALL accept an option that names another configuration file. This version SHALL NOT read configuration files inside projects.

#### Scenario: Default location

- **WHEN** `XDG_CONFIG_HOME` is unset, and no option names a file
- **THEN** the command reads `~/.config/wissel/config.toml`

#### Scenario: File named with an option

- **WHEN** the caller names another configuration file with the option
- **THEN** the command reads only that file

#### Scenario: Relative `XDG_CONFIG_HOME`

- **WHEN** `XDG_CONFIG_HOME` is `relative`, and no option names a file
- **THEN** the command reads `~/.config/wissel/config.toml`, and no file under the directory that it runs in

### Requirement: Explicit configuration errors

The command SHALL run no agent, exit 1, and name the file, the item, and the problem in these cases: the configuration file doesn't exist or isn't valid TOML; a table or key is unknown; a value has the wrong type; a path doesn't meet the requirements; `reviewers` is missing or empty, or has an unsupported agent or a repeated value; a list set in `[rules]` is empty; or `effort` is set for an agent whose adapter takes none, or to a level that it doesn't accept. It SHALL NOT use a default instead.

#### Scenario: Configuration file doesn't exist

- **WHEN** the configuration file doesn't exist
- **THEN** the command reports an error that gives the path where it looked and a minimal example configuration

#### Scenario: Unsupported value for a role

- **WHEN** an item in `reviewers` is an agent that has no adapter
- **THEN** the command reports an error that lists the supported names

#### Scenario: Effort that isn't a level the adapter accepts

- **WHEN** the configuration sets `effort = "xhig"` in `[agents.claude]` or `[agents.claude.high-risk]`
- **THEN** the command reports an error that names this value and lists the levels that the adapter of `claude` accepts

#### Scenario: Effort for an agent whose adapter takes none

- **WHEN** the configuration sets `effort` in `[agents.agy]` or `[agents.agy.high-risk]`
- **THEN** the command reports an error that says that wissel sets no effort for `agy`, and to leave the key out and choose a model instead

### Requirement: Unknown tables and keys

When the configuration has an unknown table or key, the error SHALL list the names that are now accepted in that place.

#### Scenario: Misspelled key

- **WHEN** the configuration has `reviewrs` in place of `reviewers`
- **THEN** the command reports an error that names `reviewrs` as an unknown key and lists the keys that `[roles]` accepts

#### Scenario: Keys and tables from before publication

- **WHEN** the configuration still has `implementer` in `[roles]`, a `[review]` table, or a `[ledger]` table, which only versions from before the repository was published read
- **THEN** the command reports an error that names this key or table as unknown and lists the names that are now accepted in that place

### Requirement: List of reviewers

The configuration SHALL list the agents that may review, in order, under the `reviewers` key in the `[roles]` table. This key SHALL be required. Its value SHALL be a list with at least one item, each item SHALL be a name that the agents spec supports, and the same name SHALL NOT appear twice. The `[roles]` table SHALL NOT have any other key: the configuration doesn't say which agent orchestrates and implements.

#### Scenario: List for two agents that review each other

- **WHEN** the configuration sets `reviewers = ["agy", "claude"]`
- **THEN** the configuration is valid

#### Scenario: Only one agent listed

- **WHEN** the configuration sets `reviewers = ["claude"]`
- **THEN** the configuration is valid

#### Scenario: Repeated value in the list

- **WHEN** the configuration sets `reviewers = ["agy", "agy"]`
- **THEN** the command exits 1, says that `agy` is listed more than once, and runs no agent

#### Scenario: Empty list

- **WHEN** the configuration sets `reviewers = []`
- **THEN** the command exits 1, says that the list must have at least one agent, and runs no agent

### Requirement: Resolving the reviewer

The reviewer for a given agent SHALL be the first agent in `reviewers` that isn't the given one. When the list holds only the given agent, the reviewer SHALL be that agent itself. The agent that answers a request for an opinion SHALL be chosen by the same rule, where the given agent is the one that asks.

#### Scenario: Given agent is first on the list

- **WHEN** `reviewers` is `["agy", "claude"]`, and the given agent is `agy`
- **THEN** the reviewer is `claude`

#### Scenario: Given agent isn't first on the list

- **WHEN** `reviewers` is `["agy", "claude"]`, and the given agent is `claude`
- **THEN** the reviewer is `agy`

#### Scenario: Given agent isn't on the list

- **WHEN** `reviewers` is `["agy"]`, and the given agent is `claude`
- **THEN** the reviewer is `agy`

#### Scenario: List holds only the given agent

- **WHEN** `reviewers` is `["claude"]`, and the given agent is `claude`
- **THEN** the reviewer is `claude` itself

### Requirement: Model for each agent

The configuration SHALL support a `model` key in the `[agents.<name>]` table that sets the model that this agent normally uses, that is, the one for regular reviews and for opinions. `<name>` SHALL be a name that the agents spec supports. When the key is left out, the agent SHALL use the default model that its adapter sets. For the model that a high-risk review uses, see "Pair for the high-risk tier".

#### Scenario: No model set

- **WHEN** the configuration sets no `model` for an agent
- **THEN** this agent uses the default model that its adapter sets

#### Scenario: Model set

- **WHEN** the configuration sets `model` in `[agents.agy]`
- **THEN** `agy` uses this model for regular reviews and for opinions, and also for high-risk reviews when the configuration sets no other model for the high-risk tier

### Requirement: Rule files for the roles

The configuration SHALL support a `[rules]` table with two optional keys, `reviewer` and `implementer`. The value of each is a list of file paths, and a key that is set SHALL list at least one. The files under `reviewer` say how to review, and the files under `implementer` hold the rules that a change must follow; for how each is used, see the review and workflow specs. The `[rules]` table SHALL NOT have any other key.

#### Scenario: Neither key set

- **WHEN** the configuration has no `[rules]` table
- **THEN** the configuration is valid, and a review uses the reviewer rules that ship with the skill and goes by the project's own instructions

#### Scenario: Empty list

- **WHEN** the configuration sets `reviewer = []`
- **THEN** the command reports an error that says to list at least one file, or leave the key out

#### Scenario: Another role

- **WHEN** the configuration sets `orchestrator` in `[rules]`
- **THEN** the command reports an error that names `orchestrator` as an unknown key

### Requirement: Paths of rule files

A path in the `[rules]` table SHALL be absolute or start with `~/`, and the leading `~` SHALL expand to the user's home directory. Any other path SHALL count as relative, which includes `~` alone and a path into another user's home directory, such as `~other/rules.md`.

#### Scenario: Path that starts with a tilde

- **WHEN** the configuration lists a path that starts with `~/` under `implementer`
- **THEN** the path expands to an absolute path in the home directory, which is passed to the review to use

#### Scenario: Relative path

- **WHEN** the configuration has a relative path under `reviewer` or `implementer`
- **THEN** the command reports an error that says to write an absolute path or one that starts with `~/` here

#### Scenario: Other paths that start with a tilde

- **WHEN** the configuration lists `~other/rules.md` or `~` alone under `implementer`
- **THEN** the command reports the same error as for a relative path

### Requirement: Rule files must exist

When a file listed in `[rules]` doesn't exist or can't be read, the review command SHALL exit 1 before it runs the reviewer, and name the file. The opinion command doesn't use these files, and SHALL NOT fail because they don't exist.

#### Scenario: Implementer's rule file moved away

- **WHEN** a file that the configuration lists under `implementer` no longer exists
- **THEN** the review command doesn't run the reviewer, exits 1, and names this file

#### Scenario: Reviewer's rule file can't be read

- **WHEN** a file that the configuration lists under `reviewer` can't be read
- **THEN** the review command doesn't run the reviewer, exits 1, and names this file

#### Scenario: Rule file doesn't exist when asking for an opinion

- **WHEN** a rule file that the configuration lists no longer exists, and the caller runs the opinion command
- **THEN** the command runs as usual

### Requirement: Effort for each agent

The configuration SHALL support an `effort` key in the `[agents.<name>]` table that sets the effort that this agent normally uses, that is, the one for regular reviews and for opinions. Only an agent whose adapter takes an effort, as the agents spec has it, can have this key, and the value SHALL be one of the levels that its adapter accepts.

#### Scenario: Effort set

- **WHEN** the configuration sets `effort = "high"` in `[agents.claude]`
- **THEN** `claude` runs at `high` for regular reviews and for opinions

### Requirement: Effort left out

When the configuration sets no `effort` for an agent, the command SHALL NOT set an effort for this agent, and the agent itself decides the effort of the run; see "Runs use the given effort" in the agents spec.

#### Scenario: No effort set

- **WHEN** the configuration sets no `effort` for `claude`
- **THEN** the command sets no effort for `claude`, and the run uses the user's own Claude Code settings

#### Scenario: No effort set for Codex CLI

- **WHEN** the configuration sets no `effort` for `codex`
- **THEN** the command sets no effort for `codex`, the run uses Codex's default level for the model, and an effort in the user's own Codex settings has no effect

### Requirement: Table for the high-risk tier

The configuration SHALL support `model` and `effort` keys in the `[agents.<name>.high-risk]` table that set the pair that this agent uses for the high-risk tier. The two keys have the same requirements as in `[agents.<name>]`, and this table SHALL NOT have any other key.

#### Scenario: Agent whose adapter takes no effort

- **WHEN** the configuration sets only `model` in `[agents.agy.high-risk]`
- **THEN** the configuration is valid, and `agy` uses this model for the high-risk tier

#### Scenario: Unknown key in the high-risk table

- **WHEN** the configuration sets `rounds` in `[agents.claude.high-risk]`
- **THEN** the command reports an error that names `rounds` as an unknown key and lists the keys that this table accepts, `model` and `effort`

### Requirement: Pair for the high-risk tier

A choice for the high-risk tier SHALL first use the keys that `[agents.<name>.high-risk]` sets, and SHALL take each key that it leaves out from `[agents.<name>]`. When that table leaves the key out too, the model SHALL be the adapter's default model, and the effort SHALL stay unset. Any other tier SHALL use only what `[agents.<name>]` sets. For which tier each run chooses by, see the review and opinion specs.

#### Scenario: Both keys set

- **WHEN** the configuration sets `model = "opus"` and `effort = "high"` in `[agents.claude]`, and `model = "fable"` and `effort = "xhigh"` in `[agents.claude.high-risk]`
- **THEN** the choice for the high-risk tier is `fable` and `xhigh`, and the choice for the regular tier is `opus` and `high`

#### Scenario: Only the model set for the high-risk tier

- **WHEN** the configuration sets `effort = "high"` in `[agents.claude]`, and only `model = "fable"` in `[agents.claude.high-risk]`
- **THEN** the choice for the high-risk tier is `fable` and `high`

#### Scenario: No table for the high-risk tier

- **WHEN** the configuration has only `[agents.claude]`, and no `[agents.claude.high-risk]`
- **THEN** the choice for the high-risk tier and the choice for the regular tier are the same pair

#### Scenario: Model set only in the high-risk table

- **WHEN** the configuration sets `model = "fable"` in `[agents.claude.high-risk]`, and neither `model` nor `effort` in `[agents.claude]`
- **THEN** the choice for the high-risk tier is `fable`, with no effort set
- **AND** the choice for the regular tier is the adapter's default model, with no effort set

### Requirement: Handoff directory

The configuration SHALL accept the `[handoff]` table and its `directory` key. The value is the directory where handoff files go, and SHALL be an absolute path or start with `~/`. The table and the key can both be left out, and the `[handoff]` table SHALL NOT have any other key. The review and opinion commands SHALL check this table as "Explicit configuration errors" and "Unknown tables and keys" say, SHALL NOT use its value for anything else, and SHALL NOT require the directory to exist already.

#### Scenario: Handoff directory set in the configuration

- **WHEN** the configuration sets `directory = "~/handoffs"` in `[handoff]`, and this directory doesn't exist
- **THEN** the review and opinion commands run as usual

#### Scenario: Directory written as a relative path

- **WHEN** the configuration sets `directory = "handoffs"` in `[handoff]`
- **THEN** the command reports an error that says that this item must be an absolute path or start with `~/`, and runs no agent

#### Scenario: Unknown key in `[handoff]`

- **WHEN** the configuration sets `dir` in `[handoff]`
- **THEN** the command reports an error that names `dir` as an unknown key and lists the keys that `[handoff]` accepts

#### Scenario: Empty `[handoff]` table

- **WHEN** the configuration has a `[handoff]` table with nothing in it
- **THEN** the command runs as usual

#### Scenario: `handoff` isn't a table

- **WHEN** the configuration sets `handoff = "/tmp"`
- **THEN** the command reports an error that says that `handoff` must be a table

#### Scenario: Table left out

- **WHEN** the configuration has no `[handoff]` table
- **THEN** the command runs as usual

### Requirement: Reply language

The configuration SHALL accept the `[reply]` table and its `language` key. The value is the language that the reviewer writes the body of a review and the answer to a request for an opinion in. It SHALL be a string that isn't empty, and it holds the language's name. Both the table and the key can be left out, and the language SHALL then be English. For how this setting is used, see the review and opinion specs.

#### Scenario: Language set

- **WHEN** the configuration sets `language = "Simplified Chinese"` in `[reply]`
- **THEN** the configuration is valid, and the reply language is `Simplified Chinese`, whichever agent reviews

#### Scenario: Table left out

- **WHEN** the configuration has no `[reply]` table
- **THEN** the configuration is valid, and the reply language is English

#### Scenario: Empty `[reply]` table

- **WHEN** the configuration has a `[reply]` table with nothing in it
- **THEN** the configuration is valid, and the reply language is English

### Requirement: Errors in the reply table

Apart from `language`, and `show` from "Whether the user sees the reviewer's replies as written", the `[reply]` table SHALL NOT have any other key. When `reply` isn't a table, the table has an unknown key, or `language` isn't a string or is empty, the command SHALL do as "Explicit configuration errors" and "Unknown tables and keys" say.

#### Scenario: `language` isn't a string

- **WHEN** the configuration sets `language = ["Chinese"]` in `[reply]`
- **THEN** the command reports an error that says that this item must be a string, and runs no agent

#### Scenario: `language` is empty

- **WHEN** the configuration sets `language = ""` in `[reply]`
- **THEN** the command reports an error that says that this item must not be empty, and runs no agent

#### Scenario: Unknown key in `[reply]`

- **WHEN** the configuration sets `lang` in `[reply]`
- **THEN** the command reports an error that names `lang` as an unknown key and lists the keys that `[reply]` accepts

#### Scenario: `reply` isn't a table

- **WHEN** the configuration sets `reply = "Chinese"`
- **THEN** the command reports an error that says that `reply` must be a table

### Requirement: One reply language for every reviewer

The reply language SHALL be the same for every reviewer, and the configuration SHALL NOT support setting it separately for each agent.

#### Scenario: Attempt to set the language for one agent

- **WHEN** the configuration sets `language` in `[agents.claude]`
- **THEN** the command reports an error that names `language` as an unknown key and lists the keys that this table accepts

### Requirement: Whether the user sees the reviewer's replies as written

The configuration SHALL accept the `show` key in the `[reply]` table, and its value SHALL be a Boolean. With `true`, the orchestrator shows the user the reviewer's replies as the reviewer wrote them. With `false`, it gives only its own report and its own account of them. The key can be left out, and the value SHALL then be `true`.

#### Scenario: Key left out

- **WHEN** the configuration has no `[reply]` table, or the table has no `show`
- **THEN** the configuration is valid, and the orchestrator goes by `true` and shows the user the reviewer's replies as the reviewer wrote them

#### Scenario: `true` written out

- **WHEN** the configuration sets `show = true` in `[reply]`
- **THEN** the configuration is valid, with the same effect as when this setting is left out

### Requirement: One show setting for all replies

The `show` setting SHALL cover both reviews and opinions. The configuration SHALL NOT support setting it separately for the two, and SHALL NOT support setting it separately for each agent.

#### Scenario: Attempt to set it for one agent

- **WHEN** the configuration sets `show` in `[agents.claude]`
- **THEN** the command reports an error that names `show` as an unknown key and lists the keys that this table accepts

### Requirement: Commands check the show setting

When the value of `show` isn't a Boolean, the command SHALL do as "Explicit configuration errors" says. The review and opinion commands SHALL check this setting, and SHALL NOT change their own output because of it: the orchestrator is what reads it and follows it, as the review and opinion specs say.

#### Scenario: Turned off

- **WHEN** the configuration sets `show = false` in `[reply]`
- **THEN** the configuration is valid, the review and opinion commands run as usual, and their output is the same as when this setting is left out

#### Scenario: `show` isn't a Boolean

- **WHEN** the configuration sets `show = "no"` in `[reply]`
- **THEN** the command reports an error that says that this item must be `true` or `false`, and runs no agent
