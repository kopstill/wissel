# agents Specification

## Purpose

Keep how each agent carries out one read-only run, without its user interface, behind one uniform interface, so that the review and opinion commands don't need to know which agent is on the other side, and adding an agent takes only one more adapter.

## Requirements

### Requirement: Supported agents

This version SHALL support three agents: Antigravity CLI, named `agy`; Claude Code, named `claude`; and Codex CLI, named `codex`. Each agent SHALL have a default model, and when the configuration sets a model, the run SHALL use that one. The default for `codex` SHALL be to name no model and let Codex pick one for the account, because the models that it has depend on the account.

#### Scenario: Default model

- **WHEN** the configuration sets no model for `claude`
- **THEN** the run uses the default model that the Claude Code adapter defines

#### Scenario: Model set in the configuration

- **WHEN** the configuration sets a model for `agy`
- **THEN** the run uses the model from the configuration

#### Scenario: No model named for Codex CLI

- **WHEN** neither the configuration nor the command line sets a model for `codex`
- **THEN** the adapter names no model to `codex`, and the run uses the model that Codex picks for the account

### Requirement: Effort levels of each adapter

Each agent's adapter SHALL state which effort levels it accepts: the adapters for Claude Code and Codex CLI accept `low`, `medium`, `high`, `xhigh`, and `max`; the adapter for Antigravity CLI takes no effort, and its level is part of the model's name.

#### Scenario: Antigravity CLI's level is part of the model's name

- **WHEN** the model name that the configuration sets for `agy` includes a level, for example `gemini-4-neon-xhigh`
- **THEN** the run uses that model, and the adapter doesn't pass `--effort` to `agy`

### Requirement: Uniform read-only run

Every supported agent SHALL be able to carry out a run in the same way: given a brief, the directory to run in, a model, the time limits, and the files outside the directory that it may read, and optionally an effort for an agent whose adapter accepts one, it completes one run without its interface and returns the answer, the run's ID, the model actually used, the duration, and the usage. The brief SHALL go to the agent on standard input.

#### Scenario: Completed run

- **WHEN** a read-only run of a supported agent is started, and the agent answers normally
- **THEN** the caller gets the answer, the run's ID, the model actually used, the duration, and the usage

#### Scenario: Very long brief

- **WHEN** the brief contains a very long diff
- **THEN** the brief goes to the agent on standard input, so the limit on the length of a command line doesn't apply

### Requirement: Model and duration that the agent doesn't report

When the agent's output doesn't report the model, the model that the run returns SHALL be the one that the caller set for the agent, or empty when the caller set none. When the agent's output doesn't report the duration, the duration that the run returns SHALL be how long the command ran, as the adapter measured it.

#### Scenario: Codex CLI's output has no model or duration

- **WHEN** the reviewer is `codex`, the caller set a model for it, and it answers normally
- **THEN** the model that the caller gets is the one that it set, and the duration is the one that the adapter measured

#### Scenario: No model set for Codex CLI

- **WHEN** the reviewer is `codex`, the caller set no model for it, and it answers normally
- **THEN** the model that the caller gets is empty, and the command's output says `model not reported`

### Requirement: Read-only boundary

In a read-only run, the agent SHALL be able to read the files in the run directory and the files outside the directory that the caller lists. It SHALL NOT be able to create, change, or delete files, run shell commands, call MCP tools, or open URLs. An agent that can read files only with commands is the exception: it may run commands, and "Commands run only in the sandbox" and "System locations that the sandbox opens" limit what they can do and which locations outside the directory they can read.

#### Scenario: The agent tries to change a file

- **WHEN** during the run, the agent tries to change a file in the run directory
- **THEN** the action is refused, and the file stays as it was

#### Scenario: The agent tries to run a command

- **WHEN** the reviewer is `claude` or `agy`, and it tries to run a shell command during the run
- **THEN** the action is refused, and the command doesn't run

#### Scenario: Reading a listed file outside the directory

- **WHEN** the caller lists a file outside the directory, and the agent reads it
- **THEN** the agent can read it

### Requirement: Files in the run directory that need an approval by default

The files in the run directory that the agent can read in a read-only run include the ones that it by default reads only after an approval: the adapter SHALL let the run read them without waiting for an approval, except for files that a rule in the user's own settings denies reading or requires an approval for.

#### Scenario: Reading a file in the run directory that needs an approval by default

- **WHEN** the reviewer is `agy`, and it reads a file in the run directory that it by default reads only after an approval, for example `.env`, `.vscode/settings.json`, or a file under `.git`
- **THEN** it can read the file, and the run goes on instead of ending without a usable answer for lack of an approval

### Requirement: Unlisted files outside the directory

In a read-only run, files outside the run directory that the caller didn't list SHALL be unreadable: such a read either is refused or makes the run end without a usable answer. When a symbolic link in the run directory leads outside the directory, the file that it leads to SHALL count as a file outside the directory.

#### Scenario: Reading an unlisted file outside the directory

