# opinion Specification

## Purpose

When the user wants to hear a second view, have the agent that the configuration picks look at a question in another session, which is read-only, and give its judgment. That agent gives no verdict on whether anything passes, and doesn't enter the review loop. It is usually another agent, and it is the same agent when the configuration lists only one.

## Requirements

### Requirement: Ask only when the user asks

The orchestrator SHALL use the opinion command only when the user asks to hear the opinion of another agent or another session, and SHALL NOT decide to ask on its own.

#### Scenario: The user asks for another agent's view

- **WHEN** the user says that they want to hear what another agent thinks about a question
- **THEN** the orchestrator asks with the opinion command

#### Scenario: The orchestrator is unsure

- **WHEN** the orchestrator is unsure about a design choice, and the user hasn't asked for another agent's view
- **THEN** the orchestrator doesn't run the opinion command

#### Scenario: The user wants a second opinion, and the configuration lists only one agent

- **WHEN** `reviewers` in the configuration holds only the agent whose session this is, and the user says that they want a second opinion
- **THEN** the orchestrator asks with the opinion command, and a separate session of the same agent answers

### Requirement: The configuration picks who answers

The opinion command SHALL give the question to the agent that "Resolving the reviewer" in the configuration spec picks for the agent that asks, called the reviewer in this spec. When the agent picked is the one that asks, the reviewer is a separate session of it.

#### Scenario: The configured list holds only the agent that asks

- **WHEN** `reviewers` in the configuration is `["claude"]`, and `claude` asks
- **THEN** the command runs `claude` in a separate read-only session without its interface to answer

### Requirement: The reviewer answers in a read-only run

The opinion command SHALL run the reviewer in the read-only way that the agents spec prescribes. The brief SHALL carry what "Read-only instructions in the brief" and "Instructions for reading with commands" in the agents spec prescribe, and have the reviewer mark a judgment that it reached by inference as an inference.

#### Scenario: Ask in a repository

- **WHEN** the orchestrator asks about a design choice in a repository
- **THEN** the reviewer runs in this repository's directory, where it can read files and can't change them; when it is `claude` or `agy`, it can't run commands either, and when it is `codex`, its commands are only for reading, within the limits of "Commands run only in the sandbox" and "System locations that the sandbox opens" in the agents spec

### Requirement: The question comes on standard input

The caller SHALL give the opinion command the question on standard input. When standard input holds nothing, the command SHALL exit 2 and not call the reviewer.

#### Scenario: The question has quotes and backticks

- **WHEN** the question has single quotes, double quotes, backticks, and dollar signs
- **THEN** the question that the reviewer receives is the same, character for character, as the one that the caller wrote

#### Scenario: No question is given

- **WHEN** standard input is empty, or holds only whitespace
- **THEN** the command exits 2, and says to give the question on standard input

### Requirement: An opinion doesn't need a git repository

The opinion command SHALL be able to run in a directory that isn't a git repository.

#### Scenario: Ask outside a repository

- **WHEN** the orchestrator asks in a directory that isn't a git repository
- **THEN** the command runs as usual

### Requirement: The question shows no leaning

The question that the orchestrator writes for the reviewer SHALL hold what is to be decided, the known facts, the constraints, and the options considered, and SHALL NOT state or hint at which answer the orchestrator leans to.

#### Scenario: A choice between two options

- **WHEN** the orchestrator itself leans to option A, and the user asks for another agent's view
- **THEN** the question gives the two options side by side, each with what is known for and against it, and doesn't say which one the orchestrator chose

### Requirement: Print a view, not a verdict

A run that has an answer SHALL exit 0, and its output starts with two lines, the title and the reviewer with its model, followed by the reviewer's answer. The output SHALL NOT have a verdict line. When the command set an effort for the reviewer, the second line SHALL give it; when the command set none, the line SHALL NOT give an effort.

#### Scenario: The reviewer gives its view

- **WHEN** the reviewer answers the question
- **THEN** the command prints the first two lines and the whole answer, and exits 0

#### Scenario: The command sets an effort

- **WHEN** the reviewer is `claude`, and the command set `high` for it
- **THEN** the second line of the output gives who answered, the model that it reports, and `effort high`

### Requirement: A run without a usable answer fails

When the reviewer was called and gave no usable answer, the opinion command SHALL exit 1 and say why on standard error. For a wrong command line and for other failures before the reviewer is called, the exit code SHALL be the one that "A wrong command line" and "Other failures before the reviewer starts" in the review spec prescribe.

