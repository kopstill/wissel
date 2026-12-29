# Spec Delta

## ADDED Requirements

### Requirement: Running the case of a finding about run-time behavior

When the orchestrator checks a finding or a note that rests on run-time behavior, such as that the change fails for some input, or that a command doesn't behave as a design assumes, it SHALL run the described case before it decides whether the finding or note is valid. This SHALL hold after every round, passed or not. A finding or a note that nothing can run SHALL be checked by reading. What the orchestrator only reports, or disputes as outside the change's bounds, needs no run.

#### Scenario: A finding that the orchestrator takes to be wrong

- **WHEN** a finding says that a function fails for an input, and the orchestrator, reading the function, takes the finding to be wrong
- **THEN** it runs that input before it disputes the finding

#### Scenario: A note after a round that passed

- **WHEN** the verdict is `approve`, and a note says that a command fails on an empty file
- **THEN** the orchestrator runs the command on an empty file before it decides whether the note holds a problem that meets the bar

#### Scenario: A finding that nothing can run

- **WHEN** a finding says that two sentences of a rule file contradict each other
- **THEN** the orchestrator checks it by reading the two sentences, and runs nothing for it

#### Scenario: A note about something outside the change

- **WHEN** a note says that a function that the change doesn't touch fails for an input
- **THEN** the orchestrator reports the note, and needn't run that input

### Requirement: A run that shows the failure

When the run shows the failure, the finding or note SHALL count as valid, and what the orchestrator does about it SHALL stay as the requirements on a round that passed and on a round that didn't pass have it. When the orchestrator fixes code for it, it SHALL run the case again after the fix, and SHALL keep the case as a test where the project tests such code.

#### Scenario: A fix to code

- **WHEN** a finding says that a function gives a wrong total for an input, the orchestrator runs that input and gets the wrong total, and it fixes the function, which the project's tests cover
- **THEN** it runs the same input again after the fix, and keeps that input as a test

#### Scenario: A finding on a design

- **WHEN** a finding on a design says that a command prints an error where the design assumes a warning, and the orchestrator runs the command and gets the error
- **THEN** it changes the design, and since no code was fixed, it needn't run the command again

#### Scenario: A valid note below the bar after a round that passed

- **WHEN** the verdict is `approve`, the orchestrator runs the case of a note and gets the failure, and the problem is below the bar and isn't the kind of change that the small tier holds
- **THEN** it records the problem as a known limit, and changes no code and adds no test for it

### Requirement: A run that shows no failure

A run that shows no failure SHALL count as evidence against a finding or a note only when the run did what the finding describes, its result doesn't depend on timing, load, or the machine, and the orchestrator can point to what makes the case work. The evidence SHALL then be the command, its output, and that place, named when it is in the repository and quoted when it is outside it. In any other case, the orchestrator SHALL NOT dispute the finding over the run, and SHALL check it by reading.

#### Scenario: A case that works on every run

- **WHEN** a finding says that a function accepts a text with a newline at its end, the orchestrator calls the function with such a text and gets a refusal, and it finds the call in the function that refuses such a text
- **THEN** it leaves the change as it is, and gives the command, its output, and that call in the next round's focus

#### Scenario: What makes the case work lies outside the repository

- **WHEN** the case works because of what a library's function does, and the library's documentation says so
- **THEN** the orchestrator quotes that sentence of the documentation in the focus, and names no file outside the repository for the reviewer to open

#### Scenario: A race that the runs don't show

- **WHEN** a finding says that two processes that write the same file at once can corrupt it, and the orchestrator runs two such processes several times without getting a corrupted file
- **THEN** it doesn't dispute the finding over those runs, and checks it by reading the code that writes the file

#### Scenario: A failure on a system that the orchestrator doesn't have

- **WHEN** a finding says that the change fails on another operating system than the one that the orchestrator runs on
- **THEN** a run on the orchestrator's own system isn't evidence, and the orchestrator checks the finding by reading

#### Scenario: A run that the orchestrator can't explain

- **WHEN** the orchestrator runs the case that a finding describes and sees no failure, but can't find what makes the case work
- **THEN** it doesn't dispute the finding over the run, and checks it by reading

### Requirement: What a run that checks a finding leaves alone

A run that the orchestrator makes to check a finding or a note SHALL NOT reach production or shared state, and SHALL NOT change what it can't put back: a case that can't be run otherwise SHALL be checked by reading. The files of such a run SHALL stay outside the repository, so that the next round's diff doesn't carry them. The exception is a test that the project keeps, which is part of the change.

#### Scenario: A script for one run

- **WHEN** the orchestrator writes a script to run the case of a finding, and the project wouldn't keep that script as a test
- **THEN** the script is outside the repository, and the next round's diff doesn't hold it

#### Scenario: A test that the project keeps

- **WHEN** the orchestrator runs the case of a finding as a new test in the project's tests, the test fails, and the orchestrator fixes the code
- **THEN** the test stays in the repository as part of the change, and the next round's diff holds it

#### Scenario: A case that needs the production database

- **WHEN** the case that a finding describes can be run only against the production database
- **THEN** the orchestrator doesn't run it, and checks the finding by reading
