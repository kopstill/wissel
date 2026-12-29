# Spec Delta

## ADDED Requirements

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