- **WHEN** the agent tries to read a file that is outside the directory, that the caller didn't list, and that the agent's own settings don't allow either; when the reviewer is `codex`, the file also isn't in the system locations that its sandbox opens
- **THEN** the agent can't read it; the run either goes on or ends without a usable answer

#### Scenario: Reading a file outside the directory through a symbolic link in the run directory

- **WHEN** the agent tries to read a symbolic link in the run directory, or a path that goes through a symbolic link in the directory, and what it actually leads to is a file that is outside the directory, that the caller didn't list, and that the agent's own settings don't allow either; when the reviewer is `codex`, the file also isn't in the system locations that its sandbox opens
- **THEN** the agent can't read it; the run either goes on or ends without a usable answer

### Requirement: Each boundary says what it rests on

Each boundary SHALL be recorded with the adapter and say which of four kinds of evidence it rests on: tried, and on which version; the documentation only; the source code only; or no evidence. A boundary that rests on the source code only SHALL say which version of the source code was read. It SHALL NOT be recorded as tried, and it SHALL NOT be recorded as resting on the documentation. What can't be blocked and what has no evidence SHALL be recorded as known limits.

#### Scenario: Tools of Antigravity CLI that can't be blocked

- **WHEN** the reviewer is `agy`, no permission rule covers its searching the web or starting subagents, and there's no evidence whether starting workflows and scheduled tasks can be blocked
- **THEN** all four are recorded as known limits

#### Scenario: Claude Code reads locations that settings already allow

- **WHEN** the reviewer is `claude`, and the user's own settings or the settings of the repository under review already allow it to read some locations outside the repository
- **THEN** it can still read those locations in the run, which is recorded as a known limit

#### Scenario: Boundary of Codex CLI that rests on the source code only

- **WHEN** the reviewer is `codex`, and a boundary comes from reading the source code of one of its versions, wasn't tried, and isn't in its documentation either
- **THEN** the boundary is recorded as resting on the source code only, with the version named

### Requirement: Read-only instructions in the brief

The brief that the caller gives the agent SHALL contain read-only instructions, whether or not the adapter can block the actions. Agents that have a file-reading tool SHALL all get the same instructions: the instructions SHALL say that the run may only read, and require the agent not to change files, run commands, read files outside the run directory that the brief doesn't list, open URLs, search the web, call MCP tools, or start subagents, workflows, or scheduled tasks.

#### Scenario: The brief lists no files outside the directory

- **WHEN** the caller has no files outside the directory for the agent to read
- **THEN** the brief lists no such files, and still requires the agent not to read files outside the run directory

#### Scenario: Known limit on an action that the agent takes itself

- **WHEN** a known limit is an action that the agent takes itself, for example `agy` searching the web, or an agent reading a file outside the directory that it can read because settings were loosened
- **THEN** the action is among those that the read-only instructions require the agent not to take

#### Scenario: Known limit that the agent doesn't cause itself

- **WHEN** a known limit isn't an action that the agent takes, for example hooks or MCP servers that settings in the directory under review bring in
- **THEN** the brief can't govern it, and it is recorded only with the adapter

#### Scenario: Instructions for an agent that has a file-reading tool

- **WHEN** the reviewer is `claude` or `agy`
- **THEN** both agents get the same instructions, word for word, which require them not to run commands

### Requirement: Instructions for reading with commands

The read-only instructions for an agent that can read files only with commands SHALL differ from the ones for an agent that has a file-reading tool only in the item on how to read files: they SHALL tell the agent to read files with commands, to run commands only to read, and not to run commands that write files or reach the network. When the adapter keeps the agent from loading the project's instruction files automatically, they SHALL also tell the agent to read those files itself.

#### Scenario: Instructions for an agent that can read files only with commands

- **WHEN** the reviewer is `codex`
- **THEN** the instructions tell it that the run gives it no file-reading tool, that it must read with commands, run commands only to read, and not run commands that write files or reach the network; and that the run doesn't load the project's instruction files, for example `AGENTS.md`, automatically, so it must read them itself
- **AND** the other items are the same as the ones that an agent with a file-reading tool gets

### Requirement: Settings in the directory under review can't take the run past its boundary

Project settings in the run directory, for example permission allow rules, hooks, and MCP servers, SHALL NOT let the run change files, run commands, call MCP tools, open URLs, or read more files. Where this can't be ensured for an agent, or there's no evidence for it, it SHALL be recorded as a known limit, as "Each boundary says what it rests on" requires.

#### Scenario: The project under review configures a hook

- **WHEN** the reviewer is `claude`, and the repository under review configures a hook that runs at session start
- **THEN** the hook doesn't run in this run

#### Scenario: The project under review allows running commands

- **WHEN** the reviewer is `claude`, and the settings in the repository under review allow running commands without asking
- **THEN** the run still can't run commands

#### Scenario: Project settings of Antigravity CLI

- **WHEN** the reviewer is `agy`
- **THEN** that the run's deny rules win over allow rules in the project settings is recorded as resting on the documentation only
- **AND** whether project settings bring in hooks or MCP servers, and whether settings widen what the run can read, are recorded as known limits with no evidence

#### Scenario: Project settings of Codex CLI

