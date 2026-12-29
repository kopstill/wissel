# workflow Specification

## Purpose

Set how much process a change goes through: which tier it belongs to, which stations each tier has, which role does the work at each station, and where the work stops and waits for the user's go-ahead.

## Requirements

### Requirement: Three roles

The workflow SHALL have only three roles: orchestrator, implementer, and reviewer. The orchestrator is the agent that the user is talking to, and SHALL work out what is wanted with the user, design the change, judge its tier, have it reviewed, handle the review's findings, wait for the user's go-ahead at the places prescribed, and report at the end. The implementer is the role that makes the change, and SHALL be the same agent as the orchestrator.

#### Scenario: The user asks for a change in a supported agent's session

- **WHEN** the user asks for a change in a session of an agent that can be the orchestrator
- **THEN** that agent is the orchestrator and the implementer of this change, and the configuration doesn't need to say so

### Requirement: The reviewer comes from the configured list

The reviewer is the role that reviews and gives opinions, and SHALL be picked from the configured list as "Resolving the reviewer" in the configuration spec says.

#### Scenario: The user switches to another agent's session

- **WHEN** `reviewers` in the configuration is `["agy", "claude"]`, and the user, who was working in a session of `claude`, switches to a session of `agy`
- **THEN** `agy` is the orchestrator and the implementer, the reviewer becomes `claude`, and the configuration needs no change

### Requirement: Which agent can be the orchestrator

The configuration SHALL NOT name which agent is the orchestrator or the implementer. In this version, only an agent that the agents spec lists as supported and that has its own reference in the skill can be the orchestrator; see the distribution spec.

#### Scenario: The user asks for a change in an unsupported agent's session

- **WHEN** the user asks for a change in a session of an agent that can't be the orchestrator, that is, an agent that has no reference in the skill, and that agent has read this skill
- **THEN** it tells the user that this version doesn't support it as the orchestrator, and doesn't run the review or opinion commands

### Requirement: Changes have three tiers

Before it starts a change, the orchestrator SHALL put it in one of three tiers, small, regular, or high-risk, and tell the user in one sentence which tier and why. The judgment SHALL rest on the worst that a mistake could do, whether it would show soon, and whether it could be undone. When the orchestrator can't tell, it SHALL choose the higher tier.

#### Scenario: Small

- **WHEN** the change is only typo fixes, formatting, comments, renames, log or record entries, or a throwaway experiment
- **THEN** it is small

#### Scenario: High-risk

- **WHEN** a mistake in the change would be costly, hard to spot, or impossible to undo, for example when the change touches auth and trust boundaries, payments and money calculations, data writes or migrations, or concurrency and retries, or when it changes instructions that other agent sessions load (rule files and skills)
- **THEN** it is high-risk

#### Scenario: Regular

- **WHEN** the change isn't small, and a mistake in it would still show soon and could be undone, for example in an ordinary new feature or bug fix
- **THEN** it is regular

#### Scenario: Can't tell

- **WHEN** the orchestrator can't tell whether a change is regular or high-risk
- **THEN** it is high-risk

### Requirement: The tier can change

When the user names a tier, the orchestrator SHALL use theirs. When a change turns out partway through to fit a higher tier, the orchestrator SHALL move it up to that tier, tell the user, and first do the stations that the higher tier needs and the change hasn't had, and only then go on. The orchestrator SHALL NOT move a change to a lower tier on its own once it has started the change.

#### Scenario: The user names a tier

- **WHEN** the user says to do a change at a certain tier, or asks for a review of a small change
- **THEN** the orchestrator does as the user says; when the user asks for a review without naming a tier, the change gets the regular review

#### Scenario: A higher risk shows partway through

- **WHEN** a change that started as regular turns out partway through to need a change to the auth logic
- **THEN** the orchestrator stops the implementation, and tells the user that the change is now high-risk
- **AND** it first writes the design to a file, has it reviewed, and waits for the user to approve it, and then goes on with the implementation

### Requirement: Design the project's own way

The workflow SHALL NOT prescribe the method, the structure, or the location of a design: the orchestrator SHALL design the project's own way. The design of a high-risk change SHALL be written as a file in the repository; the design of a regular change may be explained only in the conversation; a small change needs no design.

#### Scenario: The project uses a planning tool

- **WHEN** the project's instructions call for a planning tool, such as OpenSpec, to plan changes
- **THEN** the design is the plan files that the tool produces

#### Scenario: A high-risk change in a project with no convention

- **WHEN** the project of a high-risk change doesn't prescribe how to write a design or where to put it
- **THEN** the orchestrator chooses a place in the repository, writes the design there, and tells the user where it is

#### Scenario: A regular change is explained only in the conversation

- **WHEN** the project of a regular change doesn't require a written design
- **THEN** the orchestrator explains to the user what it plans to do, and doesn't have to write it to a file

### Requirement: Review the design before implementation

For a change with a written design, the orchestrator SHALL have the design reviewed before the implementation: a regular change's design gets the regular review, and a high-risk change's design gets the high-risk review, both as the review spec describes them. For a change without a written design, the orchestrator SHALL NOT write one only to have it reviewed.

#### Scenario: A regular change has a written design

- **WHEN** the project's own way produced a written design for a regular change
- **THEN** the orchestrator has the design reviewed with the regular review before the implementation

#### Scenario: A regular change has no written design

- **WHEN** what is planned for a regular change was explained only in the conversation
- **THEN** the orchestrator goes straight to the implementation, and has only the change reviewed, after the implementation

