# Decisions

These are the decisions that constrain later work. IDs are stable and aren't reused: the numbers that are missing belong to decisions that were replaced or completed before the repository was published, or that concerned only the maintainer's own machine.

## D1 Use OpenSpec for designs and changes

- Date: 2026-12-13
- Status: In force
- Decision: Designs and changes run on OpenSpec. The specs under `openspec/specs/` describe the current behavior, and each change keeps its own proposal, specs, and tasks, and a design when it needs one. A trade-off within one change stays in that change, and knowledge that outlives a single change goes in `docs/`; [AGENTS.md](../AGENTS.md) says when to open a change.
- Reason: The configuration format, the interface of the adapters, and the rules for ending a review will change, and other people will depend on them, so they need a written specification. Having a plan reviewed and approved before it is implemented also matches the workflow that wissel provides. The cost is that every change in behavior goes through a plan, a review, and archiving.
- Source: Decided by the maintainer on 2026-12-13.

## D2 Publish under the MIT License

- Date: 2026-12-13
- Status: In force
- Decision: The repository is published under the [MIT License](../LICENSE).
- Reason: wissel is meant for anyone with the same problem to use, or to extend with an adapter for another agent. The MIT License is short and asks only that its notice be kept.
- Source: Decided by the maintainer on 2026-12-13.

## D4 Build for everyone, and make what differs between users configurable

- Date: 2026-12-14
- Status: In force
- Decision: Whatever differs from one user or machine to another is configurable, with a default that works when it isn't set; the one setting without a default is the list of reviewers (D10). What ships in the skills relies on no one person's files. Dependencies go one way: a user's own rules and scripts may depend on wissel, with as little coupling as possible, but wissel depends on no user's rules, scripts, or environment.
- Reason: wissel is an open-source project, so it has to work for people who install it on other machines, and they have to be able to fit it to their own setup. The one-way rule was added on 2026-12-19, when the handoff skill's instructions turned out not to say which to follow for a user whose own rules also covered how a handoff is picked up.
- Source: Decided by the maintainer on 2026-12-14 and 2026-12-19.

## D5 One agent can fill every role

