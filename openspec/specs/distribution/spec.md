# distribution Specification

## Purpose

Each of this project's skills is distributed as one self-contained directory. One command installs them for each of the user's agents, and the user can also install only one of them. At run time, they need nothing other than Python, Git, and each agent's own command.

## Requirements

### Requirement: One self-contained skill

The workflow for reviews and opinions SHALL be one skill named `wissel-review`. The instructions for the workflow, the references for reviews and opinions, the reference for each agent, the reviewer rules that ship with the skill, and all the scripts are in its directory. At run time, apart from the configuration file and the rule files that the configuration lists, it SHALL NOT need any of this project's files outside this directory, and that includes the files of `wissel-handoff`.

#### Scenario: Only the skill's directory installed

- **WHEN** the user's machine has only the installed `wissel-review` directory and a configuration file, and none of this repository's other files
- **THEN** the review and opinion commands can both run

#### Scenario: No reviewer rules listed in the configuration

- **WHEN** `[rules]` in the configuration doesn't list `reviewer`, and the machine has only the installed `wissel-review` directory
- **THEN** the review command reads the reviewer rules that ship with the skill from this directory

### Requirement: Installation with the skills CLI

One command of the skills CLI SHALL be able to install the repository globally for Claude Code, Antigravity CLI, and Codex CLI, whether for all three or for only one or two of them. The two skills can be installed together, or only one of them.

#### Scenario: Install for two agents

- **WHEN** the user installs with the command in the README
- **THEN** Claude Code and Antigravity CLI each list the two skills `wissel-review` and `wissel-handoff`

#### Scenario: Install for one agent only

- **WHEN** the user subscribes to only one agent and installs with the README's command for that agent alone
- **THEN** this agent lists `wissel-review` and `wissel-handoff` and can read their files

#### Scenario: Install one skill only

- **WHEN** the user installs `wissel-handoff` alone, the way the README gives
- **THEN** each agent that the installation covered lists `wissel-handoff`, and the directory that it reads skills from has no `wissel-review`

#### Scenario: Install for Codex CLI

- **WHEN** the user installs for Codex CLI, the way the README gives
- **THEN** Codex CLI lists `wissel-review` and `wissel-handoff` and can read their files; it reads the same copy as Antigravity CLI, and when the user installs for both, each skill still has only one copy

### Requirement: Installed copies

The installation SHALL work the skills CLI's default way: what it installs is a copy of the repository as it is at that moment, not a link to the repository. When it installs for several agents together, each skill has only one copy. The skills CLI decides which directory that copy goes in. Several agents can share that directory, and the directory that an agent reads skills from can hold a link to the copy.

#### Scenario: Installed skills are real files

- **WHEN** the user installs for the two agents with the command in the README
- **THEN** `wissel-review` and `wissel-handoff` each have only one real copy on disk, and both agents read that copy: one reads it directly, and the other reads it through a link in the directory that it reads skills from

#### Scenario: Changes in the repository take effect only after a reinstall

- **WHEN** a skill's files in the repository change after the installation, and the user hasn't run the install command again
- **THEN** both agents still read the content from the time of the installation

#### Scenario: Claude Code runs a command through the link

- **WHEN** Claude Code runs the review command of `wissel-review` after the user installs for the two agents with the command in the README
- **THEN** the command runs as usual through the link in the directory that Claude Code reads skills from

### Requirement: Agents find the installed skills

After the installation, each agent that it covered SHALL be able to see the installed skills in its own list of skills and read their files.

#### Scenario: Antigravity CLI reads a skill's files

- **WHEN** Antigravity CLI reads the `SKILL.md` of `wissel-review` and the files under `references/` in a session with the terminal sandbox on
- **THEN** its file-reading tool can read them

### Requirement: Bundled commands of the same name

When an agent has a bundled command or alias of the same name as an installed skill, that command or alias SHALL NOT shadow the skill.

#### Scenario: Claude Code's bundled /review alias

- **WHEN** the user installs with the command in the README and then enters `/review` in a Claude Code session
- **THEN** the bundled code review runs, the same as when this project's skills aren't installed; `wissel-review` runs with `/wissel-review`

### Requirement: Only the standard library

The scripts SHALL use only the Python standard library and support Python 3.11 and later. When run on an older Python, the command SHALL exit 1 before it does anything, and say which version it needs.