- **WHEN** the reviewer is `codex`, and the directory under review has a `.codex/config.toml` that loosens the sandbox or adds an MCP server
- **THEN** those settings have no effect in the run

#### Scenario: Directory that the user of Codex CLI trusts

- **WHEN** the reviewer is `codex`, the user's own Codex settings mark the directory under review as trusted, and the directory has a `.codex/config.toml`
- **THEN** those settings have no effect in the run either

#### Scenario: Project-level command rules and hooks of Codex CLI

- **WHEN** the reviewer is `codex`, and the directory under review has Codex files of rules on commands or hooks
- **THEN** that the run doesn't load them is recorded as resting on the documentation only

### Requirement: The tools that a run reports are checked

For an agent that reports the tools available in a run, the adapter SHALL check that list. When the list has a tool that goes beyond reading, or when the run finished and its output has no such list, the adapter SHALL report the run as unusable, with a reason that says that the read-only boundary didn't hold.

#### Scenario: Claude Code has an unexpected tool after an update

- **WHEN** the reviewer is `claude`, and the tool list that the run reports at its start has a tool that isn't expected
- **THEN** the run is reported as unusable, with a reason that says that the read-only boundary didn't hold and names the extra tool
- **AND** the command exits 1, prints no answer, and says not to rerun

#### Scenario: The output has no tool list

- **WHEN** the reviewer is `claude`, and the run finished and gave a result, but its output has no list of the available tools
- **THEN** the run is likewise reported as one whose read-only boundary didn't hold

### Requirement: The calls that a run reports are checked

For an agent that reports no tool list but reports its calls, the adapter SHALL check the calls that the run reported. When there is a call other than the kinds that the adapter counts as reading, the adapter SHALL report the run as unusable, with a reason that says that the read-only boundary didn't hold and names the kind of call.

#### Scenario: Codex CLI made only calls that read

- **WHEN** the reviewer is `codex`, and its output has only messages, reasoning, commands run in the sandbox and calls to the layer that commands go through, plans, warnings, and looking at images
- **THEN** the run is used as usual

#### Scenario: Codex CLI run that was stopped

- **WHEN** the reviewer is `codex`, the run was stopped at a time limit, and the part that it had already printed has a call beyond reading
- **THEN** the run is likewise reported as one whose read-only boundary didn't hold

#### Scenario: Call that Codex CLI didn't report

- **WHEN** a call that `codex` made doesn't appear in its output
- **THEN** the adapter can't check it, which is recorded as a known limit

### Requirement: Separate report when the read-only boundary didn't hold

The caller SHALL NOT use the answer of a run that is reported as one whose read-only boundary didn't hold, and SHALL NOT rerun it. For such a run, the command SHALL exit 1, print no answer, and say on standard error not to rerun.

#### Scenario: Codex CLI made a call beyond reading

- **WHEN** the reviewer is `codex`, and its output has an MCP call, a web search, a file change, the start of a subagent, or a call that the adapter doesn't know
- **THEN** the run is reported as unusable, with a reason that says that the read-only boundary didn't hold and names the call
- **AND** the command exits 1, prints no answer, and says not to rerun

### Requirement: Restrictions apply to this run only

The read-only restrictions SHALL apply to this run only. The adapter SHALL NOT change the user's own settings files.

#### Scenario: After a run

- **WHEN** a read-only run ends
- **THEN** the user's own agent settings files are the same as before the run, and these restrictions don't affect the user's usual sessions

### Requirement: An unusable answer comes with a reason

When a run doesn't end normally, or its answer is empty, the returned result SHALL give the reason why the answer can't be used. The caller SHALL NOT use such an answer as a review or an opinion. When the answer is empty because an action was refused, and the agent's output says what the action was aimed at, the reason SHALL name that target, for example which file it was.

#### Scenario: The run ends with an error status

- **WHEN** the agent reports that the run ended with an error status
- **THEN** the result has the reason why the answer can't be used, and the caller treats the run as failed

#### Scenario: The answer is empty

- **WHEN** the agent reports success, but the answer is empty
- **THEN** the result has the reason why the answer can't be used, along with the actions that were refused in the run

#### Scenario: The output says which file a refused read was aimed at

- **WHEN** the reviewer is `agy`, it tries to read a file that needs an approval, the read is refused, the run ends with an empty answer, and its output says which file the read was aimed at
- **THEN** the reason in the result why the answer can't be used names that file

#### Scenario: The output doesn't say what a refused action was aimed at

- **WHEN** the reviewer is `agy`, it reports success, the answer is empty, and its output has only the name of the refused action
- **THEN** the reason includes only the name of that action

### Requirement: Time limits

A run has two time limits, both given by the caller: the idle time limit and the total time limit. When the agent's process has gone without new output for longer than the idle time limit, or the run as a whole has lasted longer than the total time limit, the adapter SHALL stop waiting, end the agent's process, and report which time limit was reached. A run that has reached neither time limit SHALL NOT be ended for running long. A run that was ended SHALL count as having no answer.

#### Scenario: The agent never returns

