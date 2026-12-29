# Spec Delta

## ADDED Requirements

### Requirement: A brief that is too long for the reviewer goes to the user

When the command refuses a brief for its length before it starts the reviewer, the orchestrator SHALL NOT run the command again with the same brief, and SHALL NOT leave out part of the change, or a file that the review needs, to make the brief fit. It SHALL tell the user the brief's length and the longest brief that the reviewer takes, and let the user decide how the change is reviewed.

#### Scenario: The command refuses a brief for its length

- **WHEN** the command exits 1 before it starts the reviewer, and says that the brief is 466,267 bytes and that `agy` takes at most 190,000
- **THEN** the orchestrator doesn't run the same command again, tells the user both lengths, and waits for the user to decide how the change is reviewed

#### Scenario: A file that the review can do without

- **WHEN** the refused brief names a file that isn't under review and that the reviewer can read in the repository
- **THEN** the orchestrator leaves that file out and runs the round again, and goes to the user only if the brief is still refused

#### Scenario: Nothing that the review needs is left out

- **WHEN** the brief would fit without one of the changed files
- **THEN** the orchestrator doesn't have the change reviewed without that file unless the user decides so