#### Scenario: The reviewer's answer is empty

- **WHEN** the reviewer's run fails, times out, or returns an empty answer
- **THEN** the command exits 1 and says why

### Requirement: Report what an opinion used

The opinion command SHALL report usage as "The output reports usage" in the review spec prescribes.

#### Scenario: The reviewer reports its usage

- **WHEN** the reviewer answers the question, and reports what the run used
- **THEN** the last line of the output gives the run's ID, its duration, and each of its token counts

### Requirement: Tell the user both views

Once it has the answer, the orchestrator SHALL first show the user the reviewer's answer as written and in full, and say which agent answered, and then give its own judgment and say where the two differ. It SHALL NOT put a paraphrase, a translation, or a shortened version in place of the original. It SHALL NOT ask again and again to make the two views agree, and asks a follow-up only when the user asks for one.

#### Scenario: The two views differ

- **WHEN** the reviewer suggests option B, and the orchestrator itself leans to option A
- **THEN** the orchestrator first pastes the reviewer's answer as written for the user, then says that it leans to option A and why, says where the two differ, and lets the user decide
- **AND** it doesn't run the opinion command again unless the user asks

### Requirement: Retell the answer when the configuration says not to show it

When "Whether the user sees the reviewer's replies as written" in the configuration spec is `false`, the orchestrator SHALL NOT paste the reviewer's answer as written, which "Tell the user both views" otherwise requires, and SHALL give the reviewer's view in its own words.

#### Scenario: The configuration turns this off

- **WHEN** the configuration sets `show = false` in `[reply]`, and the reviewer answers the question
- **THEN** the orchestrator doesn't paste the answer as written, gives the reviewer's judgment and reasons in its own words, then gives its own judgment, and says where the two differ

### Requirement: The reviewer runs with the pair for regular changes

An opinion has no tier: the command SHALL run the reviewer with the model and effort that the configuration gives it for regular changes, which is the pair in `[agents.<name>]`, and SHALL NOT use the pair for high-risk changes. The caller SHALL be able to name a model or an effort for one run, as "Naming a model or an effort for one run" in the review spec prescribes.

#### Scenario: The configuration gives high-risk changes another pair

- **WHEN** the configuration names another model in `[agents.claude.high-risk]`, and the reviewer is `claude`
- **THEN** the reviewer runs with the model and effort in `[agents.claude]`

#### Scenario: The user asks for another effort this time

- **WHEN** the user asks for `max` for this question, and the reviewer is `claude`
- **THEN** the orchestrator names `max` in the command, and the reviewer runs with `max`

#### Scenario: The reviewer's adapter takes no effort

- **WHEN** the caller names an effort, and the reviewer picked is `agy`
- **THEN** the command doesn't call the reviewer, exits 2, and says that wissel sets no effort for `agy`

### Requirement: The answer is in the configured language

The brief for an opinion SHALL have the reviewer answer in the language that "Reply language" in the configuration spec sets, which is English when none is configured. What the command prints itself, including the first two lines, the line on usage, and errors, SHALL NOT change with this setting.

#### Scenario: The configuration sets a language

- **WHEN** the configuration sets `language = "Simplified Chinese"` in `[reply]`, and the caller runs the opinion command
- **THEN** the brief has the reviewer answer in `Simplified Chinese`

#### Scenario: The configuration sets no language

- **WHEN** the configuration has no `[reply]` table, and the caller runs the opinion command
- **THEN** the brief has the reviewer answer in English

#### Scenario: The answer is in Chinese

- **WHEN** the reviewer answers the question in Chinese
- **THEN** the command exits 0, and the first two lines of the output are still in English, followed by the whole answer

### Requirement: The time limits and the status are the same as for a review

The opinion command's two time limits, the way to give other limits for one run, and the status during a run SHALL be as "The reviewer's two time limits", "Status lines while the reviewer runs", "Telling the user how a review is going", and "Waiting for the command to end" in the review spec prescribe. Its status lines SHALL start with `opinion:`, and its standard output still starts with the two lines that "Print a view, not a verdict" prescribes.

#### Scenario: The reviewer has run for over a minute

- **WHEN** the reviewer has run for more than one minute but less than two, and hasn't ended
- **THEN** standard error holds the line printed at the start and one status line that starts with `opinion:`

#### Scenario: The reviewer prints nothing for a long time

- **WHEN** the reviewer has gone without new output for longer than the idle time limit
- **THEN** the command exits 1 and says why