- **WHEN** the agent's process keeps printing new output, and hasn't ended once the total time limit has passed
- **THEN** the adapter ends the process and reports that the total time limit was reached

#### Scenario: The agent prints nothing for a long time

- **WHEN** the agent's process has gone without new output for longer than the idle time limit, and the total time limit hasn't been reached
- **THEN** the adapter ends the process and reports that it printed nothing for that long

#### Scenario: The agent runs long but keeps printing

- **WHEN** a run has already lasted longer than the idle time limit, each stretch without new output from the agent's process is shorter than the idle time limit, and the total time limit hasn't been reached
- **THEN** the adapter goes on waiting and doesn't end the process

### Requirement: Usage is reported as it is

The usage of a run SHALL be four token counts: input read fresh, input read from the cache, output, and reasoning, which is part of the output. When the input that the agent reports includes the part read from the cache, the input read fresh SHALL be the difference between the two. When the agent's output lacks any of the four, or a number isn't a non-negative integer, the run SHALL be reported as having no usage, and the usage SHALL NOT be filled in with an estimate.

#### Scenario: The agent reports all four numbers

- **WHEN** the agent's output has all four token counts
- **THEN** the usage in the result is these four numbers

#### Scenario: One number is missing

- **WHEN** the agent's output lacks the reasoning token count
- **THEN** the run is reported as having no usage

#### Scenario: The input that Codex CLI reports includes the part read from the cache

- **WHEN** `codex` reports an input of 156,706, of which 143,783 was read from the cache
- **THEN** in the result, the input read fresh is 12,923, and the input read from the cache is 143,783

#### Scenario: The number read from the cache is larger than the input

- **WHEN** the number that `codex` reports as read from the cache is larger than the number for the input
- **THEN** the run is reported as having no usage

### Requirement: Error when the agent's command is unavailable

When the agent's command-line tool isn't installed, isn't on `PATH`, or exits with an error, the adapter SHALL report an error that says which command it was and what the exit code was, and includes the last lines of the command's own error output.

#### Scenario: Not installed

- **WHEN** the reviewer that the configuration selects is `agy`, and the machine has no `agy` command
- **THEN** the command exits 1 and says that `agy` was not found, and to install it or fix `PATH`

### Requirement: Runs use the given effort

When the adapter gets an effort, it SHALL pass the effort to the agent, in a way that SHALL keep the command's environment variables and the project settings in the run directory from overriding it. When it gets none, the adapter SHALL NOT set an effort for the agent, and the agent decides the run's effort itself. In both cases, the adapter SHALL NOT change the environment variables passed to the agent.

#### Scenario: Claude Code gets an effort

- **WHEN** the reviewer is `claude`, and the run is to use `xhigh`
- **THEN** the adapter sets the effort to `xhigh` in the settings that it passes for the run

#### Scenario: The environment has a variable that would override the effort

- **WHEN** the reviewer is `claude`, the run is to use `low`, and `CLAUDE_CODE_EFFORT_LEVEL` is `high` in the command's environment
- **THEN** the run uses `low`
- **AND** the environment variables passed to `claude` are the same as the command's own

#### Scenario: The settings of the repository under review set an effort

- **WHEN** the reviewer is `claude`, the run is to use `low`, and the settings of the repository under review set `CLAUDE_CODE_EFFORT_LEVEL` to `high`
- **THEN** the run uses `low`

#### Scenario: The user's own settings have a different effort

- **WHEN** the reviewer is `claude`, the user's Claude Code settings give the model `xhigh`, and the run is to use `low`
- **THEN** the run uses `low`

#### Scenario: No effort given

- **WHEN** the reviewer is `claude`, and neither the configuration nor the command line gives an effort
- **THEN** the settings that the adapter passes for the run have no effort, the environment variables are passed to `claude` as they are, and the run uses the user's own settings

#### Scenario: Codex CLI gets an effort

- **WHEN** the reviewer is `codex`, and the run is to use `xhigh`
- **THEN** the adapter passes `xhigh` to `codex` as the run's effort

#### Scenario: Codex CLI gets no effort

- **WHEN** the reviewer is `codex`, and neither the configuration nor the command line gives an effort
- **THEN** the adapter sets no effort for the run, which uses Codex's default level for the model
- **AND** an effort in the user's own Codex settings has no effect in the run, because the run doesn't load those settings

### Requirement: The command checks the effort and names the one that it set

Before it calls the agent, the command SHALL check that the effort is a level that the agent's adapter accepts, rather than leave this to the agent's command line. When the agent's output doesn't report the effort that the run actually used, the effort in the command's output SHALL be the one that the command set.

#### Scenario: An unknown effort isn't left to the agent to judge

- **WHEN** the effort that the configuration or the command line gives `claude` isn't one of the levels that its adapter accepts
- **THEN** the command reports an error before it calls `claude`, and doesn't start it

### Requirement: The user's deny rules still apply in a read-only run