- Date: 2026-12-14
- Status: In force
- Decision: The same agent can fill every role, so someone who uses only one agent follows the whole workflow with it. When an agent reviews its own change, a separate read-only session of that agent does it.
- Reason: By D4, wissel has to work for people who use a single agent. Two different agents remain the recommended setup, as [README.md](../README.md#configuration) says, because the agent that made a change may miss the same thing twice.
- Source: Decided by the maintainer on 2026-12-14; the separate read-only session was confirmed on 2026-12-16.

## D6 Keep each role's rules in files that the configuration lists

- Date: 2026-12-14
- Status: In force
- Decision: The `[rules]` table lists rule files for two roles. The `reviewer` files say how to review, which problems hold a change back, and how to review later rounds, and they replace the rules that ship with `wissel-review` as a whole; the `implementer` files say what a change must follow, for the implementer and the reviewer alike, and without them the project's own instructions apply. The orchestrator's instructions, which are the skill itself, can't be replaced, and neither can the read-only instructions and the reply format in the brief.
- Reason: The principles of reviewing used to be spread over the brief, the focus of each review, and users' own rule files, so a user who configured no files got almost none of them. Rules that ship with the skill and can be replaced fix that, in line with D4. The reply format is fixed because the script reads the verdict from the first line of the reply. The `implementer` key is named after the role that its rules bind, and it doesn't choose which agent implements a change (D9).
- Source: Decided by the maintainer on 2026-12-14; the lists of files, the name of the `implementer` key, and the parts that can't be replaced were confirmed on 2026-12-18.

## D7 Keep no usage ledger

- Date: 2026-12-14
- Status: In force
- Decision: No command writes usage to a file, and the configuration has no setting for it. Each run reports what it used in its output instead.
- Reason: A ledger was first built to make up for the token counts that `openai/codex-plugin-cc` didn't show. The supported agents report usage in their own output, and the maintainer judged that a ledger didn't belong in an open-source project. The cost is that there is no usage history across projects.
- Source: Decided by the maintainer on 2026-12-14; the usage line in the output was confirmed on 2026-12-18.

## D8 Goals: one workflow for every agent, a check by another model, and support for a single agent

- Date: 2026-12-16
- Status: In force
- Decision: wissel has three goals: changing an agent, whether the orchestrator or a reviewer, takes no change to the workflow or the rules; another model reviews changes and gives opinions; and people who use one agent follow the same workflow (D5). Switching the orchestrator by opening a session of another agent is part of the first goal. Handing the implementation from one agent's session to another agent, to save the first one's quota and context, isn't a goal.
- Reason: The first goal is why the project was started: when one agent was replaced by another, every rule and script that named it had to be changed one by one. For the second, a survey of 2026-12-09, which isn't published, found that reviews and read-only opinions are the best-supported uses of a second agent, and implementation the least supported. The third follows from D4 and D5.
- Source: Decided by the maintainer on 2026-12-16.

## D9 Provide roles and rules only, and don't hand over the implementation

- Date: 2026-12-16
- Status: In force
- Decision: wissel is a set of skills with a configuration file and rules, and people go on working in each agent's own interface. The agent whose session the user is in is the orchestrator and implements each change, so the configuration names no orchestrator and decides only who reviews (D10). wissel doesn't hand the implementation to another agent, and it isn't an application that manages sessions, worktrees, or parallel work.
- Reason: None of the goals in D8 needs either one. Handing over the implementation is the heaviest part to build, because each agent needs its own way to allow edits, continue a conversation, and handle a timeout in a run without an interface; if a goal ever requires it, it gets a change of its own. Applications that manage sessions are a crowded field, while Orca 1.4.309 and T3 Code 0.1.16, whose documentation and source code were read on 2026-12-14, neither assigned agents to roles through configuration nor kept rules for each role.
- Source: Decided by the maintainer on 2026-12-16; the form of a skill package dates from 2026-12-13, and the choice not to run agents in parallel from 2026-12-10.

## D10 An ordered list decides who reviews

- Date: 2026-12-16
- Status: In force
- Decision: The `reviewers` key in the `[roles]` table is an ordered list of agents, and the first one that isn't the author reviews the change. When the list holds only the author's agent, a separate read-only session of that agent reviews. The same rule picks the agent that gives an opinion, and an agent listed twice is an error.
- Reason: With one fixed reviewer, that agent would review its own changes whenever the user worked in its session, and having another one review would take a change to the configuration, against the first goal in D8. With `reviewers = ["agy", "claude"]`, Antigravity CLI reviews what Claude Code makes, and Claude Code reviews what Antigravity CLI makes. A duplicate is probably a typo, and accepting it silently could leave an agent reviewing its own changes without anyone noticing.
- Source: Decided by the maintainer on 2026-12-16; the `[roles]` table, the error for a duplicate, and the rule for opinions were settled on 2026-12-18.

## D13 The change's tier picks the reviewer's model and effort

- Date: 2026-12-18
- Status: In force
- Decision: The reviewer's model and effort follow the tier of the change itself, which the caller passes: the command doesn't guess it from the diff, and a regular change that gets the high-risk review keeps the model and effort for regular changes. The configuration gives each agent one pair for regular use, which opinions use too, and one for high-risk changes, which takes what it leaves out from the first. The `--model` and `--effort` options override the configuration for one run, and the orchestrator passes them only when the user asks; [README.md](../README.md#configuration) has the details.
- Reason: The tier is already a judgment of what is under review: what a mistake would cost, how soon it would show, and whether it could be undone. wissel sets no effort for Antigravity CLI, whose level is part of the model's name, and passes Claude Code's as `CLAUDE_CODE_EFFORT_LEVEL` in the run's own settings, because that variable overrides Claude Code's `--effort` option and can come from the settings of the repository under review. No rule says when to use `max`: in one unpublished comparison on 2026-12-18, a single run each at `xhigh` and `max` found the same problems in a small change, and `max` took about five times as long.
- Source: Decided by the maintainer on 2026-12-18.

## D14 Let Antigravity CLI read the whole directory, and keep the user's deny rules

- Date: 2026-12-18
- Status: In force
- Decision: When Antigravity CLI reviews or gives an opinion, wissel adds a rule for that run that allows reading every file in the directory of the run, including the ones that the agent asks about by default, such as `.env` and the files under `.git`. wissel also reads the deny rules in the user's own Antigravity CLI settings file and passes them to the run. It never changes that file.
- Reason: A run without an interface can't get an approval, so one such read ends the run without an answer; that happened on files under `.git` in 10 of 162 saved reviews from 2026-12-11 to 2026-12-18, which aren't published. Antigravity CLI's documentation doesn't list the files that it asks about before reading, so handling them by name would miss some. The user's deny rules are the way to keep a file from the reviewer, and on 1.6.0 they had no effect in a run unless wissel passed them on. The cost is that the contents of a file such as `.env` may go to the model service, as [README.md](../README.md#what-the-reviewer-gets) says.
- Source: Decided by the maintainer on 2026-12-18.

## D15 Fix the mode and the access outside the directory for Antigravity CLI

- Date: 2026-12-18
- Status: In force
- Decision: When Antigravity CLI reviews or gives an opinion, wissel sets the default mode and turns `allowNonWorkspaceAccess` off for that run, so reading a file outside the directory that the run doesn't list needs an approval. A run without an interface can't get one, so it ends without an answer, and the error names the file. The user's settings file stays as it is.
- Reason: On 1.6.0, either `auto` mode, in which such runs start by default where it is available, or `allowNonWorkspaceAccess` was enough to read files outside the directory without an approval, which breaks the boundary in the [agents spec](../openspec/specs/agents/spec.md). A refused read wastes a run, but it is rare: 1 of 5,482 file reads in 169 saved reviews, which aren't published. The error names the file because Antigravity CLI names only the action and suggests an allow rule in the user's settings, which doesn't reach the run. [README.md](../README.md#antigravity-cli) lists what wasn't tried.
- Source: Decided by the maintainer on 2026-12-18.

## D16 The handoff skill covers only what a handoff holds, where it goes, and how to pick it up

- Date: 2026-12-19
- Status: In force
- Decision: wissel has a second skill, `wissel-handoff`, which works with any agent, can be invoked by the agent itself, and needs neither `wissel-review` nor a configuration file. It writes a handoff to a file outside the repository, in a configurable directory that is `/tmp` by default, and what a handoff needs in the middle of a review is in the instructions of `wissel-review`. When to hand off, clearing the session, and starting the next one automatically stay outside wissel, whose only interface to them is the line that the skill gives for the next session.
- Reason: The first goal in D8 is met by opening a session of another agent, and the configuration and the rules carry over to it, but the state of the work doesn't. The skill is adapted from `handoff` in `mattpocock/skills`, which only the user could invoke and which wrote to the system's temporary directory, whose path was too long for a one-line prompt. An automatic start isn't part of wissel because installing a skill only copies files and can't set up hooks, and because it depends on each user's terminal. macOS clears old files from `/tmp`, which is acceptable for work that goes on within a few days.
- Source: Decided by the maintainer on 2026-12-17 and 2026-12-19; keeping the automatic start out was confirmed on 2026-12-24. Reconsidering it when other users ask for it, or when agents offer an interface for clearing a session and going on, is a proposal that the maintainer hasn't confirmed.

## D17 One setting gives the language of the reviewer's replies

- Date: 2026-12-19
- Status: In force
- Decision: The `language` key in the `[reply]` table sets the language of the body of a review and of an opinion, and the default is English. It is one setting for every reviewer, not one for each agent. A review's verdict line and its `## Findings` and `## Notes` headings stay in English.
- Reason: The user reads the replies, so the language depends on the reader and not on which agent reviews, and one setting keeps working when the agents change (D8). A setting gives the steadiest result: the alternatives, following each agent's own language setting or the language of the review's focus, vary from one agent or session to the next. When a reviewer's own language setting differs from this one, it may follow either, which is a known limit in [README.md](../README.md#configuration).
- Source: Decided by the maintainer on 2026-12-19.

## D18 Show the user the reviewer's replies as written

- Date: 2026-12-19
- Status: In force
- Decision: After each round of a review, the orchestrator shows the user the reviewer's `## Findings` and `## Notes` as written, and then says how it handles them, without waiting for a reply. It shows an opinion in full in the same way, and then gives its own view and says where the two differ. This is the default for everyone, and the `show` key in the `[reply]` table turns it off for reviews and opinions together.
- Reason: Without this, users saw only the orchestrator's account of a review and weren't told where to find the original. The language setting in D17 would also have had almost no effect for them.
- Source: Decided by the maintainer on 2026-12-19.

## D20 Stop a reviewer that has gone silent, and keep the total limit as a backstop

- Date: 2026-12-20
- Status: In force
- Decision: A reviewer whose standard output hasn't grown for 1,800 seconds counts as hung and is stopped, and a total limit of 3,600 seconds stops a run that keeps printing but doesn't end. Either way, the round counts as failed and is run once more. The limits have no configuration keys, only the `--idle-timeout` and `--timeout` options for one run; the command also prints a status line every minute, which the orchestrator passes on only when the user asks.
- Reason: A limit on the total time alone stops a reviewer that is slow but still working, which wastes the run and can happen again when the round is repeated. In 257 saved runs of Antigravity CLI from 2026-12-11 to 2026-12-20, which aren't published, the longest step without output took about 646 seconds and the longest run 1,185 seconds, so each limit is about three times the longest seen. The cost is that a hung reviewer is found only after 30 minutes, and that a rare long pause still ends a run: one more saved run paused for 2,746 seconds and then finished. Standard error doesn't count as output, because a stuck command may still print retry messages there.
- Source: Decided by the maintainer on 2026-12-20.

## D21 Every skill's name starts with `wissel-`

- Date: 2026-12-22
- Status: In force
- Decision: Every skill in this project has a name that starts with `wissel-` and goes on with a functional word, such as `wissel-review` and `wissel-handoff`, and its directory has the same name. No skill has the project's name alone. The rule covers only skills, not the commands, the configuration, or the names of handoff files.
- Reason: An agent keeps its skills in one directory, with a folder for each name, and the skills CLI replaces a folder that is already there, even when it holds someone else's skill, as tried on 2026-12-22. A clash is likely without a prefix: on that date, skills.sh showed 1,275,939 installs of `handoff` and 89,890 of `review` from `mattpocock/skills`. A skill named after the project would leave it unclear which of the two is meant. Renaming a skill after publication is an incompatible change.
- Source: Decided by the maintainer on 2026-12-22, replacing D12 of 2026-12-18, which gave the two skills names without the prefix.

## D22 Install the way the skills CLI does by default

- Date: 2026-12-22
- Status: In force
- Decision: The install command in [README.md](../README.md#install) follows the defaults of the skills CLI, with no pinned version and no `--copy`. An installed skill is a copy from the moment of installation, never a link to the repository, so a change to a skill takes effect only when the command runs again. The README says where the copies go, and the instructions for Antigravity CLI go by the path of the `SKILL.md` that it loaded, not by an install location.
- Reason: The skills CLI decides where the copies go, and that changes: since 1.12.1, the ones for Antigravity CLI go in `~/.agents/skills` instead of `~/.gemini/config/skills`. Following its defaults keeps the README in line with what a user gets, while a pinned version would miss later fixes. `--copy` was needed because Antigravity CLI 1.5.32 couldn't read a skill through a link; since 1.6.1 it can, and without the option, each skill has one copy on disk. A link to the repository would put unfinished, unreviewed changes into every session on the machine at once.
- Source: Decided by the maintainer on 2026-12-22, replacing D11 of 2026-12-18, which used `--copy`; the choice not to link to the repository dates from 2026-12-19.

## D23 Review the changes in git and the files that the caller names

- Date: 2026-12-23
- Status: In force
- Decision: A round gives the reviewer the changes that git sees and the full text of each file that the caller names with `--file`; the focus says which files are under review and which are for reference, and a file that it doesn't mention counts as under review. Naming a file doesn't widen what the reviewer may read, since the file reaches it only through the brief. Outside a git repository, a review runs without a diff when files are named, and stops with an error when none are.
- Reason: Changes in git alone leave out files outside the repository, files that git ignores, and work outside any repository, and the reviewer can't read a spec that lies outside the repository either. Whether a file is under review or for reference only changes how the reviewer looks at it, so the focus is enough and no further option is needed. A run outside a repository with no named files is often a wrong directory, and going on without a diff would silently leave the change unreviewed.
- Source: Decided by the maintainer on 2026-12-23.

## D24 Codex CLI reviews behind its own sandbox

- Date: 2026-12-23
- Status: In force
- Decision: Codex CLI can review and give opinions, from version 0.180.0 and only on macOS. Unlike the other two agents, it may run commands, but only to read, and only in its own sandbox with a permission profile that wissel sets for the run: no writing, no network, no access to the user's open terminals, and no reading beyond the directory, the listed files, and the system files that Codex opens so that commands can run, which wissel doesn't deny by default. Of the user's Codex settings, a run takes over only the denials, and stops with an error when it can't tell what one covers; a run that reports a call that wissel doesn't know as read-only is discarded.
- Reason: Codex has no tool of its own for reading files and uses commands such as `cat` and `rg`, so without commands it can't read any, and on 0.180.0, its sandbox kept commands from writing and from the network. Loading the user's settings would bring in their MCP servers, looser sandboxes, and trusted directories, but the user's denials have to hold in a run, as in D14, and one carried over wrongly would let through what the user forbade. Version 0.180.0 is the first with all the options that turn off subagents, web search, and memories. Each operating system has a sandbox of its own, and those on Linux and Windows weren't tried: supporting one takes a try there and a change of its own.
- Source: Decided by the maintainer on 2026-12-23 and 2026-12-24.

## D25 Codex CLI can be the orchestrator

- Date: 2026-12-24
- Status: In force
- Decision: Each of the three supported agents can be the orchestrator without a change to the configuration, and wissel doesn't limit Codex CLI in this role by operating system. In a session with a sandbox, Codex asks from the start to run a review or an opinion outside it, and its own approval settings decide; when they don't allow it to ask, or when the output comes back cut, it tells the user, and doesn't run the command in the sandbox or again on its own. Its instructions give scripts to copy for starting a command and waiting for it, and the passage that permits sending material to reviewers is in [README.md](../README.md#codex-cli-as-the-agent-youre-talking-to) for users to add: wissel doesn't write to `~/.codex/AGENTS.md`.
- Reason: D8 asks for the same workflow in every agent. The limit to macOS in D24 protects the read-only boundary of a reviewer, and an orchestrator has no such boundary. When the instructions were prose only, the model sometimes didn't ask to leave the sandbox or lost the exit code, as tried on 0.180.0 on 2026-12-24, and neither was seen again with scripts to copy. The focus goes in a here-document as with the other agents: reading it from a file would help only people who approve each run by hand, so that option waits until someone asks for it.
- Source: Decided by the maintainer on 2026-12-24.

## D26 Refuse a brief that an agent would cut off, and let the user decide how a larger change is reviewed

- Date: 2026-12-29
- Status: In force
- Decision: When an agent is known to cut a long message off without an error, wissel refuses a brief that is too long for it before the agent starts, for reviews and opinions alike, with an error that gives the brief's length and the longest that the agent gets. For Antigravity CLI, that is 190,000 bytes of UTF-8. wissel doesn't deliver a longer brief in another way, and it prescribes no way to review a change in parts: the orchestrator leaves out nothing that the review needs and tells the user, who decides how the change gets reviewed.
- Reason: Antigravity CLI keeps only the first 192,000 bytes of a message, as [README.md](../README.md#antigravity-cli) says, and on 2026-12-29, a review came back with a verdict although the reviewer had seen the diff only as far as its middle. Putting the diff in a file that the reviewer reads with its own tool would move the limit to that tool, make what the reviewer sees depend on whether the model reads the file to its end, and change how every review reaches every reviewer. A procedure for reviews in parts would have to settle much, such as a fix that reaches into a part that has already passed, for a case that came up once. The limit leaves 2,000 bytes for what Antigravity CLI adds to a message itself, which depends on the model's name and may grow with a later version. The cost is that a change whose brief is too long for Antigravity CLI gets no review until the user decides how to go on.
- Source: Decided by the maintainer on 2026-12-29, as a fix to make before the first publication.
