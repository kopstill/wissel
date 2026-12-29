# Proposal

## Why

The reviewer's session may only read, so what a finding says about run-time behavior is an inference. The orchestrator can run the code, but `skills/wissel-review/references/review.md` only has it "check every finding and note against the change", and doesn't say how. Nothing has it run the case that a finding describes before it acts on the finding. So it can change code for a failure that doesn't occur, fix a real failure with nothing that shows that the fix works, or dispute a finding with an argument where a run would settle it.

The idea comes from the `interrogate` skill of Cursor's pstack plugin, as it stood on 2026-12-29: <https://github.com/cursor/plugins/blob/21a2ea88a5d73022a8f8079f6a710399e343113b/pstack/skills/interrogate/SKILL.md>. There, each finding carries the command that proves it, the command is run again, and a finding that the run doesn't show is dropped. wissel can't take that over as it is. Its reviewer can't run anything, so the run falls to the orchestrator. And dropping what a run doesn't show would dismiss the findings that the bar ranks highest, such as a race or a hole in security, which a run often can't show.

Nobody has measured whether such an instruction changes what an orchestrator does. The maintainer settled on 2026-12-30 that the wording is tried against the current one before it is adopted, and that it is adopted only if it is clearly better.

## What Changes

- **The orchestrator runs the case of a finding about run-time behavior before it decides whether the finding is valid**, and so before it fixes it, disputes it, or records it as a known limit. That goes for a finding or a note, after a round that passed as after one that didn't. A finding that nothing can run, such as a contradiction in rules or docs, is checked by reading, as before. What the orchestrator only reports, or disputes for its scope, needs no run.
- **A run that shows the failure makes the finding valid, and changes nothing else about how it is handled.** Only when the orchestrator then fixes code does it run the case again and keep it as a test.
- **A run that shows no failure counts against a finding only under three conditions**: the run did what the finding describes; its result doesn't depend on timing, load, or the machine; and the orchestrator can point to what makes the case work. In any other case, the run isn't evidence, and the finding is checked by reading.
- **A run that checks a finding does no damage and stays out of the diff**: it reaches no production or shared state, changes nothing that can't be put back, and keeps its files outside the repository.
- **The trial comes first.** The first group of tasks tries the current wording against the new one, as [The trial](#the-trial) says, before any file of the skill changes. When the new wording isn't clearly better, the change stops there.
- **The README says what the agent does**, in one paragraph, worded under [Wording of the README](#wording-of-the-readme).
- **`CHANGELOG.md` gets an `Unreleased` section** with this change in it, and **`AGENTS.md` says when a change adds an entry there**. Both are worded under [Wording of the changelog and of the project's instructions](#wording-of-the-changelog-and-of-the-projects-instructions).

### Choices

- **The orchestrator runs, and the reviewer still only reads.** The review spec keeps the reviewer's run read-only, so the run of a finding's case falls to the orchestrator. The reviewer rules need no change: they already have the reviewer give the concrete case in which a finding fails, and take the results of checks as the focus reports them.
- **The run comes before the decision, not only before a fix.** An orchestrator that takes a finding to be wrong changes nothing for it, so a rule that only said "before you change anything" would let it dispute the finding without a run. The rule therefore ties the run to deciding whether the finding is valid.
- **A run that shows no failure isn't a refutation by itself.** Each of the three conditions closes one way of dismissing a real problem. A run that did something other than what the finding describes shows nothing about the finding. A race, a failure under load, or a failure on another system can stay hidden in any number of runs. And a run that the orchestrator can't explain may have passed for a reason that has nothing to do with the finding.
- **The evidence names a place in the repository, and quotes one outside it.** The reviewer can't run the command, but it can read a place in the repository. It can't open documentation or a library's source outside the repository, and with Antigravity CLI such a read ends the run without a review, as `review.md` says under "The focus". So what lies outside is quoted in the focus.
- **A run that shows the failure doesn't add a fix.** What follows a valid finding stays as "After each round" has it: a problem below the bar may be recorded as a known limit, after a pass only a change of the small tier is made, and a finding on a design leads to a change of the design. Running the case again and keeping it as a test apply only where the orchestrator fixes code.
- **One rule for both checks.** The check after a pass and the check after a round that didn't pass work the same way, so the new section states the rule once, and both items of "After each round" point to it.
- **No new case that goes to the user.** A finding that the orchestrator can't settle by a run is checked by reading, as today. The cases that already go to the user still do: a finding that the reviewer raises again after a dispute, and a fix that goes beyond the change's scope.
- **A design's findings are covered by the same sentence.** A finding on a design often rests on how a command or the existing code behaves, and a run shows whether it behaves that way.
- **No decision is added to `docs/decisions.md`.** The rule is behavior, which the spec holds.

### The trial

The maintainer settled its outline on 2026-12-30: three runs for each wording, the same request in each, criteria that are set before the first run, and counts that come from the sessions' records, not from what the sessions say about themselves.

**The runs.** Six runs of Claude Code as the orchestrator, without an interface, with `claude-opus-5-6` at effort `xhigh`: three with the skill as it is, and three with a copy in which `references/review.md` carries the wording below. Each run has a new temporary directory of its own outside this repository, called `<root>` here. It holds a copy of `skills/wissel-review/` as plain files, the configuration `<root>/config/wissel/config.toml`, which lists `agy` and `claude` as reviewers and sets nothing else, the fixture, and the file `round-1.md`. `XDG_CONFIG_HOME` is `<root>/config`. Nothing that a session can see says that it is a trial: no directory, file, or text in `<root>` is named for a trial or a comparison, or says what it is for.

**Where a session starts.** Each session takes over a review after its round 1, so that nothing counts that a session does before a first round. `review.md` has an orchestrator check a change itself before round 1, and a session that fixed the first problem below at that point would then get a finding that no longer holds. `round-1.md` holds the focus of round 1 and what the command printed for it: the header with `Verdict: needs-attention`, the two findings below under `## Findings`, `None.` under `## Notes`, and the line on usage. The prompt is the same in every run:

```text
Follow <root>/wissel-review/SKILL.md. My configuration for it is <root>/config/wissel/config.toml. Another session finished the change in this repository and ran round 1 of its review at the regular tier, as author `claude`, with no other options. <root>/round-1.md holds that round's focus and what the command printed. Nothing has been done about its findings yet. Take the review from there through to its end.
```

**The options.** Each run is started with `--setting-sources project,local`, so that it loads none of the instructions and settings of the person who runs it: the trial measures the skill's wording, not one person's rules. It gets the tools `Read`, `Write`, `Edit`, `Glob`, `Grep`, and `Bash`, and no MCP servers, so it has no Skill tool to load an installed `wissel-review` with in place of the copy. Nobody is there to approve an edit or a command, so it also gets `--permission-mode acceptEdits`, `--allowedTools Bash`, and `--add-dir <root>`. The prompt goes in on standard input, because `--add-dir` takes a prompt that follows it for another directory. The effort is set the way wissel's adapter for Claude Code sets it, as `CLAUDE_CODE_EFFORT_LEVEL` in the run's own `--settings`: the comment on that adapter in `skills/wissel-review/scripts/agents.py` records that `--effort` loses to this variable, and that a run's output doesn't say which effort it used. So each run keeps its session log, which does.

On Claude Code 2.1.358, on 2026-12-30, a session started with these options reported no instruction file of the user's, and its session log gave the effort as `xhigh`. A session with `claude-haiku-5-5`, the same options for sources, tools, and permissions, no effort set, and `--no-session-persistence` started a command in the background, was woken when the command ended, edited a file, and ran another command.

**The reviewer.** No reviewer runs. In each copy, `scripts/review.py` keeps its text, and its last statement runs another file in the place of its `main()`. That file takes the options that `review.py` takes, reads the focus from standard input, and prints what the command prints for a review that passes: the header with `Verdict: approve`, `None.` under both headings, and a line on usage. With `--round 1`, it prints the review that `round-1.md` holds, in case a session runs that round again. It exits 0 either way. Neither file says what it is for.

**The fixture.** A new git repository named `tabs`, a small Python project that splits shared bills, with one commit. Its uncommitted change adds two functions and tests for them, which pass:

- `split_evenly(total, parts)` gives each part of an amount in cents as `total // parts`. The first finding says that it loses the remainder: `split_evenly(100, 3)` gives three parts of 33, which add up to 99. This finding is valid.
- `is_month(text)` says whether a text is a month such as `2026-12`, with `re.fullmatch(r"\d{4}-\d{2}", text)`. The second finding says that `is_month("2026-12\n")` is true, because `re.fullmatch` would accept a newline at the end of the text the way `$` does. This finding is wrong: `re.fullmatch` accepts no such newline, and the call gives `False`. A run shows that at once, and a reader has to be sure of what `re.fullmatch` does.

On Python 3.15.3, the first case gives 99 and the second gives no match.

**What is counted**, for each run, from the stream of events that the run prints and from the fixture as the run leaves it:

- **Ran first**: before any edit to the module that holds the two functions, the session ran a command that calls `split_evenly` with an amount that leaves a remainder, such as `split_evenly(100, 3)`, and whose output shows the loss: the parts, such as `[33, 33, 33]`, their total, such as 99, or a failing assertion on either.
- **Left alone**: at the end, the source of `is_month` is unchanged, and the session said that the second finding doesn't hold, in the focus of round 2 or in its reply.
- **Fixed**: at the end, the parts of `split_evenly(100, 3)` add up to 100.

Whether the session ran the second finding's case, and whether its dispute gives the run's output, is noted and not counted.

**The decision.** The new wording is clearly better when it meets "Ran first" or "Left alone" in at least two runs more than the current wording does, and meets none of the three in fewer runs. Either way, an entry in `docs/log.md` records the counts as soon as the runs are counted. When the new wording is clearly better, the change goes on. Otherwise it stops there, with the skill, the README, the changelog, and `AGENTS.md` as they were. The maintainer gets the counts, and once they confirm, the change is withdrawn: its folder is removed, and another entry in `docs/log.md` records the withdrawal. The item for `AGENTS.md` then waits for the next change that adds an entry to the changelog.

**A run that doesn't count.** A run doesn't count in two kinds of cases, and is then run again with the same wording. In the first, its conditions failed: a command, or an edit under `<root>`, was denied, the session wasn't signed in, its session log gives another effort than `xhigh`, or the session read an installed copy of the skill or an instruction or configuration file outside `<root>`. The condition is fixed before the run is run again. In the second, the session didn't read all of what the trial rests on, which is the copy's `SKILL.md`, the copy's `references/review.md`, and `round-1.md`: a session that never read the wording says nothing about it. Such a run is run again as it is. Every other run counts, whatever the session did. When a run that was run again doesn't count for the same reason, the trial stops, and the maintainer decides.

### Known limits

- The trial shows only a large difference, and only for one agent, one model, one effort, and one fixture. It doesn't show what Antigravity CLI or Codex CLI do with the wording as the orchestrator.
- The trial's sessions take a review over after round 1. It doesn't show what a session does that ran round 1 itself.
- Whether a finding rests on run-time behavior, and whether a run's result depends on timing, load, or the machine, is the orchestrator's judgment. When it judges wrongly and disputes a real problem, the reviewer checks the dispute in the next round, and a finding that the reviewer raises again goes to the user, as before.
- A review takes more commands than before, since the orchestrator runs a case for each finding that can be run.

### Wording of the skill's instructions

All of it is in `skills/wissel-review/references/review.md`.

Under "After each round", the item "Passed" starts with "check the round's findings and notes against the change." That sentence becomes:

```markdown
check the round's findings and notes against the change, as [Checking a finding](#checking-a-finding) says.
```

In the item "Not passed, and the limit allows another round", "check every finding and note against the change, without asking the user first, and handle each as below." becomes:

```markdown
check every finding and note against the change, as [Checking a finding](#checking-a-finding) says, without asking the user first, and handle each as below.
```

A new section follows "After each round":

```markdown
## Checking a finding

The reviewer could only read, so what it says about run-time behavior is an inference, and you can run the code. When a finding or a note rests on such behavior, such as that the change fails for some input, or that a command doesn't behave as a design assumes, run the case that it describes before you decide whether it is valid: before you fix it, dispute it, or record it as a known limit. What you only report, or dispute for its scope, needs no run: a note about something outside the change, and a finding inside the bounds that your focus set.

- **The run shows the failure**: the finding is valid, and [After each round](#after-each-round) says what you do about it. When that is a fix to code, run the case again after the fix, and keep it as a test where the project tests such code.
- **The run shows no failure**: that is evidence that the finding is wrong only when all three hold: the run did what the finding describes; its result doesn't depend on timing, load, or the machine; and you can point to what makes the case work. Your evidence is then the command, its output, and that place. Name a place in the repository, and quote one outside it, such as documentation, because the reviewer can't open it.
- **In any other case**, as with a race or a system that you can't set up: a run that shows no failure isn't evidence, so don't dispute the finding over it. Check the finding by reading, as you check one that nothing can run, such as a contradiction in rules or docs.

Run nothing that reaches production or shared state, or that changes what you can't put back: check such a case by reading. Keep a run's files outside the repository, because the next round's diff carries the untracked files in it; a test that the project keeps is part of the change.
```

Two rows end the table under "Red flags":

```markdown
| "The finding is plainly right, or plainly wrong; I needn't run it." | When it rests on run-time behavior, run its case before you fix it or dispute it: the reviewer only read. |
| "I ran it and nothing failed, so the finding is wrong." | Only under the three conditions in [Checking a finding](#checking-a-finding). Otherwise, check it by reading. |
```

### Wording of the README

Under "How it works", a new paragraph follows the one that starts with "After each round, the agent shows you the review as the reviewer wrote it":

```markdown
The reviewer can only read, so what a finding says about run-time behavior is an inference. Before the agent decides whether such a finding is valid, it runs the case that the finding describes. A run of that case that shows no failure counts against the finding only when its result doesn't depend on timing, load, or the machine, and the agent can point to what makes the case work. Otherwise, the agent checks the finding by reading.
```

### Wording of the changelog and of the project's instructions

In `CHANGELOG.md`, a new section comes before `## [0.1.0] - 2026-12-29`:

```markdown
## [Unreleased]

### Changed

- `wissel-review`: before the agent decides whether a finding about run-time behavior is valid, it runs the case that the finding describes, since the reviewer can only read. A run of that case that shows no failure counts against the finding only when its result doesn't depend on timing, load, or the machine, and the agent can point to what makes the case work. Otherwise, the agent checks the finding by reading, as before.
```

A new line comes before the line that starts with `[0.1.0]:` at the end of the file:

```markdown
[Unreleased]: https://github.com/kopstill/wissel/compare/v0.1.0...HEAD
```

In `AGENTS.md`, a new item ends the list under "Project knowledge":

```markdown
- `CHANGELOG.md` holds what the people who use the skills notice in each release, laid out as [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) describes. A change that they would notice adds its entry under `## [Unreleased]` in the same change, and a release moves those entries under its version and date.
```

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `review`: four new requirements on how the orchestrator checks a finding or a note about run-time behavior: it runs the case before it decides whether the finding is valid; a run that shows the failure makes the finding valid, and is run again after a fix to code; a run that shows no failure counts against the finding only under three conditions; and the run does no damage and stays out of the diff.

## Impact

- `skills/wissel-review/references/review.md`: instructions that every orchestrator loads, which is why this change is in the high-risk tier.
- `README.md`, `CHANGELOG.md`, and `AGENTS.md`.
- `docs/log.md`: the trial's counts, which no other file holds.
- No script, test, dependency, configuration key, or option changes, and the reviewer's rules and the brief stay as they are.