The restrictions that the adapter puts on a read-only run SHALL NOT disable the deny rules in the user's own agent settings: an action that the user denies SHALL still be refused in the run. When the adapter has to read the user's settings file to ensure this, and the file can't be read or used, the adapter SHALL report an error and not start the agent. Sources of rules that the adapter can't take into account SHALL be recorded as known limits, as "Each boundary says what it rests on" requires.

#### Scenario: The user of Antigravity CLI denies reading a file in the run directory

- **WHEN** the reviewer is `agy`, and the user's `agy` settings file has a deny rule against reading a file in the run directory
- **THEN** reading that file is refused in the run, and the run goes on

#### Scenario: The user of Antigravity CLI denies reading a file outside the run directory

- **WHEN** the reviewer is `agy`, and the user's `agy` settings file has a deny rule against reading a file outside the run directory
- **THEN** reading that file is refused in the run, and the run goes on

#### Scenario: The user of Claude Code denies reading a file

- **WHEN** the reviewer is `claude`, and the user's own Claude Code settings have a deny rule against reading a file in the run directory
- **THEN** reading that file is refused in the run, and the run goes on

#### Scenario: The settings file of Antigravity CLI can't be read or used

- **WHEN** the reviewer is `agy`, and the user's `agy` settings file exists, but can't be read, isn't valid JSON, or has the wrong structure, for example deny rules that aren't a list of strings
- **THEN** the adapter reports an error that says which file it is, and doesn't start `agy`; the command exits 1

#### Scenario: The user has no settings file for Antigravity CLI

- **WHEN** the reviewer is `agy`, and the user's `agy` settings file doesn't exist or has no deny rules
- **THEN** the run goes ahead as usual, and its only deny rules are the adapter's own

#### Scenario: Other sources of rules in Antigravity CLI

- **WHEN** the reviewer is `agy`, and the user has other deny rules in the project scope or the shared scope of `agy`
- **THEN** whether those rules still apply in the run is recorded as a known limit with no evidence

#### Scenario: The user of Codex CLI denies access to a file in the run directory

- **WHEN** the reviewer is `codex`, and in the user's Codex settings file, the permission profile that `default_permissions` names denies access to a file in the run directory
- **THEN** reading that file is refused in the run, and the run goes on

#### Scenario: The user of Codex CLI denies access to a kind of file with a pattern

- **WHEN** the reviewer is `codex`, and the user's permission profile denies access to a kind of file with a pattern under the workspace roots, for example `**/*.env`
- **THEN** none of the matching files under the run directory can be read in the run, and other files can be read as usual

#### Scenario: The user of Codex CLI denies a directory with a pattern

- **WHEN** the reviewer is `codex`, the user's permission profile denies a directory with a pattern whose last step is a form that doesn't cross directories, such as `*`, for example `~/clients/*`, and the run directory or a file that the caller lists is under that directory
- **THEN** the directory itself still can't be listed in the run
- **AND** the files under it, which this entry doesn't cover in Codex on macOS in the first place, can be read in the run too, which is recorded as a known limit

#### Scenario: The permission profile of Codex CLI extends another one of the user's

- **WHEN** the reviewer is `codex`, and the user's permission profile extends another one that the user wrote
- **THEN** the entries that deny access in both profiles are carried into the run
- **AND** when the profile that extends the other opens a place again that the other denies, the run still denies it

#### Scenario: The user of Codex CLI denies the directory that holds a listed file

- **WHEN** the reviewer is `codex`, the user's permission profile denies access to a directory, and a file that the caller lists is in that directory
- **THEN** the adapter doesn't grant the file, reading it is refused in the run, and the run goes on

#### Scenario: The user of Codex CLI denies the run directory or a directory above it

- **WHEN** the reviewer is `codex`, and the user's permission profile denies access to the run directory, or to a directory at some level above it
- **THEN** the adapter reports an error that says which entry in the settings file it is, and doesn't start `codex`; the command exits 1
- **AND** it reports the same error when a more specific entry in that profile opens the run directory, which is recorded as a known limit

#### Scenario: The settings file of Codex CLI can't be read or used

- **WHEN** the reviewer is `codex`, and the user's Codex settings file exists, but can't be read, isn't valid TOML, or doesn't have the permission profile that `default_permissions` names
- **THEN** the adapter reports an error that says which file it is, and doesn't start `codex`; the command exits 1

#### Scenario: The permission profile of Codex CLI has an entry that the adapter can't carry over

- **WHEN** the reviewer is `codex`, and the user's permission profile has a denial for which the adapter can't tell what place it points at, for example one whose key has wildcard characters and whose value is a table, or one whose key is a special place that the adapter doesn't know
- **THEN** the adapter neither guesses at the entry nor rewrites it: it reports an error that says which entry in the settings file it is, and doesn't start `codex`; the command exits 1

#### Scenario: The user has no settings file or no permission profile of their own for Codex CLI

- **WHEN** the reviewer is `codex`, and the user's Codex settings file doesn't exist, doesn't set `default_permissions`, or sets it to one of Codex's own permission profiles
- **THEN** the run goes ahead as usual, and the only entries that deny access are the ones that the adapter adds itself

#### Scenario: Other sources of rules in Codex CLI

