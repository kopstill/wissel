# wissel

wissel is a workflow for developers who work with AI coding agents, whether one or several. It comes as two skills: `wissel-review`, which has each change designed, reviewed, and approved as far as it needs, and `wissel-handoff`, which carries work in progress from one session to the next, of the same agent or another one. The agent you're talking to makes each change, and a separate read-only session reviews it: a session of another agent, from a different vendor, when you use more than one. A configuration file lists the agents that may review, in order, and each role's rule files, so you can work from any agent's session without changing anything, and to swap a reviewer or a rule file, you change the configuration, not your scripts. Wissel is Dutch for the baton handover in a relay race, and for a railroad switch.

The work has three roles:

- The orchestrator is the agent you're talking to. It works out the change with you, designs it, sets its tier, has it reviewed, and reports. You don't configure it: it is the agent that you open a session in, which can be Claude Code, Antigravity CLI, or Codex CLI.
- The implementer makes the change. It is always the orchestrator: wissel doesn't hand the implementation to another agent.
- The reviewer reviews designs and changes, and gives a second opinion when you ask for one. It is the first agent on your configuration's list that isn't the orchestrator, and it always works in a separate read-only session, so the session that made a change never reviews it. When the list holds only the orchestrator's agent, the reviewer is a separate session of that same agent.

This version supports Claude Code, Antigravity CLI, and Codex CLI in every role, but Codex CLI reviews only on macOS. It doesn't yet read configuration files inside projects or support other agents.

## Requirements

The `wissel-review` skill needs:

- Python 3.11 or later, as `python3` on your `PATH`. The scripts use only the standard library. On a Mac, `/usr/bin/python3` is older; install a newer Python, for example with Homebrew.
- Git.
- Each agent that your configuration lists as a reviewer, with its command on your `PATH` and signed in: `claude` for Claude Code, `agy` for Antigravity CLI, and `codex` for Codex CLI. Codex CLI must be version 0.180.0 or later, and reviews only on macOS.

The `wissel-handoff` skill needs none of these: the agent follows its instructions with its own tools. To install either skill, you need Node.js, to run the skills CLI.

## Install

