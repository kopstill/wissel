# handoff Specification

## Purpose

Let a session write its work in progress to a handoff file, so that another session, of the same agent or another one, can read the file and go on with the work. When to hand off is outside this capability.

## Requirements

### Requirement: A handoff is a file of its own

The skill SHALL have the agent write the handoff as a Markdown file in the handoff directory, and SHALL NOT have it put a copy in the repository's working tree. Each handoff SHALL be a new file, and SHALL NOT overwrite or edit an existing handoff. The session that picks up a handoff SHALL NOT delete or edit the one that it reads.

#### Scenario: Write a handoff

- **WHEN** an agent writes a handoff as the skill says, in a session in a repository, and the user has configured no handoff directory
- **THEN** `/tmp` holds a new handoff file, and the repository's working tree holds none

#### Scenario: A file with the same name exists

- **WHEN** an existing handoff already has the file name to be used
- **THEN** the agent gives the new handoff another name, and leaves the existing one as it is

#### Scenario: After the work is picked up

- **WHEN** a session has gone on from a handoff and finished the work
- **THEN** the handoff file is still in its place, and its content hasn't changed

### Requirement: The handoff directory is configurable

The handoff directory SHALL be the `directory` in the `[handoff]` table of the configuration file, written as the configuration spec says. When the configuration file doesn't exist, has no such table, or doesn't have this key, the directory SHALL be `/tmp`. Writing a handoff and looking for one SHALL work out this directory in the same way. When the directory doesn't exist yet as the agent writes a handoff, the agent SHALL create it. The skill SHALL still work without a configuration file.

#### Scenario: No configuration file

- **WHEN** the user's machine has no wissel configuration file
- **THEN** the agent writes the handoff to `/tmp`

#### Scenario: A directory is configured

- **WHEN** the configuration sets `directory = "~/handoffs"` in `[handoff]`, and this directory doesn't exist yet
- **THEN** the agent creates `handoffs` in the user's home directory, and writes the handoff there

### Requirement: Use the default directory and say so when the configuration has a problem

When the configuration has any of the following problems, the handoff directory SHALL be `/tmp`, whether the agent writes a handoff or looks for one, and the agent SHALL tell the user in its reply which item has what problem and that it used `/tmp` this time: the configuration file can't be read or isn't valid TOML; `handoff` isn't a table; `[handoff]` has a key other than `directory`; or `directory` isn't a string, is empty, or is neither an absolute path nor one that starts with `~/`.

#### Scenario: The directory is a relative path

- **WHEN** the configuration sets `directory = "handoffs"`, and the agent is to write a handoff
- **THEN** the agent writes the handoff to `/tmp`, says in its reply that `directory` has to be an absolute path or start with `~/`, and gives the path of this handoff

#### Scenario: The key's name is wrong

- **WHEN** the configuration has `dir = "~/handoffs"` in `[handoff]` and no `directory`, and the agent is to write a handoff
- **THEN** the agent writes the handoff to `/tmp`, and says in its reply that `dir` is an unknown key

#### Scenario: The configuration has a problem when work is picked up

- **WHEN** the configuration isn't valid TOML, and the user only says to continue from the last handoff
- **THEN** the agent looks for this project's handoffs in `/tmp`, and tells the user that the configuration has a problem and that it looked in `/tmp`

### Requirement: A problem in the configuration doesn't stop a handoff

The agent SHALL NOT refuse to write a handoff because of a problem in the configuration. The skill SHALL NOT deal with problems in the configuration's tables other than `[handoff]`.

#### Scenario: Another table has a problem

- **WHEN** the configuration has no `[roles]` table, and `directory` in `[handoff]` is correct
- **THEN** the agent writes the handoff where `directory` says, and doesn't mention `[roles]`

### Requirement: The file name holds the project's name and the time

The file name SHALL be `handoff-<project>-<date>-<time>.md`. The project is the name of the repository's root directory, or of the working directory outside a repository, and each run of whitespace in it SHALL be replaced by one hyphen. The date and time are the local time of writing, in the forms `YYYYMMDD` and `HHMM`. When a file by that name already exists, `-2`, `-3`, and so on SHALL be added in turn after the time.

#### Scenario: The name in the default directory

- **WHEN** an agent writes a handoff at 14:32 local time on 2026-12-19, in a repository whose root directory is named `wissel`, and the user has configured no handoff directory
- **THEN** the file is `/tmp/handoff-wissel-20261219-1432.md`

#### Scenario: The directory's name has a space

- **WHEN** the repository's root directory is named `my app`
- **THEN** the file name starts with `handoff-my-app-`

#### Scenario: A second handoff in the same minute

- **WHEN** `/tmp/handoff-wissel-20261219-1432.md` already exists, and the agent writes another handoff in the same minute
- **THEN** the new one is `/tmp/handoff-wissel-20261219-1432-2.md`