#### Scenario: A high-risk change

- **WHEN** the design of a high-risk change is written
- **THEN** the orchestrator has the design reviewed with the high-risk review before the implementation

### Requirement: Wait for the user to approve the design before implementation

When there is a written design, the orchestrator SHALL give the user the design and the review's result once the design's review passes, and start implementing only after the user explicitly approves the design.

#### Scenario: The design's review passes

- **WHEN** the design's review passes
- **THEN** the orchestrator tells the user the review's result, and waits for the user to approve the design
- **AND** it doesn't start implementing until the user approves

### Requirement: Review the change after implementation

Once the implementation is done and the tests and checks pass, the orchestrator SHALL have the change reviewed before it reports the change as done: a regular change gets the regular review, and a high-risk change gets the high-risk review. A small change SHALL NOT be reviewed unless the user asks.

#### Scenario: A regular change is implemented

- **WHEN** a regular change is implemented, and the tests and checks pass
- **THEN** the orchestrator has the change reviewed with the regular review, and reports only after the review ends

#### Scenario: A small change is made

- **WHEN** a small change is made
- **THEN** the orchestrator doesn't have it reviewed, and reports right away

### Requirement: The user decides when a review ends without passing

When the review of a design or a change reaches its limit without passing, the orchestrator SHALL stop, tell the user that it hasn't passed and what is still open, and let the user decide what to do next. Until the user decides, the orchestrator SHALL NOT implement a design that hasn't been approved, and SHALL NOT call the change done.

#### Scenario: The design's review ends without passing

- **WHEN** the design's review reaches its limit without passing
- **THEN** the orchestrator tells the user that it hasn't passed and what is still open, and the user decides whether to go on with the review, to implement the design as it stands, or to change direction

#### Scenario: A regular change's review ends without passing

- **WHEN** round 2 of the review of a regular change doesn't pass either
- **THEN** the orchestrator tells the user that it hasn't passed and what is still open, and doesn't report the change as done

### Requirement: The user accepts a high-risk change

A high-risk change SHALL be explicitly accepted by the user after the change's review passes; until then, the orchestrator SHALL NOT call the change done. A regular change SHALL end with the orchestrator's report after its review passes, and a small change SHALL end with the report after it is made; neither waits for acceptance.

#### Scenario: A high-risk change's review passes

- **WHEN** a high-risk change passes its review
- **THEN** the orchestrator reports the result and asks the user to accept the change, and doesn't say that the change is done

#### Scenario: A regular change's review passes

- **WHEN** a regular change's review passes
- **THEN** the change ends once the orchestrator reports

### Requirement: The project's stricter rules take precedence

When the project's own instructions ask more of a station than this workflow does, the orchestrator SHALL do what the stricter instructions ask. When the project asks for a stricter review than the tier's, this station SHALL use the lightest review that meets what the project asks for: the regular review if it does, and the high-risk review if it doesn't.

#### Scenario: The project has small changes reviewed for one round too

- **WHEN** the project's instructions have every change reviewed for at least one round, and this change is small
- **THEN** the orchestrator has it reviewed with the regular review

### Requirement: A stricter review keeps the change's own tier and the limit

When a change that isn't high-risk itself gets the high-risk review because the project asks for a stricter one, the orchestrator SHALL also give the change's own tier in the command, so that the reviewer's model and effort are still picked by the change's own tier, as "The change's own tier picks the model and effort" and "Where the change's own tier comes from" in the review spec say. The orchestrator SHALL NOT get past the limit by claiming that the user agreed to go on.

#### Scenario: The project has every plan reviewed until it passes

- **WHEN** the project's instructions have every plan reviewed until it passes, and this change is regular
- **THEN** the orchestrator gives this plan the high-risk review, the tier that it gives in the command is also high-risk, and the limit is 5 rounds
- **AND** the command also gives the change's own tier, which is regular, and the reviewer runs with the model and effort that the configuration gives it for regular changes
- **AND** the change's other stations stay regular

#### Scenario: A high-risk change

- **WHEN** the change itself is high-risk
- **THEN** the orchestrator doesn't give the change's own tier separately, and the reviewer runs with the model and effort that the configuration gives it for high-risk changes

### Requirement: The report says the tier

The orchestrator's report SHALL say the change's tier, and when the change had no review, it SHALL say why in one sentence.

#### Scenario: The report on a small change

- **WHEN** the orchestrator reports a small change
- **THEN** the report says that the change is small and so had no review

### Requirement: The orchestrator implements the change itself

The orchestrator SHALL do the implementation itself, and SHALL NOT hand it to another agent. During the implementation, it SHALL follow the rule files that the configuration lists under `implementer` in `[rules]`, as the configuration spec describes; when none are listed, it SHALL follow the project's own instructions and conventions.

#### Scenario: The session's agent is first on the list of reviewers

- **WHEN** `reviewers` in the configuration is `["agy", "claude"]`, and the user asks for a change in a session of `agy`
- **THEN** `agy` implements the change itself
- **AND** `claude` reviews the change, as "Resolving the reviewer" in the configuration spec says

#### Scenario: The configuration lists rules for the implementer

- **WHEN** the configuration lists files under `implementer` in `[rules]`
- **THEN** before the implementation, the orchestrator reads the files listed there that aren't in its context yet, and follows them during the implementation

#### Scenario: The configuration lists no rules for the implementer

- **WHEN** the configuration's `[rules]` lists no `implementer`
- **THEN** the orchestrator implements the change by the project's own instructions and conventions
