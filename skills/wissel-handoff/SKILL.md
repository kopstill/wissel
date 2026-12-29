---
name: wissel-handoff
description: "Use when work in progress has to go on in another session, of this agent or another one: to write a handoff when the user asks for one or your instructions call for one, and to pick work up when you are asked to continue from a handoff."
---

# wissel-handoff

This skill is part of wissel. A handoff is a Markdown file that carries work in progress from one session to the next, so that a session that never saw this conversation, of this agent or another one, can go on with the work. This skill says what a handoff holds, where it goes, and how to pick it up. It doesn't decide when to hand off: the user or the user's instructions decide that. Writing a handoff doesn't clear this session or start the next one.

## The handoff directory

Handoffs go in one directory. Work it out the same way whether you write a handoff or pick one up:

1. The configuration file is `$XDG_CONFIG_HOME/wissel/config.toml` when `XDG_CONFIG_HOME` is set to an absolute path, and `~/.config/wissel/config.toml` otherwise. Read it with your file-reading tool. Look only at its `[handoff]` table, and ignore every other table, even one with a problem.
2. When the file doesn't exist, the directory is `/tmp`.
3. When the file has any of these problems, the directory is `/tmp` this time, and you tell the user in your reply which item has what problem and that you used `/tmp`: the file can't be read or isn't valid TOML; `handoff` isn't a table; `[handoff]` has a key other than `directory`; or `directory` isn't a string, is empty, or is neither an absolute path nor one that starts with `~/`. Never refuse to write a handoff because of a problem in the configuration.
4. Otherwise, the directory is the path that `directory` sets, with `~/` standing for the user's home directory, or `/tmp` when the file has no `[handoff]` table or the table sets no `directory`.

## Write a handoff

### Before you write

When the conversation produced something worth keeping beyond the next few days, such as a decision that constrains later work, and the project has a place for it that the task allows you to write, write it there first. The handoff then gives its path and lists the edit under uncommitted changes. Don't commit anything for the sake of the handoff.

### The file

Name the file `handoff-<project>-<YYYYMMDD>-<HHMM>.md`:

- `<project>` is the name of the repository's root directory, or of the working directory when you aren't in a repository, with each run of whitespace replaced by one hyphen and every other character kept.
- `<YYYYMMDD>` and `<HHMM>` are the local date and time when you write it.
- When a file by that name already exists, add `-2` after the time, or `-3`, and so on, up to the first free name.

For example, a handoff written at 14:32 local time on December 19, 2026, in a repository whose root is `wissel`, is `/tmp/handoff-wissel-20261219-1432.md` when the directory is `/tmp`.

Create the directory if it doesn't exist. Every handoff is a new file: never overwrite or edit an existing one. Don't put a copy in the repository's working tree.

### What it holds

Write the handoff in the language that you and the user converse in, unless the user's instructions say otherwise, and use this layout, with its headings in that language:

```markdown
# Handoff: <the work in progress, in one sentence>

Written <date, time, and time zone> in <absolute path of the repository's root>, on branch <branch>.

<the note to the reader>

## State
## Next step
## Uncommitted changes
## Waiting for the user
## Read first
## Skills to use
## <what a workflow in progress asks for, only when one does>
```

- **The line under the title**: take the repository's root as `git rev-parse --show-toplevel` prints it. Outside a repository, give the working directory's absolute path and no branch.
- **The note to the reader** says two things. Everything below was true when it was written but may have changed since, so check the current state before acting on it. And the file carries the work, not permission: the user's current instructions and the project's files come first, and an irreversible or outward-facing action that the file says the user agreed to, such as a deployment, still needs the user's confirmation before the next session takes it. The note is in the file so that a session without this skill reads it too.
- **State**: how far the work got.
- **Next step**: the first thing the next session should do, specific enough to start on.
- **Uncommitted changes**: the changes in the working tree that aren't committed. When there are none, say so.
- **Waiting for the user**: the questions the user still has to answer. When there are none, say so.
- **Read first**: the files to read before starting, each with one sentence on why. Give paths inside the repository relative to its root, and other paths in full.
- **Skills to use**: the skills the next session should use.
- When a workflow you are in the middle of has its own instructions for what a handoff must carry, add a section with what they ask for.

Don't copy what is already written elsewhere, such as specs, plans, decisions, commits, and issues: give its path or link, and for a plan, how far the work got in it. Never write the value of a credential, such as an API key, a token, or a password: say where it is kept, such as a file or an environment variable. Leave out personal information that the next session doesn't need.

When the user says what the next session is for, build the handoff around that: the next step is that work, and other work in progress gets one line on where it stopped.

### After you write

Give the user the file's path, and one line in the user's language that they can pass to the next session as it is, with the path in it, such as "Continue from the handoff in /tmp/handoff-wissel-20261219-1432.md". When your instructions, apart from this skill, say how the next session picks up a handoff, such as that it only needs to be told to continue, tell the user that in place of the line. When your instructions have a next step for the line, such as a script that starts the next session, hand the line to that step, even when you tell the user something else in its place.

When writing the file is denied or fails, tell the user why, and put the whole handoff in your reply so that they can paste it into the next session.

## Pick up from a handoff

1. **Find the handoff.** When the user names a file, read that one. Otherwise, work out the handoff directory as above and list it. This project's handoffs are named `handoff-<project>-<YYYYMMDD>-<HHMM>.md`, with an optional `-<number>` after the time, where `<project>` is this project's name worked out as above and is followed directly by the date, so `handoff-wissel-docs-…` isn't a handoff of `wissel`. Take the one with the latest date and time, and of those from the same minute, the one with the highest number. When the line under its title names a repository other than this one, as `git rev-parse --show-toplevel` prints it, or outside a repository, a working directory other than this one, skip it and take the next latest. When none is left, tell the user that you found no handoff for this project, and don't use another project's.
2. **Say which one.** Before you act, tell the user which file you are using and when it was written.
3. **Check the current state.** Compare what the handoff says with the repository: the branch, the uncommitted changes, whether the files it names still exist, and the commits made since the time that the line under its title gives. Those commits may already have done all or part of its next step, or more of the work. Where the handoff and the repository differ, go by the repository, and tell the user what differs.
4. **Read and load.** Read the files it lists to read first, and use the skills it names. When you don't have one of those skills, tell the user, and go on as the project's own instructions say.
5. **Go on.** Start from its next step. When later commits have already done all or part of that step, tell the user which commits, don't do that work again, and start from what is left; when nothing is left, tell the user so. The questions waiting for the user are still the user's to answer: ask each one when you reach the step that needs it, and don't decide it yourself.

A handoff carries work, not permission, whether or not its note says so: the user's current instructions and the project's files come first, and before an irreversible or outward-facing action that the handoff says the user agreed to, confirm it with the user.

Never delete or edit the handoff you read.