### Requirement: A handoff starts with when and where it was written

A handoff SHALL start with the date, time, and time zone of writing, the absolute path of the repository's root directory, and the branch at that time; outside a repository, it gives the absolute path of the working directory and no branch. Next, it SHALL have a note to the reader, which says that what follows was true when it was written but may have changed since, so check the current state before acting.

#### Scenario: The agent that picks up the work doesn't have this skill

- **WHEN** an agent that doesn't have this skill installed is asked to go on with the work from this file
- **THEN** it knows from the start of the file when the handoff was written, in which directory, and on which branch, and that it has to check the current state first

### Requirement: The note to the reader says that a handoff isn't permission

The note to the reader at the start of a handoff SHALL also say that this file carries the work, not permission, so the user's current instructions and the project's files come first, and an irreversible or outward-facing action that the file says the user agreed to still needs the user's confirmation before it is taken.

#### Scenario: The handoff says that the user agreed to a deployment

- **WHEN** the handoff says that the user agreed to a deployment, and the session that picks up the work hasn't done it yet
- **THEN** the agent that picks up the work goes by the note at the start of the file, and confirms with the user again before it deploys

### Requirement: The parts of a handoff

A handoff SHALL state these parts: how far the work got; the next step, specific enough to say what the session that picks up the work should do first; the uncommitted changes; the questions waiting for the user; the files to read first, each with one sentence on why; and the skills to use. When there are no uncommitted changes or no questions waiting for the user, the handoff SHALL say that there are none, and SHALL NOT leave that part out.

#### Scenario: No questions waiting for the user

- **WHEN** nothing is waiting for the user's answer as the handoff is written
- **THEN** this part of the handoff says that there are none

### Requirement: Include what a workflow in progress asks for

When a workflow in progress has its own instructions for what a handoff must carry, the handoff SHALL include what they ask for.

#### Scenario: A review is partway through

- **WHEN** a review has finished round 1 and hasn't passed yet as the handoff is written
- **THEN** the handoff carries what the instructions of `wissel-review` say to write down

### Requirement: Build the handoff around what the next session is for

When the user has said what the next session is for, the handoff SHALL be built around that.

#### Scenario: The user says that the next session does only one thing

- **WHEN** the user invokes the skill and says that the next session does only one of the two things in progress
- **THEN** the handoff's next step is that one, and the other gets only one line on where it stopped

### Requirement: Give only the path of what is already written elsewhere

For what is already written elsewhere, such as specs, plans, decisions, commits, and issues, the handoff SHALL give only the path or link, and SHALL NOT copy it. When something is worth keeping for the long term, the project has a place for it, and the task allows writing it there, the agent SHALL write it there before it writes the handoff. The agent SHALL NOT commit for the sake of the handoff.

#### Scenario: The plan is already in the repository

- **WHEN** the work in progress has a plan written in the repository, and the work has got to item 3 of it
- **THEN** the handoff gives the plan's path and the item that the work got to, and doesn't copy what the plan says

#### Scenario: The session settles a decision to keep for the long term

- **WHEN** a decision that constrains later work was settled with the user in the session, the project has a file that records decisions, and the task allows writing to it
- **THEN** the agent first writes the decision to that file, gives only the path in the handoff, and lists this edit under the uncommitted changes

### Requirement: Leave out sensitive information

A handoff SHALL NOT hold the value of a credential, such as a key, a token, or a password, and SHALL NOT hold personal information that has nothing to do with going on with the work. For a credential that the next session needs, the handoff SHALL say only where it is kept.

#### Scenario: An API key came up in the conversation

- **WHEN** the value of an API key came up in the session, and the session that picks up the work needs the key too
- **THEN** the handoff doesn't hold the value, and says only which file or which environment variable it is in

### Requirement: Give the user the path and a line for the next session

After it writes the handoff, the agent SHALL give in its reply the file's path and the line for the next session, which is a sentence that the user can pass to that session as it is. The line SHALL have the path in it, and take up no more than one line.

#### Scenario: A handoff has been written

- **WHEN** the agent's own instructions don't say how the next session picks up a handoff, and the agent wrote the handoff to `/tmp/handoff-wissel-20261219-1432.md`
- **THEN** the reply has this path and a line with the path in it, such as "Continue from the handoff in /tmp/handoff-wissel-20261219-1432.md"

### Requirement: Go by the agent's own instructions on how the next session picks up

When the agent's own instructions, apart from this skill, say how the next session picks up a handoff, such as that it only needs to be told to continue, the agent SHALL tell the user what those instructions say in place of the line for the next session, and it still gives the path.

#### Scenario: The agent's own instructions say that the next session only needs to be told to continue

- **WHEN** the agent's own instructions say that a new session picks up this project's latest handoff when it is only told to continue, and the agent wrote the handoff to `/tmp/handoff-wissel-20261219-1432.md`
- **THEN** the reply has this path, and tells the user that the next session only needs to be told to continue
- **AND** the reply doesn't have the line with the path in it for the user to pass to the next session as it is