#### Scenario: Run with an older Python

- **WHEN** the review command is run with Python 3.9
- **THEN** the command exits 1, says that it needs Python 3.11 or later, and runs no agent

### Requirement: No writes to the installed directory or the repository under review

When the scripts run, they SHALL NOT leave files in the directory where the skill is installed, not even a bytecode cache, and they SHALL NOT create or change files in the repository under review.

#### Scenario: After a round of review

- **WHEN** a round of review ends
- **THEN** the directory where the skill is installed and the working tree of the repository under review are both the same as before the run

### Requirement: A reference for each agent

`wissel-review` SHALL come with a reference for each agent that can be the orchestrator. The reference gives the name that the agent reports in the commands, how the agent runs a command that takes minutes and waits for its result, and what conditions the review and opinion commands need on this agent to be able to start the reviewer's command.

#### Scenario: Claude Code as the orchestrator

- **WHEN** Claude Code is about to run a round of review for the first time
- **THEN** it learns from its own reference the name to report, and how to run the command in the background and wait for it to end

#### Scenario: Antigravity CLI with the terminal sandbox on

- **WHEN** Antigravity CLI is about to run a round of review in a session with the terminal sandbox on
- **THEN** it learns from its own reference that this command has to run outside the sandbox, because the sandbox doesn't let a command start the reviewer's command

#### Scenario: Codex CLI as the orchestrator

- **WHEN** Codex CLI is about to run a round of review for the first time, in a session with a sandbox
- **THEN** it learns from its own reference the name to report, that it has to ask to run this command outside the sandbox, and how to wait again and again until the command ends

#### Scenario: Codex CLI session that can't ask to leave the sandbox

- **WHEN** the Codex CLI session has a sandbox, and its approval policy doesn't allow asking to run outside it
- **THEN** it learns from its own reference that this command can't run, tells the user so, and doesn't run it in the sandbox

### Requirement: Agents without a reference

An agent that `wissel-review` has no reference for SHALL count as unable to be the orchestrator. The same goes for an agent that the agents spec supports and that is only a reviewer; this version has no agent of that kind.

#### Scenario: Agent without a reference

- **WHEN** an agent without a reference reads `wissel-review`
- **THEN** the skill tells it that this version doesn't support it as the orchestrator, and to tell the user so

#### Scenario: Agent that is only a reviewer

- **WHEN** an agent that the agents spec supports, but that the skill has no reference for, reads `wissel-review`
- **THEN** the skill tells it that this version doesn't support it as the orchestrator, to tell the user so, and not to run the review or opinion commands

### Requirement: No reference needed for wissel-handoff

`wissel-handoff` is the same for every agent, and SHALL NOT need a reference like the ones that `wissel-review` has.

#### Scenario: Agent without a reference uses wissel-handoff

- **WHEN** an agent that `wissel-review` has no reference for has `wissel-handoff` installed
- **THEN** it can write a handoff, and pick one up, by following `wissel-handoff`

### Requirement: wissel-handoff is a separate self-contained skill

Handoffs SHALL be a separate skill named `wissel-handoff`. Its instructions and the notice of its source are both in its own directory, and it has no scripts. It SHALL NOT need the files of `wissel-review`, and it SHALL NOT need a configuration file.

#### Scenario: Only wissel-handoff installed

- **WHEN** the user's machine has only the installed `wissel-handoff` directory, with neither `wissel-review` nor a configuration file
- **THEN** an agent can write a handoff, and pick one up, by following it

### Requirement: Skill names start with the project's name

The name of each of this project's skills SHALL start with `wissel-`, and its directory SHALL have the same name as the skill. Installing this project's skills SHALL NOT overwrite a skill that the user already has installed and whose name doesn't have this prefix. When the user installs such a skill later, that SHALL NOT overwrite this project's skills either.

#### Scenario: Skills named review and handoff from elsewhere already installed

- **WHEN** the user's two agents already have a `review` and a `handoff` from elsewhere installed, and the user installs this project's skills with the command in the README
- **THEN** the files of those two skills don't change, and `wissel-review` and `wissel-handoff` are installed beside them

#### Scenario: A handoff from elsewhere installed later

- **WHEN** the user has installed this project's skills, and then installs a `handoff` from elsewhere with the skills CLI
- **THEN** the files of `wissel-handoff` don't change