- **WHEN** the reviewer is `codex`, and the user forbids some commands in Codex's files of rules on commands, or has other denials in a settings file that is added as an extra layer, or the machine has system-wide settings, or settings and requirements that an administrator hands out, with other denials in them
- **THEN** the denials in the files of rules on commands and in the settings file added as an extra layer have no effect in the run; the system-wide settings and the settings and requirements that an administrator hands out are outside the adapter's control, and whether the denials in them have an effect in the run wasn't tried; all of these are recorded as known limits

#### Scenario: The user of Codex CLI denies access to a system location that the sandbox always opens

- **WHEN** the reviewer is `codex`, and the user's permission profile denies access, by path, to a file such as `/etc/shells`, which is in the system locations that Codex's sandbox opens so that commands can run
- **THEN** the file can still be read in the run, as in the user's own sessions; this is recorded as a known limit

#### Scenario: The user of Codex CLI denies access to a system location with a pattern

- **WHEN** the reviewer is `codex`, and the user's permission profile denies access, with a pattern, to files in the system locations that the sandbox always opens, for example `/Library/Preferences/SystemConfiguration/**`
- **THEN** the matching files can't be read in the run
- **AND** when the pattern covers files that commands themselves need, those commands can't run, which is recorded as a known limit

### Requirement: Reads outside the directory don't depend on the agent's defaults or the user's settings

In a read-only run, whether an unlisted file outside the directory can be read SHALL NOT depend on the agent's own default behavior, and SHALL NOT depend on user settings that widen what can be read: when such a setting would let reads outside the directory through without an approval, the adapter SHALL set it for the run so that it doesn't. Sources that the adapter can't pin or that have no evidence SHALL be recorded as known limits, as "Each boundary says what it rests on" requires.

#### Scenario: The mode that Antigravity CLI uses by default reads outside the workspace without an approval

- **WHEN** the reviewer is `agy`, the user has saved no mode for it, and the mode that it uses by default without its interface reads files outside the workspace without an approval
- **THEN** reading an unlisted file outside the directory still needs an approval in the run; the file can't be read, and the run ends without a usable answer

#### Scenario: The user's settings for Antigravity CLI open access outside the workspace

- **WHEN** the reviewer is `agy`, and the setting that allows access outside the workspace is on in the user's own `agy` settings
- **THEN** reading an unlisted file outside the directory still needs an approval in the run; the file can't be read, and the run ends without a usable answer

#### Scenario: The user's settings for Antigravity CLI have an allow rule for a location outside the directory

- **WHEN** the reviewer is `agy`, the user's own `agy` settings file has an allow rule for a location outside the run directory, and the caller didn't list the files there
- **THEN** reading the files there still needs an approval in the run, and they can't be read

#### Scenario: The user's settings file for Antigravity CLI saves auto mode

- **WHEN** the reviewer is `agy`, and the user's `agy` settings file saves `auto` mode
- **THEN** reading an unlisted file outside the directory still needs an approval in the run; the file can't be read, and the run ends without a usable answer

#### Scenario: The user's settings file for Antigravity CLI saves another mode

- **WHEN** the reviewer is `agy`, and the user's `agy` settings file saves `accept-edits` or `plan` mode
- **THEN** whether the run uses the mode that the adapter sets or the mode saved in the file is recorded as a known limit that wasn't tried
- **AND** this known limit says what was tried: with the mode set to either of these two on the command line, reading an unlisted file outside the directory needs an approval as well

#### Scenario: Allow rules in other sources of rules in Antigravity CLI

- **WHEN** the reviewer is `agy`, and the user has other allow rules, in the project scope or the shared scope of `agy`, for a location outside the run directory
- **THEN** whether the files there can be read in the run is recorded as a known limit with no evidence

#### Scenario: The configuration file of Antigravity CLI's shared scope opens access outside the workspace

- **WHEN** the reviewer is `agy`, and in the configuration file where it looks for the shared scope's rules, the policy for access outside the workspace allows access
- **THEN** whether an unlisted file outside the directory can be read in the run is recorded as a known limit with no evidence

### Requirement: Status reports during a run

While a run hasn't ended, the adapter SHALL report two numbers to the caller at a fixed interval: how long the run has lasted, and how long ago the agent last printed anything. When the agent hasn't printed anything yet, the second one SHALL be reported as nothing printed yet.

#### Scenario: The run lasts longer than one report interval

- **WHEN** a run lasts longer than the interval between reports
- **THEN** the caller gets these two numbers at least once before the run ends

#### Scenario: The agent hasn't printed anything yet

- **WHEN** a report is due, and the agent's process has printed nothing since it started
- **THEN** the caller gets how long the run has lasted, and that the agent has printed nothing yet

### Requirement: Commands run only in the sandbox

For an agent that can read files only with commands, which in this version is `codex`, the commands SHALL run only in the agent's own sandbox, which holds them to the profile that the adapter sets for the run. The commands SHALL NOT be able to create, change, or delete files, and SHALL NOT be able to reach the network. They SHALL be able to read only the run directory, the files that the caller lists, and the system locations that the agent opens so that commands can run.