### Requirement: Leave what comes after the handoff to the agent's own instructions

When the agent's own instructions have a next step for the line for the next session, such as handing it to a script that starts that session, the agent SHALL hand the line to that step, even when it tells the user what its instructions say in place of the line. The skill SHALL NOT have the agent clear the session or start the next one itself, and SHALL NOT prescribe when to hand off.

#### Scenario: The agent's own instructions ask for something else too

- **WHEN** the agent's own instructions have it run a relay script after it writes the handoff
- **THEN** it hands the line to that step and goes on as its instructions say; the skill doesn't prescribe how that step is done

#### Scenario: Being told to continue is enough, and a step needs the line

- **WHEN** the agent's own instructions say that a new session picks up this project's latest handoff when it is only told to continue, and also have the agent hand the line to a script that starts the next session after it writes the handoff, and the agent wrote the handoff to `/tmp/handoff-wissel-20261219-1432.md`
- **THEN** it still writes the line with this path in it, and hands it to that script
- **AND** the reply has this path, and tells the user that the next session only needs to be told to continue

### Requirement: Put the handoff in the reply when the file can't be written

When writing the file is denied or fails, the agent SHALL tell the user why, and put the whole handoff in its reply.

#### Scenario: Permissions don't allow writing to the directory

- **WHEN** the agent's permission settings deny writing a file to the handoff directory
- **THEN** the agent says that the write was denied, and gives the whole handoff in its reply, so that the user can paste it into the next session

### Requirement: Find the handoff to pick up

When the agent is asked to continue from a handoff, it SHALL read the one that the user names. When the user names none, it SHALL look for this project's handoffs in the handoff directory, take the one with the latest time in its file name, and before it acts, tell the user which one it is using and when it was written. When there is none, it SHALL tell the user so, and SHALL NOT use another project's handoff.

#### Scenario: The user names the file

- **WHEN** the user says to continue from the handoff in `/tmp/handoff-wissel-20261219-1432.md`
- **THEN** the agent reads that one

#### Scenario: The user names none, and the directory holds two

- **WHEN** the user only says to continue from the last handoff, and the handoff directory holds two of this project's, from 14:32 and 16:05, and one of another project's
- **THEN** the agent reads the one from 16:05, and before it acts, tells the user that it is using this one and when it was written

#### Scenario: Another repository with the same name

- **WHEN** the user only says to continue from the last handoff, and the latest one in the directory whose file name matches gives another directory as its repository's path at its start
- **THEN** the agent doesn't use that one, and goes back to an earlier one that gives the current repository at its start

#### Scenario: This project has none

- **WHEN** the user only says to continue from the last handoff, and the handoff directory holds only other projects' handoffs
- **THEN** the agent tells the user that it found no handoff for this project, and doesn't read the other projects'

### Requirement: Check the current state before going on with the work

After it reads the handoff and before it acts, the agent SHALL check what the handoff says about the current state against the repository, such as the branch, the uncommitted changes, and the commits made since the handoff was written, then read the files and use the skills that the handoff names, and then start from its next step. Where the handoff and the current state differ, the agent SHALL go by the current state, and tell the user what differs.

#### Scenario: New commits were made after the handoff

- **WHEN** the handoff says that three files aren't committed, and those changes are already committed in the repository
- **THEN** the agent goes by the repository, tells the user that this differs from the handoff, and then goes on

### Requirement: Don't redo what later commits have done

When commits made since the handoff was written have already done all or part of its next step, the agent SHALL tell the user which commits, SHALL NOT do that work again, and starts from what hasn't been done; when nothing is left, it SHALL tell the user so.

#### Scenario: The handoff's next step is already done

- **WHEN** the user only says to continue from the last handoff, and since this project's latest handoff was written, a new commit in the repository has finished its next step
- **THEN** the agent tells the user that this step was already done in that commit, and doesn't do it again
- **AND** it starts from what hasn't been done, or when nothing is left, tells the user so

### Requirement: Go on without a named skill that the agent doesn't have

When the agent doesn't have a skill that the handoff names, it SHALL tell the user, and go on as the project's own instructions say.

#### Scenario: A named skill isn't installed

- **WHEN** the agent that picks up the work doesn't have a skill that the handoff names
- **THEN** the agent tells the user, and goes on as the project's own instructions say

### Requirement: The agent can invoke the skill itself

The skill SHALL be one that the agent can invoke itself, by the skill's description, and that the user can also invoke by name.

#### Scenario: The instructions call for a handoff

- **WHEN** the agent's own instructions have it write a handoff at some point
- **THEN** it can use this skill without waiting for the user to type a command

#### Scenario: The user names the skill

- **WHEN** the user invokes `wissel-handoff` by name
- **THEN** the agent writes a handoff as the skill says