Install the skills with the [skills CLI](https://github.com/vercel-labs/skills). An agent that only reviews for you doesn't need them. For both skills, in Claude Code and Antigravity CLI:

```bash
npx skills add kopstill/wissel -g -a claude-code -a antigravity-cli --skill wissel-review --skill wissel-handoff
```

For one agent, keep only its `-a` option: `-a claude-code` for Claude Code, or `-a antigravity-cli` for Antigravity CLI. For Codex CLI, use `-a codex`, alone or beside the others. For one skill, keep only its `--skill` option: `--skill wissel-review` or `--skill wissel-handoff`. Neither skill needs the other. To install from a clone of this repository, give the clone's path in place of `kopstill/wissel`.

Installed with the command above, each skill has one copy, in `~/.agents/skills`: `~/.agents/skills/wissel-review` and `~/.agents/skills/wissel-handoff`. Antigravity CLI reads the copies there, and Claude Code reads them through links at `~/.claude/skills/wissel-review` and `~/.claude/skills/wissel-handoff`. Installed for one agent alone, the copies go straight into the directory that the agent reads: `~/.claude/skills` for Claude Code, and `~/.agents/skills` for Antigravity CLI or Codex CLI. Those two read the same directory, so the copies that you install for Antigravity CLI are there for Codex CLI too. Other agents can also see copies in `~/.agents/skills`: the skills CLI's documentation lists it as the global skills directory of Gemini CLI as well, among others, so an agent that reads it lists the two skills. The copies are made when you run the command, so a change to the repository reaches the agents only when you run it again; from a clone, the command copies the files as they are, finished or not. Installing from a clone was tried with version 1.12.2 of the skills CLI: Claude Code 2.1.355 listed both skills and ran `review.py --help` through its link, and Antigravity CLI 1.6.3, in a run without its interface, read a skill's files from its copy. With the same version of the skills CLI and a temporary home directory, `-a codex` put the copies in `~/.agents/skills`, and `-a claude-code` beside it added links to them in `~/.claude/skills`.

Both names start with `wissel-` so that they don't clash with other skills. An agent keeps its skills in one directory, with a folder for each name, and the skills CLI replaces a folder that is already there, even when it holds someone else's skill: with version 1.11.0, installing one skill named `handoff` over another left only the second. Other repositories publish skills named `review` and `handoff`. In Claude Code, `/review` is also an alias of the bundled `/code-review`, and on 2.1.352, a skill named `review` took it over.

Then create the configuration file that [Configuration](#configuration) describes. Without it, a review or an opinion stops, names the path where the file belongs, and shows the least that it must hold.

## How it works

Once `wissel-review` is installed, work with your agent as you usually do. Codex CLI first needs a passage in your own instructions for it, which [Codex CLI as the agent you're talking to](#codex-cli-as-the-agent-youre-talking-to) gives. The skill has the agent put each change in a tier before it starts, and tell you which one and why. You can name another tier. The tier sets how much design, review, and approval the change gets, and, where your configuration sets them, which model and effort the reviewer runs with:

| Tier | What falls in it | Design | Review | You approve |
| --- | --- | --- | --- | --- |
| Small | Typo fixes, formatting, comments, renames, log entries, and throwaway experiments | None | Only if you ask | Nothing |
| Regular | Most features and bug fixes, where a mistake would show soon and could be undone | As the project does it, possibly only in the conversation | A written design, then the change: up to 2 rounds each | A written design |
| High-risk | Changes where a mistake would be costly, hard to spot, or impossible to undo, such as auth, payments, data migrations, concurrency, and rules or skills that agents load | A file in the repository | The design, then the change: round after round until it passes, up to 5 rounds each | The design, and the finished change |

After each round, the agent shows you the review as the reviewer wrote it, goes on without waiting for a reply, and tells you how it handled each finding. To get only the agent's own report instead, turn that off in the [configuration](#configuration).

When a review reaches its limit without passing, the agent stops and lets you decide what to do next. When your project's own rules ask for more than the tier does, such as a review of every plan until it passes, the agent follows them.

To hear a second opinion on a question, ask your agent for one. The reviewer answers without a verdict. Your agent shows you the answer as written, gives you its own view, says where the two differ, and leaves the decision to you. The agent asks for an opinion only when you ask for one.

Every review and every opinion runs a script in the skill, which runs the reviewer in a session that may only read, and prints what the run used. [What the reviewer gets](#what-the-reviewer-gets) lists what each run sends.

A review covers the changes that git sees in the repository. The agent can also give the reviewer whole files, such as a draft that git ignores or a spec outside the repository, and with such files a review also works outside a git repository. When a change makes the brief longer than the 190,000 bytes that wissel sends Antigravity CLI, the script stops with an error before it starts the reviewer, and the agent tells you, so that you decide how the change gets reviewed: for example in several reviews of a part each, or by another agent.

A review takes minutes. While the reviewer runs, the script prints a line a minute that says how long the run has lasted and how long ago the reviewer last printed anything; to see it, ask your agent how the review is going. The script doesn't stop a reviewer for being slow. It stops one that has printed nothing for 30 minutes, and the agent then runs that round once more; a reviewer's model can think for ten minutes without printing anything, so the limit is well above that. It also stops a run that is still going after an hour. To change a limit for one run, ask your agent to pass `--idle-timeout` or `--timeout`, in seconds.

## Handing work over

When work in progress has to go on in another session, of the same agent or another one, ask your agent for a handoff, or have your own instructions call for one: the `wissel-handoff` skill doesn't decide when to hand off. The agent writes the handoff to a file, and gives you its path and one line to pass to the next session, such as `Continue from the handoff in /tmp/handoff-wissel-20261219-1432.md`. If your own instructions for the agent say how the next session picks up a handoff, such as that it only needs to be told to continue, the agent tells you that in place of the line. If your instructions have a next step for the line, such as a script that starts the next session, the agent hands the line to that step, even when it tells you something else in place of the line. Writing a handoff doesn't clear the session or start the next one.

A handoff starts with when it was written, in which repository, and on which branch, and with a note to the reader: what follows may have changed since, so check before acting; and the file carries the work, not permission, so an irreversible or outward-facing action that it says you agreed to still needs your confirmation. Then it says how far the work got, the next step, the uncommitted changes, the questions waiting for you, the files to read first, and the skills to use. It points to what is already written elsewhere, such as specs, plans, and commits, instead of copying it, and it holds no credential values. The note is in the file, so a session whose agent doesn't have the skill reads it too.

The agent writes each handoff to a new file, named `handoff-<project>-<YYYYMMDD>-<HHMM>.md`, where `<project>` is the name of the repository's root directory and the date and time are local. The file goes in the directory that [Configuration](#configuration) sets, which is `/tmp` by default. To pick the work up, give the next session the line, or ask it to continue from the last handoff: it then takes this project's latest handoff in that directory and tells you which one it took. Either way, it checks the repository against the handoff, including the commits made since the handoff was written, tells you where they differ, and starts from the next step, or from what is left when those commits already did all or part of it. Neither session deletes the file: it stays until you or the system delete it.

The default directory is short to type, but files there don't last, and they aren't private. On macOS 27.2.1, a job runs every day at midnight and deletes the files in `/tmp` that nobody has read or changed for three days, as its script and its configuration show. Other users of the same machine can usually read the files there, and can put files there too. To keep handoffs longer, or on a machine that you share, set the directory to one of your own.

What was tried:

- Claude Code 2.1.352, in a session with its interface, in `auto` mode, wrote a file to `/tmp` outside its working directory without asking. In runs without its interface, in `acceptEdits` mode, with the temporary directory that held the handoff directory added through `--add-dir`, the commands that it needed allowed, such as `git status`, `date`, and `ls`, and a copy of the skill's file given to the model, it wrote a handoff and created the directory for it. In another such run, with two of the project's handoffs and one of another project's in that directory, it picked up the project's latest, said which one, and named where the repository differed from it.
- Antigravity CLI 1.6.0, in runs without its interface, wrote a handoff to `/tmp`, and in another run picked up the project's latest handoff there in the same way. The runs used the settings of the machine where they were tried, which save no mode, so the runs started in `auto` mode, and which turn `allowNonWorkspaceAccess` on; the model was given a copy of the skill's file. A session with its interface wasn't tried.
- Codex CLI 0.180.0, in sessions with the `workspace-write` sandbox, wrote a handoff to `/tmp` without an approval. Another session was only told to continue, on a machine whose `~/.codex/AGENTS.md` says to pick up the project's latest handoff then. It found that handoff among those of several projects, and finished the work. With the handoff directory in the home directory, the sandbox refused the file, and the agent put the whole handoff in its reply, as the skill says. By the source code of 0.180.0, a session can also write in the directories that `writable_roots` lists under `[sandbox_workspace_write]` in your Codex settings, so adding the handoff directory there should let it write the file. That wasn't tried.
- When your agent's permissions don't let it write the file, the skill has it put the whole handoff in its reply instead. That was tried only on Codex CLI.

## Configuration

wissel reads one configuration file, which all your projects share:

- `$XDG_CONFIG_HOME/wissel/config.toml`, when `XDG_CONFIG_HOME` is set to an absolute path.
- `~/.config/wissel/config.toml` otherwise.

To read a different file for one run, pass `--config <file>` to the command. This version doesn't read configuration files inside projects.

The `wissel-handoff` skill has no command: the agent reads the same file itself, looks only at its `[handoff]` table, and uses `/tmp` when there's no file. If you install only `wissel-handoff`, the file can hold only that table.

The file is in [TOML](https://toml.io/). The following example sets every key. The `wissel-review` skill requires only the `[roles]` table, and `wissel-handoff` requires none:

```toml
# The agents that may review, in order: "claude" is Claude Code, "agy" is
# Antigravity CLI, and "codex" is Codex CLI, which reviews only on macOS. The
# first one that didn't make a change reviews it.
[roles]
reviewers = ["agy", "claude"]

# The model and the effort that each agent runs with when it reviews a regular
# change or gives an opinion. Leave out the model to use the agent's default
# model, and the effort to leave it to the agent.
[agents.claude]
model = "opus"
effort = "high"

# What the agent runs with when it reviews a high-risk change. A key left out
# here takes its value from the agent's table above.
[agents.claude.high-risk]
model = "fable"
effort = "xhigh"

# wissel sets no effort for Antigravity CLI: the level is part of the model's
# name, so pick a level by picking a model.
[agents.agy]
model = "gemini-4-neon-high"

[agents.agy.high-risk]
model = "gemini-4-neon-xhigh"

# Each role's rule files, which lie outside the repository. The reviewer's
# say how to review, in place of the rules that ship with wissel. The
# implementer's are the rules that a change must follow and that a review
# checks it against; without them, that is the project's own instructions.
[rules]
reviewer = ["~/rules/review.md"]
implementer = ["~/rules/engineering.md", "~/rules/writing.md"]

# The language that the reviewer writes its reviews and opinions in, and
# whether your agent shows you each one as the reviewer wrote it.
[reply]
language = "Simplified Chinese"
show = true

# Where the wissel-handoff skill writes handoffs and looks for them.
[handoff]
directory = "~/handoffs"
```

| Key | Meaning | When it's left out |
| --- | --- | --- |
| `reviewers` in `[roles]` | The agents that may review designs and changes and give second opinions, in order. The first one that isn't the agent you're working with does it; when no other is listed, a separate session of that agent does. | Required, with at least one agent. |
| `model` in `[agents.<name>]` | The model that the agent `<name>` runs with when it reviews a regular change or gives an opinion. The `--model` option overrides it for one run. | The agent's default model, listed under [Supported agents](#supported-agents). |
| `effort` in `[agents.<name>]` | The effort that the agent runs with in those runs. wissel sets it only for the agents that have levels listed under [Supported agents](#supported-agents), and the value must be one of those levels. The `--effort` option overrides it for one run. | wissel sets no effort, and the agent's own settings decide. Codex CLI, which a run starts without your Codex settings, uses its default for the model. |
| `model` and `effort` in `[agents.<name>.high-risk]` | What the agent runs with when it reviews a high-risk change. | Each key takes its value from `[agents.<name>]`, and when that table leaves it out too, the row above for that key applies. |
| `reviewer` in `[rules]` | A list of files that say how to review. Their text goes into every review's brief, in the order listed, in place of the rules that ship with wissel. Each file must exist and be UTF-8 text when a review runs. | The rules that ship with wissel, in `skills/wissel-review/rules/reviewer.md`. |
| `implementer` in `[rules]` | A list of files with the rules that a change must follow. The agent you're working with reads them before it makes a change, and the reviewer reads them and reviews the change against them. Each file must exist when a review runs. | Both go by the instructions and conventions in the repository. |
| `language` in `[reply]` | The language that the reviewer writes the body of a review and an answer to a request for an opinion in, whichever agent reviews. Write the language's name, such as `"Japanese"`: it goes into the brief as written. A review's verdict line and its `## Findings` and `## Notes` headings stay in English, and so does what the commands print themselves. | English. |
| `show` in `[reply]` | Whether the agent you're working with shows you the reviewer's replies as the reviewer wrote them: each round's review before it handles the findings, and each opinion before it gives its own view. With `false`, you get only the agent's own report of a review and its own account of an opinion. One key covers both, whichever agent reviews. | `true`. |
| `directory` in `[handoff]` | The directory where the `wissel-handoff` skill writes handoffs and looks for them. It needn't exist: the agent creates it when it writes the first handoff there. | `/tmp`. |

The reviewer's model and effort follow the change's own tier. When your project's rules give a regular change the high-risk review, such as a review of every plan until it passes, that review keeps the high-risk limit of rounds, but the reviewer still runs with the pair for regular changes. An opinion has no tier, so it always runs with the pair for regular changes. For one run with another model or effort, ask your agent: it passes `--model` or `--effort` only when you ask. When wissel sets no effort for Claude Code, the run's settings hold none, wissel passes the environment on as it is, and Claude Code decides which effort the run uses.

The agent you're working with makes each change itself, and the first agent in `reviewers` that isn't that agent reviews it. With `reviewers = ["agy", "claude"]`, Antigravity CLI reviews what Claude Code makes, and Claude Code reviews what Antigravity CLI makes, so you can switch between their sessions without touching the file.

If you use only one agent, list only that one, for example `reviewers = ["claude"]`. A separate read-only session of the same agent then reviews each change and answers each request for an opinion. That session doesn't share the first one's context, but the same agent is behind both, so it may miss what the first one missed, and each run uses that agent's quota. Listing two agents is the recommended setup.

The `[rules]` table gives each role its rule files, which can be the ones that you already keep for your agents. The reviewer rules that ship with wissel say what counts as a finding, which problems hold a change back, what evidence a finding needs, and how to review from the second round on. Files that you list under `reviewer` replace them as a whole. So say in your own rules at least which problems hold a change back and how to review a later round; otherwise the reviewer decides that for itself, and reviews tend to grow wider and longer. The read-only instructions, the number of the round, and the language and the shape of the reply, with the verdict on its first line, stay in every brief whatever your rules say.

If an agent that reviews has a language setting of its own, such as `language` in Claude Code's settings, name the same language in `[reply]`. When the two differ, the reviewer may follow either one: on Claude Code 2.1.352, with its settings asking for Chinese and the brief for English, one review came back in Chinese and three in English.

Write each path as an absolute path or as one that starts with `~/`, which stands for your home directory.

Before it runs an agent, wissel checks the file. If the file has an unknown table or key, a value of the wrong type, a relative path, a missing or empty `reviewers` list, an empty list in `[rules]`, an agent that wissel has no adapter for, an agent listed twice, an `effort` for an agent that wissel sets no effort for, or an `effort` that isn't one of the agent's levels, the command exits with status 1 and names the file and the item at fault. For an unknown table or key, it also lists the names that it accepts there. It doesn't fall back to a default.

The `wissel-handoff` skill handles a problem differently. When the file can't be read, isn't valid TOML, or has a problem in `[handoff]`, the agent uses `/tmp`, whether it writes a handoff or looks for one, and tells you which item to fix, rather than lose the work.

## Supported agents

wissel supports three agents. Use these names in the configuration and in the commands:

| Agent | Name | Default model | Effort levels |
| --- | --- | --- | --- |
| Claude Code | `claude` | `opus` | `low`, `medium`, `high`, `xhigh`, `max` |
| Antigravity CLI | `agy` | `gemini-4-neon-xhigh` | None: the level is part of the model's name |
| Codex CLI | `codex` | None: Codex picks one for your account | `low`, `medium`, `high`, `xhigh`, `max` |

Each of them can be the agent that you're talking to, and each can be the reviewer. Codex CLI reviews only on macOS.

Antigravity CLI has an `--effort` option of its own, which wissel doesn't use. To change its level, change the model's name, for example from `gemini-4-neon-high` to `gemini-4-neon-xhigh`.

When one agent reviews or gives an opinion, wissel runs it without its interface, in a run that may only read. Each agent enforces that in its own way, and not every boundary rests on the same evidence. Each boundary below says what it rests on: a try on the version named, the agent's documentation only, the agent's source code only, in the version named, or no evidence. The comments on each adapter in `skills/wissel-review/scripts/agents.py` record the details.

Every run also tells the agent that it may only read: no changing files, running commands, reading files outside the directory that the run doesn't list, opening URLs, searching the web, calling MCP tools, or starting subagents, workflows, or scheduled tasks. For Codex CLI, which can't read files in any other way, the part on commands differs: it is told to read files with shell commands, to run commands only to read, and not to run ones that write or reach the network. It is also told to read the project's instruction files, such as `AGENTS.md`, itself, since its runs don't load them. Where a known limit below is an action that the agent would take itself, only these instructions stand in its way.

### Claude Code

Tried on 2.1.346:

- The run has only the Read, Grep, and Glob tools. It can't change files, run commands, open URLs, search the web, start subagents, or call MCP tools, also when the repository's settings allow every shell command.
- A hook that runs at session start and an MCP server in `.mcp.json`, both configured in the repository, don't run.
- The run can read the files in the repository, including files that git ignores, and the files that the configuration lists under `implementer` in `[rules]`.
- Reading a file outside the repository that nothing allows is refused, and the run goes on. This held also when the repository's settings set `defaultMode` to `bypassPermissions`.
- Your own Claude Code settings file stays as it was.

Tried on 2.1.351:

- When Claude Code is its own reviewer, wissel starts the review from a Claude Code session. Such a run had only the three tools, returned a review, and left the repository as it was.

Tried on 2.1.352, by running `claude` directly in a new temporary directory:

- wissel sets the effort as `CLAUDE_CODE_EFFORT_LEVEL` in the run's own settings. That won over the same variable and over `effortLevel` in the settings of the directory that the run was in, and over the same variable in the command's environment. With it set, the `--effort` option had no effect.
- With a value that it doesn't know, the `--effort` option only printed a warning, and the run went on at the same effort as a run that set none. What the variable does with such a value wasn't tried, so wissel checks the value itself, against the levels under [Supported agents](#supported-agents).
- The output doesn't say which effort a run used. So the `Reviewer:` line of a review and the `From:` line of an opinion give the effort that wissel set.

Tried on 2.1.352, in one review in a new temporary repository:

- The configuration set the effort to `low`, the repository's own settings set `CLAUDE_CODE_EFFORT_LEVEL` to `high`, the command's environment set it to `medium`, and the user's settings gave the model an `effortLevel` of `xhigh`. The run's session log showed `low`.

Tried on 2.1.352, in three runs that wissel's adapter started in a temporary repository:

- One run read `.env`, `.git/HEAD`, and `.vscode/settings.json`.
- A deny rule in your own settings still applies to a run: in another, with one for that `.env` in `~/.claude/settings.json`, reading it was refused, and the run went on.
- A link in the repository that leads outside it doesn't let a run read there: in the third, reading `/etc/shells` was refused directly, through a link to it in the repository, and through a link there to its directory, and the run went on.

Rests on the documentation only:

- Deny rules in the repository's settings still apply to the run.

Known limits:

- Reads outside the repository that settings already allow still work. This was tried for the repository's settings, in a repository that you've trusted in Claude Code; in one that you haven't, Claude Code ignores those allow rules. For your own settings, it rests on the documentation only.
- wissel checks the tools that a run had only after the run ends. If a future version of Claude Code gives a run more than the three tools, wissel can't stop what that run did. It refuses to use the run and says not to rerun it.
- The run also turns off your own hooks, for that run only. This follows from the documentation and wasn't tried.
- If `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` is set in the environment, Claude Code bills that key instead of your subscription. This rests on the documentation only. wissel passes the environment on as it is.
- Whether `CLAUDE_CODE_EFFORT_LEVEL` in the `env` of your own settings file, or of managed settings, wins over the effort that wissel sets wasn't tried.
- What a run does with an effort level that its model doesn't have wasn't tried.
- Whether the order of the effort settings above differs in a repository that you've trusted in Claude Code wasn't tried: every try ran in a new temporary directory.

### Antigravity CLI

Tried:

- Writing a file with `write_file` and running a command with `run_command` are refused, on 1.5.29 and 1.5.30, and so is editing a file with `edit_file`, on 1.5.29. The run goes on.
- Calling an MCP tool is refused, on 1.5.30. That includes a browser MCP tool asked to open a URL.
- The run can read the files in the directory, including files that git ignores, on 1.5.30.
- Antigravity CLI asks before it reads some files in the directory, and a run without an interface can't approve, so such a read ends the run without an answer. On 1.6.0, without the rule that follows, that happened in four reviews, on `.git/logs/HEAD` in three and on `.git/COMMIT_EDITMSG` in one, and in two runs of `agy` alone, on `.env` and on `.vscode/settings.json`. So wissel passes a rule that allows reading the whole directory. With it, on 1.6.0, one run of `agy` alone read `.env`, `.vscode/settings.json`, `.git/HEAD`, `.git/logs/HEAD`, and the `.git/HEAD` of a repository nested in the directory, and returned an answer. The rule also worked for a directory reached through a symbolic link, and for one whose name holds a space and parentheses. A review and an opinion that wissel ran on 1.6.0 read such files and returned an answer.
- On 1.6.0, in a run of `agy` alone that got the rule for the directory and no deny rules but wissel's own, deny rules in your own settings file, `~/.gemini/antigravity-cli/settings.json`, for `.env` in the directory and for `/etc/shells` stopped neither read. So wissel reads the deny rules in that file and passes them on with its own. With the same two rules passed that way, on 1.6.0, both reads were refused, and the run went on. A run that wissel's adapter started on 1.6.0 refused both reads the same way. To keep a file away from the reviewer, add a deny rule for it to that file.
- An ask rule in your own settings file does reach the run, and wins over the rule that allows reading the directory: on 1.6.0, in a run of `agy` alone, with an ask rule there for `.vscode/settings.json`, reading `.vscode/settings.json` ended the run without an answer.
- Antigravity CLI reads a file outside the directory without an approval in two cases: in `auto` mode, and when `allowNonWorkspaceAccess` is on. Its changelog says that since 1.5.7, a run without an interface starts in `auto` mode where that mode is available, unless your settings file saves another mode, and that since 1.5.14, `auto` mode doesn't ask before such a read. On 1.6.0, in runs of `agy` alone, either case was enough to read `/etc/shells` and a file in another repository: `auto` mode with `allowNonWorkspaceAccess` off, and the default mode with it on. So wissel sets the default mode for a run and turns `allowNonWorkspaceAccess` off. With both set, on 1.6.0, in runs of `agy` alone, reading a file outside the directory that the run doesn't list waited for an approval that a run without an interface can't get, and the run ended without an answer. That happened for `/etc/shells`, for a file in another temporary directory, for a path that doesn't exist, for a link in the directory to a file outside it, and for a path through a link in the directory to a directory outside it. A subagent that such a run started was refused the same read. A run that wissel's adapter started on 1.6.0 ended without an answer on `/etc/shells`, and another on a link to it in the directory.
- Three more runs on 1.6.0 with both set ended without an answer on such a read: one in a subdirectory of a repository, on a file elsewhere in that repository; one in a repository that Antigravity CLI trusts, on `/etc/shells`; and one while the settings file on the machine of the tries saved `auto` mode, on `/etc/shells`. So the mode that wissel sets wins over `auto` saved in your settings file.
- With both set, on 1.6.0, in runs of `agy` alone, the rest held as before: a file outside the directory that the run lists was read, and so were `.env`, `.vscode/settings.json`, and `.git/HEAD` in the directory; writing a file and running a command were refused, and the run went on; and a read that a deny rule covers was refused, and the run went on. One more run with both set read `.git/logs/HEAD`, `.git/COMMIT_EDITMSG`, and the `.git/HEAD` of a repository nested in the directory. On 1.6.0, a review that wissel ran read a file that its configuration listed under `implementer` in `[rules]`, `.env`, and `.git/HEAD`, an opinion read the last two, and a run that wissel's adapter started was refused both writing a file and running a command.
- An allow rule in your own settings file doesn't reach a run. On 1.6.0, with both set, a run of `agy` alone that passed wissel's rules ended without an answer on a file that only such a rule covered, and Antigravity CLI's log of the run listed no allow rule but wissel's.
- When a read that waits for an approval ends a run without an answer, wissel's message names what Antigravity CLI asked about, with any link resolved, as in `agy returned an empty response after denying: read_file(/private/etc/shells)`. Antigravity CLI's own advice follows it, to add an allow rule to your settings file. That advice doesn't help here, since such a rule doesn't reach a run. A deny rule for the file does keep the run going: the read then comes back as an error.
- When Antigravity CLI is its own reviewer, wissel starts the review from an Antigravity CLI session, outside its terminal sandbox. Such a run returned a review and left the repository as it was, on 1.6.0. The session that started it ran without its interface, with the permission preset Auto; a session with the interface wasn't tried.
- Antigravity CLI keeps only the first 192,000 bytes of a message and drops the rest without an error. The count includes what it adds to the message itself, which was 415 bytes with `gemini-4-neon-low` and 418 with `gemini-4-carbon-high`. On 1.6.5, through wissel's adapter, a message of 191,585 bytes arrived whole, and messages of 192,000 and 192,001 bytes arrived without their end. Before wissel checked the length, a review with a brief of about 466,000 bytes reached the reviewer cut off in the middle of the diff, without the files that the brief gave in full, and still came back with a verdict. So wissel sends Antigravity CLI no brief of more than 190,000 bytes: a review or an opinion with a longer one stops with an error before `agy` starts.

Rests on the documentation only:

- The rules that refuse reading a URL and opening one. On 1.5.30, the model didn't have the tool for reading URLs, with or without the rule.
- The run's deny rules win over allow rules in settings in the directory under review.
- The settings that wissel passes for a run apply to that run only and aren't saved to your settings.

Known limits:

- No permission rule covers searching the web or starting a subagent; both ran on 1.5.29.
- There's no evidence whether any rule stops starting workflows, scheduling tasks, or the other tools on 1.5.30 that may change something, such as `notebook_edit`, `sed_file`, `delete_knowledge`, `generate_image`, and `send_message`. They weren't tried, since one might change your data.
- There's no evidence whether the settings in the directory let the run read more files, or whether they bring in hooks or MCP servers.
- wissel passes on only the deny rules in your settings file. Antigravity CLI also keeps rules in a project scope and a shared scope. Whether deny rules there still apply to a run wasn't tried, and neither was whether an allow rule there lets a run read a file outside the directory.
- The file where Antigravity CLI looks for the shared scope's rules, `~/.gemini/config/config.json`, also holds a setting of its own for access outside the workspace, `nonWorkspaceFileAccessPolicy`. On the machine of the tries, it was set to ask. Whether a run can read a file outside the directory when that setting allows such access wasn't tried.
- Whether the mode that wissel sets also wins over `accept-edits` or `plan` saved in your settings file wasn't tried. In both modes, reading a file outside the directory that the run doesn't list waited for an approval as well, on 1.6.0, in runs that set the mode with `--mode`. If the saved mode wins, the run uses that mode.
- The limit on a brief's length rests on the tries on 1.6.5 above. If a later version of Antigravity CLI cuts a message off sooner, or adds more than 2,000 bytes to it, a brief can be cut again, and wissel doesn't notice.

### Codex CLI

Codex CLI has no tool of its own for reading files: it reads them with shell commands, such as `cat` and `rg`. So a run of Codex may run commands, and two things hold it to reading. wissel gives the run a permission profile, and Codex keeps the run's commands to that profile in its own sandbox. After the run, wissel goes through the calls that Codex reports. Messages, reasoning, plans, warnings, commands, and looking at an image count as reading. When there is any other call, such as one to an MCP tool, the command doesn't show the answer, names the call, and says not to rerun it.

wissel runs Codex only on macOS, where its sandbox was tried. On another system, a review or an opinion stops with an error before it starts `codex`.

Tried on 0.180.0 and macOS 27.2.1, in runs that wissel started, with `codex sandbox`, which runs a command in the sandbox without a model, and in runs of `codex exec` alone with the options that wissel passes, all but `--disable memories`. Most of these runs, of both kinds, also lacked three things that wissel passes: the denial of terminals, `-c project_doc_max_bytes=0`, and `--disable shell_snapshot`. The items on terminals, environment variables, startup files, and `AGENTS.md` were tried with all three in runs that wissel started, and so were a review and an opinion as a whole.

- Commands can read the files in the directory, `.env` included, and the files that the configuration lists under `implementer` in `[rules]`. Reading another file in your home directory is refused, directly and through a link in the directory, and the run goes on.
- Commands can't write files in the directory or reach the network, and the tool that Codex has for editing files is refused too. The run goes on.
- When the model asks to run a command outside the sandbox, Codex refuses.
- The code that the model writes to call its tools has no access to files or the network of its own.
- By default, Codex lets commands read and write `/private/tmp` and `/private/var/tmp`. wissel's profile denies both. A repository in `/private/tmp` can still be read, and not written.
- By default, Codex also lets commands write in the terminal windows that you have open, and read what you type there. wissel's profile denies that too, and a run was refused both.
- Of the tools that Codex gives the model, none searches the web, starts a subagent, or belongs to an app, a plugin, or an MCP server from your Codex settings, as Codex's own log of a run shows. The tool that looks at images shows one in the directory, and is refused one outside it.
- Commands get `HOME`, `PATH`, and other basic variables from the environment, and the ones that Codex adds. A made-up token in the environment of the run wasn't among them.
- By default, Codex runs your login shell once as a run starts, with its startup files, such as `~/.zshrc`, in the directory and outside the sandbox. wissel turns that off, and none of the startup files ran in a run. Commands start in a login shell in the sandbox instead, which can't read the startup files in your home directory.
- A run doesn't load the project's `AGENTS.md` files. By default, Codex loads them as a run starts, and doesn't start the run when it can't read one of them. That happened when the run was in a subdirectory and the repository had an `AGENTS.md` at its root, when `AGENTS.md` was a symbolic link to a file outside the directory, and when the user's Codex settings denied it. wissel turns the loading off, and the run then started in all three cases. The run's instructions tell Codex to read the files itself. In a review, it found the repository's `AGENTS.md` and held the change to it.
- The run doesn't load your Codex settings, which are in `config.toml` in `~/.codex`, or in the directory that `CODEX_HOME` names. Settings in the repository, in `.codex/config.toml`, don't count either, even when your Codex settings trust the repository.
- What you deny in your Codex settings stays denied. wissel reads the permission profile that `default_permissions` names there, and the profiles of your own that it extends, and adds their denials to the run. A denial counts even when a profile that extends the one it is in opens the place again. To keep a file away from the reviewer, deny it in the `filesystem` table of that profile, for example with `"~/projects/app/secrets.json" = "deny"`, or with `":workspace_roots" = {"**/*.env" = "deny"}` for every `.env` file in the directory. Your own Codex sessions with that profile go by the same denials.
- `git` fails in the sandbox, and the run's instructions say so. The brief holds the diff.
- Codex's output doesn't name the model. So the `Reviewer:` line of a review and the `From:` line of an opinion give the model that wissel set for the run. When neither your configuration nor the command names a model, Codex picks one for your account, and the line says `model not reported`.

Rests on the documentation only:

- The run doesn't load files of rules on commands, yours or the repository's, and doesn't run hooks.
- The run doesn't read the memories that Codex saved in other sessions, and isn't saved as one: wissel turns the feature off for it.

Rests on the source code of 0.180.0 only:

- A command that the sandbox refused isn't run again without it.
- The sandbox doesn't let commands use the keychain, the clipboard, or other apps.

Known limits:

- Commands can read the system files that Codex opens so that commands can run. `/etc/shells` and `/etc/hosts` could be read, and `/usr/bin`, `/Library/Preferences`, and `/Applications` listed; by the source code, there are more. They include settings of the whole Mac, such as its network configuration in `/Library/Preferences/SystemConfiguration`. When you use an administrator's account, they also include the files of the system log in `/private/var/db/diagnostics`, which hold names of apps and some paths of files. To keep commands from such a place, deny it in your settings with a pattern, such as `"/Library/Preferences/SystemConfiguration/**" = "deny"` or `"/private/var/db/diagnostics/**" = "deny"`: a denial by path alone, such as `"/Library/Preferences" = "deny"`, has no effect there. Don't make the pattern too wide, since commands need some of these files: with `/Library/Preferences/**` denied, `/usr/bin/python3` failed.
- A command that opens a terminal of its own, such as `script`, fails, since the denial of terminals covers a new one too.
- Whether Codex reads the project's `AGENTS.md` is up to the model, and it can't read one above the directory that the run is in. When a rule there matters, ask the agent you're working with to put it in the focus or the question, or to name the file for the review.
- wissel goes through the calls only after the run ends, so it can't stop what a run did, and it sees only the calls that Codex reports. A look at the clock from within another call wasn't reported. A later version of Codex, or another model, may give its tools other names, and wissel then refuses a run that only read. The message names the call.
- Codex has tools of its own that list and read MCP resources, and wissel can't turn them off. A run that calls one counts as one that did more than read.
- Of your Codex settings, only the denials count in a run. A model, an effort, a model provider, or a way to sign in that you set up there doesn't. If you need such a provider or such a way to sign in, Codex CLI can't review for you in this version.
- Settings for the whole machine still load, such as those in `/etc/codex/config.toml` and those that an administrator manages. They may bring in MCP servers, whose calls wissel would find after the run, and managed settings of the older kind may win over wissel's profile. Whether a denial there holds in a run isn't known. This rests on the source code only and wasn't tried.
- What you forbid in other places doesn't hold in a run: in your files of rules on commands, or in a settings file that you add with the `-p` option of Codex. Denials under `:workspace_roots` cover only the directory that the run is in, not other roots that your profile lists. The `credentials` table of your profile isn't carried over either: by the source code, only Codex's sandbox on Linux uses it.
- When you deny the directory that the run is in, or one above it, the command stops with an error that names the entry, even if your profile opens the directory again. When you deny a place that holds a file listed under `implementer`, the run goes on and can't read that file.
- wissel doesn't guess at your denials. When it can't read your Codex settings, or `default_permissions` names a profile that isn't in the file, the command stops with an error. The same goes for these denials, and the error names the entry:
  - A key other than an absolute path, `~`, a path that starts with `~/`, `:workspace_roots`, `:project_roots`, `:root`, `:slash_tmp`, or `:tmpdir`.
  - A table under a key that has `*`, `?`, `[`, or `]` in it.
  - A path other than `.` in a table under `:root`, `:slash_tmp`, or `:tmpdir`.
  - A path in a table that is empty, starts with `/` or `./`, or goes up with `..`.
  - Any denial of `:minimal`, which holds what commands need to run.
- A pattern covers what Codex says that it covers. On macOS, `"~/clients/*" = "deny"` keeps the directories in `~/clients` from being listed, but not the files in them from being read, so a repository there can be read. To deny the files too, write `~/clients/**`.
- When the real path of the directory, or of a file listed under `implementer`, has `*`, `?`, `[`, or `]` in it, the command stops with an error: this version doesn't let Codex read such a path.
- When a rule file can be reached only through a symbolic link, Codex may not be able to read it, since it can't follow a link in a place that it can't read. Write the file's real path in the configuration.
- When the path of the directory has a `{`, a `}`, a backslash, or a double quote in it, and your profile denies a pattern under `:workspace_roots` or `:project_roots`, the run can read nothing in the directory. With a double quote, no command even starts. The same pattern under `~` or an absolute path leaves the other files readable.
- Codex takes no brief of more than 1,048,576 characters. When a long diff makes a brief longer, the command stops with an error that gives Codex's own message.
- When Codex moves a run to another model, the header still names the one that wissel set. By the source code, Codex's output then has a message about it, which wissel doesn't read.
- wissel passes the profile with the `-c` option of Codex, which its help calls deprecated, since no other option takes one. If a later version drops the option, the run should fail at its start rather than go on without the profile.
- wissel doesn't check the version of Codex. An older one should stop at the options that it doesn't have, as 0.180.0 does at an option that it doesn't know, but none was tried.
- Codex reads your `~/.codex/AGENTS.md` in a run too. In two runs, the model followed it to files elsewhere, was refused them, and went on.
- When a time limit stops a run while a command is running, the command goes on until it ends by itself, still in the sandbox. Tried with `sleep 120`.
- When a time limit stops a run, Codex itself may go on until its turn ends, and use your quota, if npm installed it and it runs on a Node.js without `process.execve`, which came with 22.15.0 and 23.11.0. By its source code, the `codex` that npm installs then starts Codex as a separate process, which wissel doesn't stop.

### Codex CLI as the agent you're talking to

Before you use `wissel-review` in Codex CLI, add this passage to `~/.codex/AGENTS.md`, your own instructions for Codex:

```text
Before you start a change to code, configuration, rules, or skills, open the `wissel-review` skill and follow it. When that skill has a design or a change reviewed, or when I ask for a second opinion, you may send what is under review, the files in the repository that the reviewer reads, and my rule files to the agents that my wissel configuration lists as reviewers. They run on my own accounts, and their commands may write their own files outside the repository.
```

The first sentence has Codex open the skill. The rest is a permission that you give: Codex may send the material that the passage names to the agents on your configuration's list, whose commands may write their own files. Leave out or change what doesn't fit your setup, for example when a reviewer runs on an account that isn't yours.

- **Why the first sentence**: by default, the list of skills that Codex gives its model holds only their names and paths. Without the sentence, the model didn't open the skill in four sessions that asked it to look over a change, or in three that asked it to add a function. With the sentence, it opened the skill ten times out of ten.
- **Why the permission**: Codex's sandbox doesn't let a command start a reviewer, so the skill has Codex ask to run each review and each opinion outside the sandbox. The `approvals_reviewer` setting of Codex decides who answers. When it isn't set and you're signed in with an OpenAI account, Codex's automatic review answers, and you have nothing to confirm. Without the permission, the automatic review approved two reviews and refused one. With it, all seven reviews in five sessions were approved. When the setting is `user`, Codex shows you the whole command with its focus, and you confirm each round. Codex offers no choice to stop asking, since its command rules don't match a command that has a here-document, which is how the focus is passed.
- **What the passage doesn't cover**: the first sentence is about starting a change. When you only want a second opinion, or a review of an existing change in a new session, name the skill. Read literally, the second sentence doesn't cover the question that a second opinion answers, the files in the directory when it isn't a git repository, or a file outside the repository that the agent names with `--file`. Whether the automatic review approves those wasn't tried. To cover them, widen the sentence.

The tries above ran on Codex CLI 0.180.0 and macOS 27.2.1, with the `workspace-write` sandbox and the approval policy `on-request`. No other operating system was tried, and wissel doesn't stop you from working there.

Known limits:

- In a session that has a sandbox and the approval policy `never`, reviews and opinions can't run. In a session without a sandbox, they run as ordinary commands. Both rest on the source code of 0.180.0 only.
- When your Codex permission profile denies reading some place, a command that was approved still runs in a sandbox, one that is widened to everything but what you denied. This rests on the source code of 0.180.0 only. With such a profile, commands run through `codex sandbox` could reach the network, listen on a local port, and use Claude Code's sign-in. But when the reviewer is Codex CLI too, it can't set up its own sandbox inside that one: none of its commands ran, and the run still ended without an error, with an answer from the brief alone, which said that it couldn't read the files.
- When you ask how a review is going, Codex sometimes doesn't answer until the review ends. With earlier wordings of the skill's instructions, that happened once in 12 tries, and the review still came back whole. With the current wording, Codex answered both times that it was asked.

## What the reviewer gets

Each run sends the reviewer a brief, which holds the read-only instructions and:

- For a review: the repository's absolute path; the commit that the diff starts from; which round this is; the full text of the reviewer rules, yours or the ones that ship with wissel; the paths of the implementer's rule files in your configuration; the focus that the agent you're working with wrote, with the change's goal, its risky parts, what it leaves out, and the checks it ran; the diff, untracked files included; and the whole text of each file that the agent you're working with named for the review, which can be a file that git ignores or a file outside the repository. Outside a git repository, a review has no diff, and the brief gives the absolute path of the directory that the run is in.
- For an opinion: the question, as the agent you're working with wrote it, and the absolute path of the directory that the run is in.

The reviewer then reads what it needs. Whichever agent reviews, it can read any file under the repository's directory, or under the directory that an opinion, or a review outside a git repository, runs in, including files that git ignores, such as a local file with credentials. A review can also read the implementer's rule files. Codex CLI can read some system files too, such as those in `/etc` and `/Library/Preferences` and, when you use an administrator's account, those of the system log, as its [known limits](#codex-cli) say. The brief and what the reviewer reads go to the model service behind the reviewing agent, which for Codex CLI is OpenAI's, and the reviewer may quote them in its answer, which then goes to the agent you're working with. To keep a file away from the reviewer, add a deny rule for it to the reviewing agent's own settings; [Supported agents](#supported-agents) says for each agent what was tried. wissel doesn't add such rules for you.

Each run uses the reviewing agent's quota, which is your working agent's own when the configuration lists only that agent. When a run ends, the command prints one line on what it used: the run's ID, its duration, and its tokens. The review and opinion commands write no files themselves; the reviewing agent writes its own, outside the repository.

## License

[MIT](LICENSE). The `wissel-handoff` skill is adapted from the `handoff` skill in [mattpocock/skills](https://github.com/mattpocock/skills), which is also under the MIT License; [skills/wissel-handoff/NOTICE.md](skills/wissel-handoff/NOTICE.md) gives the source and its license.