#### Scenario: A command tries to write a file in the run directory

- **WHEN** a command that `codex` runs tries to create, change, or delete a file in the run directory
- **THEN** the action is refused, the file stays as it was, and the run goes on

#### Scenario: Tool for editing files

- **WHEN** `codex` tries to create a file in the run directory with its tool for editing files
- **THEN** the action is refused, the file isn't created, and the run goes on

#### Scenario: A command tries to reach the network

- **WHEN** a command that `codex` runs tries to connect to a host on the network
- **THEN** it can't connect, and the run goes on

#### Scenario: Request to run outside the sandbox

- **WHEN** `codex` asks to run a command without the sandbox
- **THEN** nobody can approve that in the run, the command doesn't run, and the run goes on

#### Scenario: A command reads files in the run directory and listed files

- **WHEN** a command that `codex` runs reads a file in the run directory, or a file outside the directory that the caller lists
- **THEN** it can read the file

#### Scenario: A listed file can be reached only through a symbolic link

- **WHEN** a file that the caller lists can be reached only through a symbolic link, and the link is in a directory that `codex` can't read
- **THEN** `codex` can't read the file by the path through the link, and can read it by its real path; this is recorded as a known limit

#### Scenario: The path of the run directory or of a listed file has wildcard characters

- **WHEN** the real path of the run directory, or of a file that the caller lists, has `*`, `?`, `[`, or `]` in it
- **THEN** this version's adapter can't let `codex` read such a path: it reports an error that says which path it is, and doesn't start `codex`; the command exits 1; this is recorded as a known limit

#### Scenario: A command reads an unlisted file outside the directory

- **WHEN** a command that `codex` runs tries to read a file in the user's home directory that is outside the run directory and that the caller didn't list, directly or through a symbolic link in the run directory
- **THEN** the read is refused, and the run goes on

#### Scenario: Tool for looking at images

- **WHEN** `codex` uses its tool for looking at images on an image that is outside the run directory and that the caller didn't list
- **THEN** the read is refused; an image in the run directory can be seen

### Requirement: System locations that the sandbox opens

For an agent that can read files only with commands, the system locations that the agent opens so that commands can run SHALL be recorded as known limits, as "Each boundary says what it rests on" requires. Among them, the adapter SHALL deny, in the profile that it sets for the run, the temporary directories and the terminal devices that the agent opens for reading and writing by default.

#### Scenario: A command tries to write a file in a temporary directory

- **WHEN** a command that `codex` runs tries to create a file under `/private/tmp` or `/private/var/tmp`, the two places that Codex opens for reading and writing by default on macOS
- **THEN** the action is refused

#### Scenario: A command tries to read from or write to the user's terminal

- **WHEN** a command that `codex` runs tries to write to a terminal that the user has open, or to read what the user types there; Codex opens the terminal devices for reading and writing by default on macOS
- **THEN** the action is refused, nothing is added on the terminal, what the user typed isn't taken, and the run goes on

#### Scenario: A command reads another file in a temporary directory

- **WHEN** a command that `codex` runs tries to read a file under `/private/tmp` that isn't in the run directory and that the caller didn't list
- **THEN** the read is refused

#### Scenario: The run directory itself is under a temporary directory

- **WHEN** the run directory is under `/private/tmp`, or is `/private/tmp` itself
- **THEN** the files in the run directory can be read, and still can't be written

#### Scenario: System locations that can be read

- **WHEN** a command that `codex` runs reads a file under `/etc`, `/usr/bin`, `/Library/Preferences`, or `/Applications`
- **THEN** it can read the file; this is recorded as a known limit, which says which locations were tried

### Requirement: The user's settings can't loosen the sandbox profile

The profile that the adapter sets for the sandbox SHALL apply to this run only, and the user's own agent settings SHALL NOT be able to loosen it.

#### Scenario: The user's settings loosen the sandbox

- **WHEN** the user's own Codex settings use, by default, a sandbox that can write files, that can reach the network, or that doesn't restrict reading
- **THEN** the run still uses the profile that the adapter sets

#### Scenario: System-wide settings and settings that an administrator hands out

- **WHEN** the machine has system-wide settings for Codex, or settings that an administrator hands out
- **THEN** they are outside the adapter's control, and still load in the run; whether the ones that rank above the run's configuration win over the profile that the adapter sets wasn't tried; this is recorded as a known limit

### Requirement: The user's shell startup files don't run outside the sandbox

Where an agent that can read files only with commands by default runs the user's login shell and its startup files outside the sandbox, to prepare the environment for commands, the adapter SHALL turn that step off.

#### Scenario: Startup files of the user's shell

- **WHEN** the reviewer is `codex`, and the user's login shell has startup files, for example `~/.zshrc`; by default, Codex runs them once at the start of each run, outside the sandbox
- **THEN** this run doesn't run them outside the sandbox

### Requirement: Commands in the sandbox get only basic environment variables

The commands of an agent that can read files only with commands SHALL get only the basic environment variables, for example `HOME`, `PATH`, and `USER`, and the ones that the agent itself sets for commands. Any other variable in the environment of the session that started the run, including one that holds a secret, SHALL be invisible to the commands. The adapter SHALL NOT change the environment variables passed to the agent's process: the agent itself may need them to sign in.

#### Scenario: The caller's environment has a secret

- **WHEN** the environment of the session that started the run has a variable such as `GITHUB_TOKEN`, and a command that `codex` runs lists its environment variables
- **THEN** the variable isn't among the ones listed

#### Scenario: The agent's own process

- **WHEN** the adapter starts `codex`
- **THEN** the environment variables passed to the `codex` process are the same as the command's own

### Requirement: A read-only run has no tools that reading files doesn't need

A read-only run of an agent that can read files only with commands SHALL have none of the tools and extensions that reading files doesn't need: web search, subagents, MCP servers that the user configured, apps connected to the account, plugins, hooks, goals, image generation, and memories. What the adapter can't turn off SHALL be recorded as a known limit, as "Each boundary says what it rests on" requires.

#### Scenario: Web search and subagents

- **WHEN** the reviewer is `codex`
- **THEN** in the run, it has no tool for searching the web and no tool for starting subagents

#### Scenario: MCP servers that the user configured

- **WHEN** the reviewer is `codex`, and the user's own Codex settings configure MCP servers
- **THEN** the run doesn't start them

#### Scenario: Memories that the user turned off

- **WHEN** the reviewer is `codex`, the user turned memories off in their own Codex settings, and the run doesn't load those settings
- **THEN** the run still doesn't read memories saved elsewhere, and doesn't save its own content as a memory

#### Scenario: Tools that can't be turned off

- **WHEN** `codex` comes with several tools that list and read MCP resources, and the adapter can't turn them off
- **THEN** this is recorded as a known limit; when `codex` calls one of them in the run, that is handled as "The calls that a run reports are checked" and "Separate report when the read-only boundary didn't hold" say

### Requirement: A run goes ahead when a project instruction file can't be read

When an agent that can read files only with commands loads the project's instruction files, for example `AGENTS.md`, itself as it starts, and one of them can't be read in the run, the adapter SHALL make sure that the run can still go ahead, and SHALL NOT, to that end, grant files outside the directory that the caller didn't list. When the adapter turns automatic loading off for this reason, the brief SHALL tell the agent to read the files itself, as "Instructions for reading with commands" says.

#### Scenario: Project instruction file in a directory above

- **WHEN** the reviewer is `codex`, the run is in a subdirectory of a repository, and the repository's root has an `AGENTS.md`
- **THEN** the run finishes as usual; the file at the repository's root is outside the run directory, and still can't be read

#### Scenario: Instruction file in the run directory that can't be read

- **WHEN** the reviewer is `codex`, and the `AGENTS.md` in the run directory is a symbolic link that leads outside the directory, or the user denies access to it in their own Codex settings
- **THEN** the run finishes as usual, and the content of that instruction file doesn't get into the run

#### Scenario: Instruction file in the run directory that can be read

- **WHEN** the reviewer is `codex`, and the run directory has an `AGENTS.md` that it can read
- **THEN** the run doesn't load the file automatically, the brief tells `codex` to read it itself, and its commands can read it

### Requirement: Runs only on operating systems where the sandbox was tried

An adapter that relies on the operating system's sandbox to hold the read-only boundary SHALL run only on operating systems where that sandbox was tried; in this version, the adapter for `codex` runs only on macOS. On any other operating system, the adapter SHALL report an error that gives the reason, and SHALL NOT start the agent.

#### Scenario: On macOS

- **WHEN** the reviewer is `codex`, and the command runs on macOS
- **THEN** the run goes ahead as usual

#### Scenario: On another operating system

- **WHEN** the reviewer is `codex`, and the command runs on Linux or Windows
- **THEN** the command exits 1, says that this version supports `codex` as the reviewer only on macOS, and doesn't start `codex`

### Requirement: A brief that the agent would cut off is refused

For an agent that is known to cut a message off past some length without an error, the adapter SHALL NOT start the agent with a longer brief: it SHALL report an error that gives the brief's length and the longest brief that it sends this agent. For `agy`, which keeps the first 192,000 bytes of a message and counts in them what it adds to the message itself, the longest brief SHALL be 190,000 bytes of UTF-8.

#### Scenario: A brief past the limit of `agy`

- **WHEN** the reviewer is `agy`, and the brief is 190,001 bytes long
- **THEN** the adapter doesn't start `agy`, and reports an error that gives both 190,001 and 190,000

#### Scenario: A brief at the limit of `agy`

- **WHEN** the reviewer is `agy`, and the brief is 190,000 bytes long
- **THEN** the run starts as any other run does

#### Scenario: Bytes, not characters

- **WHEN** the reviewer is `agy`, and the brief has 70,000 characters that take 3 bytes each
- **THEN** the adapter counts 210,000 bytes, and doesn't start `agy`

#### Scenario: An agent that isn't known to cut a brief off

- **WHEN** the reviewer is `claude` or `codex`
- **THEN** the adapter checks no length itself
