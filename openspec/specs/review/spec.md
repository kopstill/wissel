# review Specification

## Purpose

Have a separate session that took no part in a change review a design or a change in a read-only run, give a clear verdict, and bring the review to an end through a limit of rounds that the tier sets. That session usually belongs to another agent. When the configuration lists only one agent, it is a separate session of the same agent.

## Requirements

### Requirement: The diff under review

In a git repository, a round SHALL give the reviewer a diff: from a commit to the working tree, with untracked files included and ignored files left out. By default, the diff starts from `HEAD`. When a base is given, it SHALL start from where the current branch left the base. When paths are given, it SHALL cover only those paths.

#### Scenario: Uncommitted changes

- **WHEN** the working tree holds unstaged changes, staged changes, and untracked files
- **THEN** all three are in the diff, and ignored files aren't

#### Scenario: Changes already committed on a branch

- **WHEN** the caller gives a base, and the base branch has new commits since the current branch left it
- **THEN** the diff starts from the point where the branch left the base, and holds this branch's commits and the uncommitted changes, but not the later commits of the base branch

#### Scenario: Review of only some paths

- **WHEN** the caller gives paths
- **THEN** the diff covers only those paths, and the brief says that other changes aren't under review

#### Scenario: A repository without any commit

- **WHEN** the repository has no commits yet
- **THEN** every file goes into the diff as new

### Requirement: Named files and empty diffs

When the caller names files, the brief SHALL carry them in addition to the diff; see "Named files go into the brief". When the diff is empty, a round with named files SHALL run as usual, and the brief SHALL say that this round has no diff. For a round with an empty diff and no named files, the command SHALL NOT start the reviewer. Outside a git repository, there is no diff; see "Reviews outside a git repository".

#### Scenario: Nothing to review

- **WHEN** the diff is empty in a git repository, and the caller named no files either
- **THEN** the command doesn't start the reviewer, exits 1, says why, and points out that files can be named

#### Scenario: An empty diff and a named file

- **WHEN** the working tree holds no changes since the starting commit, and the caller named a file
- **THEN** the round runs as usual, and the brief says that there is no diff and carries the file's whole text

#### Scenario: Both changes and a named file

- **WHEN** the working tree holds changes, and the caller also named a file
- **THEN** the brief has the diff, and after the diff, the file's whole text

### Requirement: The reviewer only reads

A review SHALL run the reviewer in the read-only way that the agents spec sets: the reviewer may read the files in the repository and the rule files under `implementer` in the configuration's `[rules]`, and can't change files or run commands. The exception is a reviewer in that spec that can read files only through commands: it may run commands, only to read, bound by "Commands run only in the sandbox" and "System locations that the sandbox opens" there.

#### Scenario: The reviewer wants to run tests

- **WHEN** the reviewer is `claude` or `agy`, and during the review it wants to run a command to verify something
- **THEN** the action is refused, and the reviewer can review only by the files that it reads and the check results that the caller reports

### Requirement: The brief carries the read-only instructions

The brief SHALL carry what "Read-only instructions in the brief" and "Instructions for reading with commands" in the agents spec set.

#### Scenario: A reviewer that can read files only through commands wants to run tests

- **WHEN** the reviewer is `codex`, and during the review it wants to run tests to verify something
- **THEN** the brief requires it not to run tests, and to review only by the files that it reads and the check results that the caller reports; if it runs them anyway, the command is in the sandbox, and can neither write files nor reach the network

### Requirement: The bar for what holds a change back

Which problems hold a change back SHALL be set by the reviewer's rules in the brief, not written in the focus.

#### Scenario: The user replaces the reviewer's rules

- **WHEN** the configuration lists the user's own rule files under `reviewer`
- **THEN** the problems that hold a change back are the ones that those files set, and the orchestrator also goes by them when it checks and handles findings

### Requirement: The bar in the rules that ship with the skill

The rules that ship with the skill SHALL set the bar at these problems: data loss or corruption; a hole in security, privacy, or permissions; money calculated or moved wrongly; a crash or an outage; an error that most users would hit; and, in rules, skills, and records, a problem that would lead an agent to act wrongly or mislead a decision. A design or a plan is held back only when following it would lead to those consequences, or when it can't reach the goal that it states.

#### Scenario: A design that can't reach the goal it states

- **WHEN** the reviewer finds that following a design wouldn't reach the goal that the design states
- **THEN** this is a finding, and the verdict is `needs-attention`

### Requirement: Applying the bar

A problem below the bar SHALL only be a note, and doesn't affect the verdict. When the orchestrator checks and handles findings, it SHALL use the same bar as the reviewer.

#### Scenario: Only problems below the bar

- **WHEN** the reviewer finds only problems with naming and style
- **THEN** the verdict is `approve`, and these problems are in the notes

### Requirement: Only the header's verdict line counts

A run that produces a review SHALL exit 0, and its output starts with four lines: the title, the reviewer and its model, the target, and the verdict. When the command set an effort for the reviewer, the reviewer's line SHALL include it; otherwise, that line SHALL NOT give one. The verdict SHALL be `Verdict: approve` or `Verdict: needs-attention`. A round passes only when the command exits 0 and this line is `Verdict: approve`. A verdict line anywhere else in the output SHALL NOT count.

#### Scenario: The reviewer finds a problem that holds the change back

- **WHEN** the reviewer gives `needs-attention` and its findings
- **THEN** the command exits 0, the verdict line is `Verdict: needs-attention`, and the round hasn't passed

#### Scenario: The wording of a verdict in the body of the review

- **WHEN** the reviewer quotes a line `Verdict: approve` in the body, while the verdict at the start is `needs-attention`
- **THEN** the round hasn't passed

#### Scenario: The command set an effort

- **WHEN** the reviewer is `claude`, and the command set `xhigh` for it
- **THEN** the second line of the output is the reviewer, the model that it reports, and `effort xhigh`

#### Scenario: The command set no effort

- **WHEN** the reviewer is `agy`, or neither the configuration nor the command line gives an effort for `claude`
- **THEN** the second line of the output has only the reviewer and the model that it reports

### Requirement: A run that produces no review counts as failed

When the reviewer was started but gave no usable review, the command SHALL exit 1, print no verdict line, and say why on standard error. If the reviewer wrote something that isn't a review, the command SHALL first print it, quoted.

#### Scenario: No verdict in the reviewer's response

- **WHEN** the first line of the reviewer's response isn't a verdict, or there is nothing under the verdict
- **THEN** the command first prints the response, quoted, and then exits 1 and says why, and the output has no verdict line

#### Scenario: The reviewer's run fails or times out

- **WHEN** the reviewer's command fails, times out, or returns an empty response
- **THEN** the command exits 1 and says why

### Requirement: Rerunning a failed run

A run that produced no review SHALL NOT count as a round. The orchestrator SHALL rerun it once with the same round number, and if it fails again, tell the user the error. The exception is when the command reports that the read-only boundary didn't hold (see the agents spec): the orchestrator then SHALL NOT rerun, and SHALL tell the user right away.

#### Scenario: The rerun fails too

- **WHEN** the same round still fails after it was rerun once
- **THEN** the orchestrator doesn't rerun it again, and tells the user the error

#### Scenario: The read-only boundary didn't hold

- **WHEN** the command exits 1 because the tools that the reviewer had in this round went beyond reading, or because there was no way to confirm that they didn't
- **THEN** the orchestrator doesn't rerun, and tells the user the reason

### Requirement: A wrong command line

When the command line itself is wrong, which includes a missing or unknown option, an unsupported author, a round past the limit, an effort that the reviewer doesn't accept, and no focus, the command SHALL exit 2.

#### Scenario: The command line is wrong

- **WHEN** the command exits 2 because a required option is missing
- **THEN** the orchestrator fixes the options and runs the command again, and this doesn't count as a failed run

### Requirement: Other failures before the reviewer starts

When a failure other than a wrong command line comes before the reviewer starts, the command SHALL exit 1 and say why. That includes a problem in the configuration, a rule file that doesn't exist or can't be read, nothing to review, the reviewer's command not found, and a Python version that is too old. The orchestrator SHALL NOT rerun after such a failure or after a wrong command line: it SHALL first resolve the cause, and when it can't, tell the user.

#### Scenario: The configuration file doesn't exist

- **WHEN** the command exits 1 because it can't find the configuration file
- **THEN** the orchestrator doesn't rerun, and tells the user the reason

### Requirement: The command enforces the limit of rounds

For every round, the caller SHALL give the tier whose review this is, and which round it is. The limit for the regular tier SHALL be 2 rounds, and the limit for the high-risk tier SHALL be 5 rounds. When the round given is past the tier's limit, the command SHALL refuse to run, unless the caller states that the user has agreed to go on. With that statement, the command SHALL NOT check any longer whether the round is past the limit.

#### Scenario: Round 3 at the regular tier

- **WHEN** the caller gives round 3 at the regular tier, without stating that the user agreed to go on
- **THEN** the command doesn't start the reviewer, exits with a usage error, and says that this review should go to the user to decide

#### Scenario: The user agrees to go on

- **WHEN** the caller gives a round past the limit, and states that the user has agreed to go on
- **THEN** the command runs the round as usual

### Requirement: Round 1 reviews the whole change and later rounds only what changed

Round 1 SHALL review the whole change. The brief SHALL say which round this is. The reviewer rules that ship with the skill SHALL have the reviewer, from round 2 on, review only what changed since the last round, what those changes affect, the places that the last round's findings named, and the sources that the author cites as evidence. The reviewer doesn't review the unchanged parts again, but when it happens to see a problem there that meets the bar, it reports it all the same.

#### Scenario: Round 2

- **WHEN** the caller runs round 2 after it has fixed the findings of round 1
- **THEN** the focus lists each finding of round 1, the places that it named, and the change that answers it
- **AND** the brief says that this is round 2, and the rules that ship with the skill have the reviewer review only these changes, what they affect, and the places named

#### Scenario: A serious problem in an unchanged part

- **WHEN** in round 2, the reviewer reads an unchanged part and sees a problem there that meets the bar
- **THEN** it lists the problem as a finding all the same

### Requirement: Checking the last round's findings

The reviewer rules that ship with the skill SHALL have the reviewer, from round 2 on, check whether each finding of the last round is resolved or is disputed with good reason. In the focus, the caller SHALL list each finding of the last round with how it was handled, and the other changes since the last round.

#### Scenario: The author disputes a finding with evidence

- **WHEN** in the focus, the author disputes a finding of the last round with evidence, and the reviewer checks it and concludes that the author is right
- **THEN** the reviewer withdraws the finding

### Requirement: A regular review has at most two rounds

A regular review SHALL end when round 1 passes. When round 1 doesn't pass, the orchestrator SHALL handle its findings, and then run round 2 to check. When round 2 doesn't pass either, the orchestrator SHALL stop: it makes no more fixes and runs no more rounds, tells the user that the review hasn't passed and what is still open, and lets them decide.

#### Scenario: Round 1 passes

- **WHEN** round 1 of a regular review passes
- **THEN** the review ends, and round 2 isn't run

#### Scenario: Round 2 passes

- **WHEN** round 1 didn't pass, the orchestrator handled the findings, and round 2 passes
- **THEN** the review ends, and the result is a pass after two rounds

#### Scenario: Round 2 doesn't pass

- **WHEN** round 2 still doesn't pass
- **THEN** the orchestrator doesn't handle this round's findings, and tells the user that the review hasn't passed and what is still open

### Requirement: A high-risk review goes on until it passes

A high-risk review SHALL go on round after round until it passes, and meanwhile the orchestrator SHALL NOT ask the user whether to continue. When round 5 still doesn't pass, the orchestrator SHALL stop: it makes no more fixes and runs no more rounds, tells the user that the review hasn't passed and what is still open, and lets them decide.

#### Scenario: Round 3 passes

- **WHEN** the first two rounds of a high-risk review didn't pass, and round 3 passes
- **THEN** the review ends, and along the way the user wasn't asked whether to continue

#### Scenario: Round 5 doesn't pass

- **WHEN** round 5 still doesn't pass
- **THEN** the orchestrator doesn't handle this round's findings, and tells the user that the review hasn't passed and what is still open

### Requirement: After the user agrees to go on

When a review has reached its limit and the user agrees to go on, the orchestrator SHALL first handle the last round's findings, and then go on, numbering the rounds from the last one, with the statement that the user agreed to go on. The further rounds SHALL be at most as many as the tier's limit, or as many as the user says when they give a number. When these rounds have run and the review still hasn't passed, the orchestrator SHALL stop again and let the user decide.

#### Scenario: A regular review goes on

- **WHEN** round 2 of a regular review didn't pass, and the user agrees to go on without giving a number of rounds
- **THEN** the orchestrator handles the findings of round 2, then runs round 3, and goes up to round 4 at most
- **AND** when round 4 still doesn't pass, it stops again and hands the review to the user

#### Scenario: A high-risk review goes on

- **WHEN** round 5 of a high-risk review didn't pass, and the user agrees to 2 more rounds
- **THEN** the orchestrator handles the findings of round 5, then runs rounds 6 and 7, and stops again if the review still hasn't passed

### Requirement: Checking findings and notes after a pass

After a round passes, the orchestrator SHALL check the round's findings and notes against the change. When that turns up a problem that meets the bar, this review SHALL count as not passed, and is handled as a round that didn't pass. Otherwise, the review ends. Since nobody reviews a change made after that, the orchestrator SHALL make only the kind of change that the small tier holds, and record the other problems as known limits.

#### Scenario: A note holds a problem that meets the bar

- **WHEN** the verdict is `approve`, but as the orchestrator checks the notes, it confirms that one of them would cause data loss
- **THEN** the round is handled as one that didn't pass

#### Scenario: The notes hold only small problems

- **WHEN** the verdict is `approve`, and a note points out a comment that is wrong
- **THEN** the orchestrator may fix the comment, and the review ends there

### Requirement: Checking findings and fixing the valid ones

For a round that didn't pass and isn't at the limit yet, the orchestrator SHALL check each finding and note against the change, and needn't ask the user first. A valid one that meets the bar SHALL be fixed, and the same problem looked for in the whole change and handled along with it. A valid one below the bar SHALL be fixed in passing or recorded as a known limit.

#### Scenario: A valid finding

- **WHEN** the reviewer points out a problem that would corrupt data, and the orchestrator checks it and confirms that it is valid
- **THEN** the orchestrator fixes it, and checks whether other places in the change have the same problem

### Requirement: Findings that are wrong and notes outside the change

In a round that didn't pass and isn't at the limit yet, when a finding or note is verified to be wrong, the change SHALL stay as it is, and the evidence goes into the next round's focus. A note about something outside the change SHALL only be reported, not acted on.

#### Scenario: A finding that is wrong

- **WHEN** the orchestrator verifies that a finding is wrong
- **THEN** it doesn't change the code, and gives the evidence in the next round's focus

### Requirement: Cases that need the user's ruling

In the following cases, the orchestrator SHALL stop and ask the user, and go on as they decide: the reviewer raises again a finding that the orchestrator disputed with evidence; the reviewer still holds as blocking a problem that the orchestrator considers below the bar; or a fix needs a change to the architecture or a data structure, a new dependency, or work beyond the change's scope.

#### Scenario: A dispute still open after a round

- **WHEN** the orchestrator gave its evidence in the last round's focus, and in this round, the reviewer raises the same finding again
- **THEN** the orchestrator tells the user the reasons on both sides, and the user rules on it

#### Scenario: A fix beyond the scope

- **WHEN** the fix for a valid finding needs a new dependency
- **THEN** the orchestrator asks the user first

### Requirement: Recurring problems are fixed as a whole

When valid findings in the same part, or of the same kind, come up in three different rounds, the orchestrator SHALL re-check that whole part, or look for that kind of problem in the whole change, and then fix it as a whole. It can't change only the places that the findings named.

#### Scenario: Problems in the same file three rounds in a row

- **WHEN** in a high-risk review, each of three rounds points out a valid problem in the same file
- **THEN** the orchestrator re-checks the whole file before it fixes it

### Requirement: The review report

After a review ends, the orchestrator SHALL tell the user which agent reviewed, the model that it used and the effort that the command set, at which tier the review ran, whether it passed, how many rounds it took, what the review changed, how the disputed findings ended, which problems were recorded as known limits, which notes are about something outside the change, and the usage of each run.

#### Scenario: A review that passes after two rounds

- **WHEN** a regular review passes after two rounds
- **THEN** the report has the reviewer, the model that it used, the effort if the command set one, the tier, the pass after two rounds, the findings of round 1 and the changes that answer them, and the usage of each of the two runs with the total

### Requirement: Same-agent reviews and raw output in the report

When the reviewer and the author are the same agent, the report SHALL say that a separate session of that agent did the review. The report SHALL NOT paste the raw output of the reviews again: whether the user sees each round's review as written is set by "The user sees each round's review as written" and "When a round's review isn't shown".

#### Scenario: An agent reviews its own change

- **WHEN** the configuration's list holds only the author, and the review ends
- **THEN** the report says that the reviewer and the author are the same agent, and that a separate session of it did the review

### Requirement: The reviewer is picked from the configured list

A review SHALL be done by the agent that "Resolving the reviewer" in the configuration spec picks for the agent that made the change. The caller SHALL give the agent that made the change, and doesn't name the reviewer. The review SHALL run in a new read-only session, and the session that made the change SHALL NOT review its own change. This also holds when the agent picked is the author itself: a separate session of it then reviews.

#### Scenario: Another agent is on the list

- **WHEN** the configuration's `reviewers` is `["agy", "claude"]`, and the caller gives `claude` as the author
- **THEN** `agy` reviews

#### Scenario: The author is first on the list

- **WHEN** the configuration's `reviewers` is `["agy", "claude"]`, and the caller gives `agy` as the author
- **THEN** `claude` reviews

#### Scenario: Only the author is on the list

- **WHEN** the configuration's `reviewers` is `["claude"]`, and the caller gives `claude` as the author
- **THEN** the command runs `claude` in a separate read-only session without an interface to review, and the reviewer in the output is `claude`

#### Scenario: The author given isn't a supported agent

- **WHEN** the author that the caller gives isn't one of the supported names in the agents spec
- **THEN** the command starts no agent, and exits with a usage error

### Requirement: The brief carries the reviewer's rules

The brief SHALL carry the full text of the reviewer's rules, which say how to review. When the configuration's `[rules]` lists no `reviewer`, the brief SHALL use the rules that ship with the skill. When it lists files there, the brief SHALL use only the contents of those files, in the order listed, and the rules that ship with the skill aren't used at all.

#### Scenario: The configuration lists no reviewer rules

- **WHEN** the configuration's `[rules]` lists no `reviewer`
- **THEN** the brief has the full text of the rules that ship with the skill

#### Scenario: The configuration lists two files

- **WHEN** the configuration lists two files under `reviewer`
- **THEN** the brief has the full text of the two files, in the order listed, and not the rules that ship with the skill

### Requirement: The fixed parts of the brief

The read-only instructions, which round this is, the information on the repository and the diff, and the shape of the reply SHALL be fixed in the brief, and aren't replaced along with the reviewer's rules.

#### Scenario: The fixed parts stay when the rules are replaced

- **WHEN** the configuration lists the user's own rule files under `reviewer`
- **THEN** the brief still carries the read-only instructions, which round this is, and the shape of the reply, and still only the header's verdict line counts

### Requirement: The skill's reviewer rules on stance

The reviewer rules that ship with the skill SHALL set the following. What the author says isn't evidence, and has to be checked in the code. When there is no problem, the reviewer says so.

#### Scenario: The author says that a case is handled

- **WHEN** the focus says that some case is already handled
- **THEN** the reviewer checks it in the code, and doesn't take the statement as evidence

### Requirement: The skill's reviewer rules on what counts as a finding

The reviewer rules that ship with the skill SHALL set the following. Only a problem that this change introduces or sets off counts as a finding; a problem that was already there, and one that the focus lists as out of scope, don't. For which problems hold a change back, see "The bar in the rules that ship with the skill". Where the change breaks one of the implementer's rules, that is a finding only when the consequence meets the bar.

#### Scenario: A problem that was already there

- **WHEN** the reviewer finds a problem that was there before this change, and that this change doesn't set off either
- **THEN** it goes into the notes, and isn't a finding

#### Scenario: A broken rule without a serious consequence

- **WHEN** the change breaks one of the implementer's rules, and the consequence is below the bar
- **THEN** it goes into the notes, and doesn't affect the verdict

### Requirement: The skill's reviewer rules on giving findings

The reviewer rules that ship with the skill SHALL set the following. Each finding gives the file and line, what is wrong, and the concrete case in which it fails, and what was inferred is marked as an inference. The reviewer lists every problem that meets the bar, and names the other places with the same problem in what this round reviews. For how to review from round 2 on, see "Round 1 reviews the whole change and later rounds only what changed" and "Checking the last round's findings".

#### Scenario: The same problem in more than one place

- **WHEN** a problem that the reviewer found is also in other places in what this round reviews
- **THEN** the finding names those places too

### Requirement: Reviewing against the implementer's rules

When the configuration's `[rules]` lists files under `implementer`, the brief SHALL list these files and have the reviewer review against them as the rules that the change must follow, and the round SHALL allow the reviewer to read them. When it lists none, the brief SHALL have the reviewer review against the project's own instructions and conventions in the repository.

#### Scenario: The configuration lists implementer rules

- **WHEN** the configuration lists two files under `implementer`
- **THEN** the brief lists the two files, and the round allows the reviewer to read them

#### Scenario: The configuration lists no implementer rules

- **WHEN** the configuration's `[rules]` lists no `implementer`
- **THEN** the brief lists no file outside the repository as one that may be read, and has the reviewer review against the project's own instructions
- **AND** the brief still requires the reviewer not to read files outside the repository

### Requirement: The focus comes on standard input

The caller SHALL give the command the focus on standard input, and the brief SHALL carry it as written. When standard input holds nothing, the command SHALL exit 2 and not start the reviewer.

#### Scenario: Quotes and backticks in the focus

- **WHEN** the focus holds single quotes, double quotes, backticks, and dollar signs
- **THEN** the focus that the reviewer gets is the same, character for character, as the one that the caller wrote

#### Scenario: No focus given

- **WHEN** standard input is empty, or holds only whitespace
- **THEN** the command exits 2, and says to give the focus on standard input

### Requirement: What the focus says

The focus SHALL give the change's goal, its risky parts, what it deliberately doesn't handle, and the checks run with their results, and from round 2 on, also the changes since the last round. It SHALL NOT repeat what the reviewer's rules already set, such as the bar. When the caller names files, the focus SHALL say for each whether it is under review or only there to check the change against. When a file under review isn't newly written in this change, the focus SHALL say what changed in it.

#### Scenario: One named file under review and one only to check against

- **WHEN** the caller names a newly written design and a spec to check it against
- **THEN** the focus says that the design is under review, and that the spec is only there to check it against

#### Scenario: An existing file that changed is under review

- **WHEN** the file under review that the caller names was already there, and two of its sections changed this time
- **THEN** the focus says which two sections changed

### Requirement: The output reports usage

For every run in which the reviewer reported its usage, the command SHALL give the run's ID, its duration, and each of its token counts in one line at the end of the output, also for a run that produced no review. When the reviewer didn't report all of these numbers, the command SHALL say that there is no usage to report, and SHALL NOT estimate it. The command SHALL NOT write the usage to a file.

#### Scenario: A round that passes

- **WHEN** a round passes, and the reviewer reported its usage
- **THEN** the last line of the output is the run's ID, its duration, and each of its token counts

#### Scenario: The response isn't a review

- **WHEN** the reviewer gave a response, but without a verdict in it, and it reported its usage
- **THEN** the command still prints the line on usage, and then exits 1

#### Scenario: The agent doesn't report its usage

- **WHEN** one of the token counts is missing from the reviewer's output
- **THEN** the command says that this run has no usage to report, and doesn't estimate it

#### Scenario: No file records the usage after a run

- **WHEN** a round ends
- **THEN** the command hasn't created or changed any file that records usage

### Requirement: The change's own tier picks the model and effort

The model and effort that the reviewer uses in a round SHALL be picked from the configuration by the change's own tier, as "Pair for the high-risk tier" in the configuration spec says.

#### Scenario: The configuration has no pair of its own for high-risk changes

- **WHEN** the caller runs a round at the high-risk tier, and the configuration has no high-risk table for the reviewer
- **THEN** the reviewer uses the configuration's model and effort for regular changes

### Requirement: Where the change's own tier comes from

When the caller doesn't give the change's own tier separately, it SHALL be the tier given for this review. When the caller does, the model and effort SHALL be picked by the tier given separately, and the limit of rounds still goes by the tier given for this review. When a small change is sent for review, its own tier SHALL count as regular. The command SHALL NOT judge the tier itself from the contents of the diff.

#### Scenario: A regular review

- **WHEN** the caller runs a round at the regular tier, without giving the change's own tier separately
- **THEN** the reviewer uses the configuration's model and effort for regular changes

#### Scenario: A high-risk review

- **WHEN** the caller runs a round at the high-risk tier, without giving the change's own tier separately
- **THEN** the reviewer uses the configuration's model and effort for high-risk changes

#### Scenario: A regular change gets the high-risk review

- **WHEN** the caller runs a round at the high-risk tier, and gives the change's own tier separately as regular
- **THEN** the limit is 5 rounds, and the reviewer uses the configuration's model and effort for regular changes

### Requirement: Naming a model or an effort for one run

The caller SHALL be able to name a model for one run, and also an effort. What it names SHALL take precedence over what the configuration gives for the tier, and applies to that run only. The orchestrator SHALL name one only when the user asks for it. When the effort named isn't one of the levels that the reviewer's adapter accepts, or that adapter takes no effort, the command SHALL NOT start the reviewer, and exits with a usage error, as "A wrong command line" says.

#### Scenario: The user asks for max this time

- **WHEN** the user asks for `max` for this review, and the reviewer is `claude`
- **THEN** the orchestrator names `max` in the command, the round runs at `max`, and the model is still the one that the configuration gives for the tier

#### Scenario: The user doesn't ask

- **WHEN** the user hasn't asked for another model or effort
- **THEN** the orchestrator names none, and the round uses what the configuration gives for the tier

#### Scenario: The reviewer's adapter takes no effort

- **WHEN** the caller names an effort, and the reviewer picked is `agy`
- **THEN** the command doesn't start the reviewer, exits with a usage error, and says that wissel sets no effort for `agy`

#### Scenario: The effort named isn't a level that the adapter accepts

- **WHEN** the effort that the caller names isn't one of the levels that the adapter for `claude` accepts, and the reviewer picked is `claude`
- **THEN** the command doesn't start the reviewer, exits with a usage error, and lists the levels that the adapter for `claude` accepts

### Requirement: What a handoff says about the review and its runs

When a review hasn't ended and the work has to go to another session, the orchestrator SHALL write down in the handoff what the session that takes over needs to go on with the review and to give the report at the end. On the review and its runs, that is the tier passed to the command, and the scope of the review; any model or effort that the user named for this review, and which reviewer it was named for; and the round, the reviewer, the verdict, and the usage of every run, failed runs included.

#### Scenario: A handoff between two rounds

- **WHEN** round 1 of a high-risk review didn't pass, and the orchestrator has handled the findings but hasn't sent round 2 yet when the work has to go to another session
- **THEN** the handoff has the tier, the starting commit, the reviewer, verdict, and usage of round 1, and each finding with the result of handling it; the session that takes over sends round 2, and writes the focus's item on what changed since the last round from the handoff

#### Scenario: The handoff skill isn't installed

- **WHEN** the agent that the orchestrator runs in doesn't have `wissel-handoff` installed, and the user has it hand a half-done review to the next session
- **THEN** it still writes down this content, in the place that the user or the project uses to hand work over

### Requirement: What a handoff says about the findings

When a review hasn't ended and the work has to go to another session, the orchestrator SHALL also write down in the handoff, for each round's findings, the part of the change that each one is in, its kind, and how it was handled, and also the notes about something outside the change; and for each finding of the last round, the places that it named and the result of handling it.

#### Scenario: A handoff after three rounds

- **WHEN** a high-risk review has finished round 3 and hasn't passed yet, and the work has to go to another session
- **THEN** the handoff has, for each of the three rounds, the reviewer, the verdict, the usage, which part the findings are in, and how they were handled; in its report at the end, the session that takes over can account for every round, and it can tell whether problems in the same part have already been pointed out in three rounds

### Requirement: What a handoff says about the focus and the agreed rounds

When a review hasn't ended and the work has to go to another session, the orchestrator SHALL also write down in the handoff the items of the focus other than "Since the last round", and, when the user agreed to go past the limit, the round that they agreed to go up to.

#### Scenario: The user agreed to go past the limit

- **WHEN** after round 5, the user agreed to go on up to round 8, and after round 6, the work went to another session
- **THEN** the handoff says that the user agreed to go up to round 8; the session that takes over stops if the review still hasn't passed at round 8, and the user decides

### Requirement: Taking over a review

The session that takes over a review SHALL go on numbering the rounds from the last one, and SHALL NOT start again at round 1. When the reviewer is now another agent, that session SHALL NOT pass it the model or effort that was named for the earlier one, and SHALL tell the user.

#### Scenario: Another agent takes over

- **WHEN** the user named a model for the reviewer Antigravity CLI, the session that takes over is in Antigravity CLI, and the reviewer has changed to Claude Code as the configuration says
- **THEN** the session that takes over doesn't pass that model to Claude Code, and tells the user

### Requirement: A handoff while a round is still running

When a round is still running and the work has to go to another session, the orchestrator SHALL wait for the round's result before it hands over. When it stops the round instead, it SHALL write in the handoff that this round doesn't count.

#### Scenario: A round is still running

- **WHEN** a round is still running when the work has to be handed over, and the orchestrator can't wait and stops it
- **THEN** the handoff says that this round was stopped and doesn't count; the session that takes over reruns it with the same round number

### Requirement: The body of a review is in the configured language

The brief SHALL require the reviewer to write the body of the review in the language that "Reply language" in the configuration spec sets, which is English when none is configured. The brief SHALL also require the verdict on the first line and the two headings `## Findings` and `## Notes` to be written exactly as the brief gives them, whatever the language.

#### Scenario: A language is configured

- **WHEN** the configuration has `language = "Simplified Chinese"` in `[reply]`, and the caller runs a round
- **THEN** the brief requires the reviewer to write the body in `Simplified Chinese`
- **AND** the brief requires the verdict line and the two headings to be written exactly as given

#### Scenario: No language is configured

- **WHEN** the configuration has no `[reply]` table, and the caller runs a round
- **THEN** the brief requires the reviewer to write the body in English

#### Scenario: The reviewer translates the verdict line too

- **WHEN** the first line of the reviewer's response is `结论：通过`, which isn't one of the two verdicts that the brief gives
- **THEN** the round is handled as "A run that produces no review counts as failed" and "Rerunning a failed run" say, and doesn't count as a pass

### Requirement: The brief prevails on the reply's language

What the brief requires on the language of the review, its verdict line, and its headings SHALL be fixed in the brief: when the reviewer's rules say otherwise about the language of the reply, the brief SHALL say that the brief prevails.

#### Scenario: A rule file asks for another language

- **WHEN** a rule file that the configuration lists under `reviewer` asks for replies in French, and `[reply]` says `Simplified Chinese`
- **THEN** the brief still requires `Simplified Chinese`, and says that the brief prevails on the language and the format of the reply

### Requirement: The command's own output doesn't follow the configured language

What the command prints itself, including the four-line header, the line on usage, and the error messages, SHALL NOT change with the language that the configuration sets.

#### Scenario: A round with a body in Chinese passes

- **WHEN** the first line of the reviewer's response is `Verdict: approve`, and the body under it is in Chinese
- **THEN** the command exits 0, the four-line header of the output is still in English, and the verdict line is `Verdict: approve`

### Requirement: The user sees each round's review as written

After each run that produced a round's review, the orchestrator SHALL first show the user the `## Findings` and `## Notes` that the reviewer wrote, exactly as written and in full, and say which round this is, which agent reviewed, and the verdict, and only then handle the round's findings. It SHALL NOT replace the original with a paraphrase, a translation, or a shortened version. The same goes for a round that passes.

#### Scenario: A round that passes has no findings

- **WHEN** a round passes, and `None.` is under both `## Findings` and `## Notes`
- **THEN** the orchestrator shows the user these two sections as written all the same

#### Scenario: The body and the conversation are in different languages

- **WHEN** the body of the review is in English, and the user and the orchestrator talk in Chinese
- **THEN** the original that is shown is still in English, and the orchestrator says in Chinese how it handles the findings

### Requirement: Going on after a round's review is shown

After the orchestrator has handled a round that didn't pass, and before it sends the next round, it SHALL tell the user how it handled each finding and note. Showing the user the original of a review isn't asking them a question: the orchestrator SHALL NOT stop there to wait for an answer from the user.

#### Scenario: Round 1 doesn't pass

- **WHEN** the verdict of round 1 of a regular review is `needs-attention`, and the reviewer wrote two findings and one note
- **THEN** the orchestrator first shows the user this round's `## Findings` and `## Notes` as written, and says that this is round 1, which agent reviewed, and that the verdict is `needs-attention`
- **AND** it handles these findings without waiting for an answer from the user, then tells the user how it handled each item, and then sends round 2

#### Scenario: A high-risk review goes on round after round

- **WHEN** a high-risk review passes only in round 3
- **THEN** the user was shown the original of each of the three rounds after that round, and showing it didn't make the orchestrator stop to ask the user whether to continue

### Requirement: When a round's review isn't shown

When the setting in "Whether the user sees the reviewer's replies as written" in the configuration spec is `false`, the orchestrator SHALL NOT paste the original of each round, and only reports after the review ends, as "The review report" says. A run that produced no review isn't covered by "The user sees each round's review as written", and is handled as "Rerunning a failed run" says.

#### Scenario: The configuration turns it off

- **WHEN** the configuration has `show = false` in `[reply]`, and a round ends
- **THEN** the orchestrator doesn't show the original of this round, and reports after the review ends, as "The review report" says

#### Scenario: The run produced no review

- **WHEN** the command exits 1, and before it exited, it printed, quoted, a response that isn't a review
- **THEN** the orchestrator doesn't show the user this response as the original of a round, and handles the run as "Rerunning a failed run" says

### Requirement: The reviewer's two time limits

The command SHALL give the reviewer an idle time limit of 1800 seconds without output and a total time limit of 3600 seconds (for the two, see "Time limits" in the agents spec), and SHALL accept `--idle-timeout` and `--timeout`, each of which gives this run another limit as a positive number of seconds. When the value given isn't a positive number, the command SHALL exit 2 and not start the reviewer.

#### Scenario: No other limits given

- **WHEN** the command line has neither `--idle-timeout` nor `--timeout`
- **THEN** the reviewer's idle time limit is 1800 seconds, and its total time limit is 3600 seconds

#### Scenario: Other limits for this run

- **WHEN** the command line has `--idle-timeout 600 --timeout 7200`
- **THEN** for this run, the reviewer's idle time limit is 600 seconds, and its total time limit is 7200 seconds

#### Scenario: A limit that isn't a positive number

- **WHEN** the command line has `--idle-timeout 0`
- **THEN** the command exits 2, and doesn't start the reviewer

### Requirement: Status lines while the reviewer runs

While the reviewer runs, the command SHALL first print a line on standard error that says which agent the reviewer is and gives the two time limits, and then a line a minute that says how long the reviewer has run, and how long ago it last printed anything or that it has printed nothing yet. These lines SHALL NOT appear on standard output: standard output still starts with the four lines that "Only the header's verdict line counts" sets.

#### Scenario: A review has run for over three minutes

- **WHEN** the reviewer has run for a little over three minutes, and hasn't ended yet
- **THEN** standard error has the opening line and three status lines, and standard output has nothing yet

#### Scenario: The reviewer has printed nothing yet

- **WHEN** the reviewer has run for over a minute, and has printed nothing since it started
- **THEN** that status line says how long the reviewer has run, and that it has printed nothing yet

### Requirement: Telling the user how a review is going

When the user asks how the review is going, the orchestrator SHALL tell them the most recent line that it can get of those in "Status lines while the reviewer runs": an agent that can read the command's output so far reads it, and an agent that gets output only from the results of its waits uses the most recent line that it already has.

#### Scenario: The user asks how it is going partway through

- **WHEN** a round is still running, the user asks how it is going, and the orchestrator is an agent that can read the command's output so far
- **THEN** the orchestrator reads the lines that the command has printed so far, and tells the user how long the review has run and when the reviewer last printed anything

#### Scenario: The user asks within the first minute

- **WHEN** a round started less than a minute ago, and the user asks how it is going
- **THEN** the orchestrator tells the user that the reviewer started moments ago, and that there is no other status yet

#### Scenario: The user asks while Codex CLI waits

- **WHEN** Codex CLI is the orchestrator and is waiting for a round, and the user asks how it is going
- **THEN** it tells the user the most recent line in the results that it already has, which is a status line, or, while there is none, the line that the command printed when it started the reviewer; it then goes on waiting until the command ends, and still gets this round's review whole

### Requirement: Waiting for the command to end

When the user hasn't asked how the review is going, the orchestrator SHALL only wait for the command to end, and SHALL NOT read the command's output to see the status. An agent whose waits bring output back by themselves waits as usual.

#### Scenario: The user doesn't ask

- **WHEN** a round is still running, and the user hasn't asked how it is going
- **THEN** the orchestrator waits for the command to end, as its own agent's reference says, and doesn't read the command's output to see the status

### Requirement: Naming files for a round

The caller SHALL be able to name files for a round, one at a time, and more than one. A path SHALL be an absolute path, or relative to the directory that the reviewer runs in: in a repository, that is the root of the repository, and outside one, the directory that the command runs in.

#### Scenario: Naming a file outside the repository

- **WHEN** the caller names a file outside the repository by its absolute path
- **THEN** the brief has its whole text

#### Scenario: A relative path starts from the root of the repository

- **WHEN** the command runs in a subdirectory of the repository, and the caller names a relative path
- **THEN** the command looks for the file from the root of the repository

### Requirement: Named files go into the brief

The command SHALL read the whole text of each named file as it is at that moment, and write it into the brief in the order named, after the diff. Each file SHALL be labeled with the path that the caller gave, and each line SHALL carry its line number in the file. The command SHALL NOT tell apart which files are under review and which are only there to check the change against, and SHALL NOT leave out a file because it is already in the diff.

#### Scenario: Naming a file that git ignores

- **WHEN** the caller names a file in the repository that `.gitignore` ignores
- **THEN** the brief has its whole text, labeled with the path that the caller gave

#### Scenario: A path through a symbolic link that leads outside the repository

- **WHEN** the path that the caller names goes through a symbolic link in the repository that leads outside it
- **THEN** the command reads the file's whole text and writes it into the brief as for an ordinary path, without any other handling

#### Scenario: Naming two files

- **WHEN** the caller names two files, one after the other
- **THEN** the brief has the whole text of the two files in that order, each labeled with its path, with a line number on every line

#### Scenario: The file is already in the diff

- **WHEN** the file that the caller names is a new, untracked file in the working tree, and the diff already has all of its content
- **THEN** the brief still has its whole text after the diff

#### Scenario: Round 2

- **WHEN** the caller changed a named file, and runs round 2 with the same options
- **THEN** the brief has the whole text of the file as it is after the change

### Requirement: The brief says which named files are under review

A brief with named files SHALL list the paths of these files, and SHALL tell the reviewer the following: the focus says whether each file is under review or only there to check the change against, and a file that the focus doesn't mention counts as under review; and a file under review comes without a comparison of old and new, the focus says what changed in it, and where the focus doesn't, the whole file counts as new.

#### Scenario: The focus doesn't mention one of the files

- **WHEN** the caller names two files, and the focus says only of one of them that it is only there to check the change against
- **THEN** the instructions in the brief have the reviewer take the other one as under review, and all of it as new

### Requirement: The brief says how to read the named files

A brief with named files SHALL also tell the reviewer the following: what the reviewer's rules say about the diff and the change holds for the files under review too; the line numbers aren't part of the file; and the whole text is already in the brief, so the reviewer isn't to read these files again.

#### Scenario: Files are named

- **WHEN** the caller names two files
- **THEN** the brief lists the two paths, and carries every one of the preceding instructions

### Requirement: The instructions on named files are fixed in the brief

What the brief tells the reviewer by "The brief says which named files are under review" and "The brief says how to read the named files" SHALL be fixed in the brief, and isn't replaced along with the rules. When no file is named, the brief SHALL NOT carry these instructions.

#### Scenario: The reviewer's rules are replaced

- **WHEN** the configuration lists the user's own rule files under `reviewer`, and the caller names files
- **THEN** the brief still carries these instructions

#### Scenario: No file is named

- **WHEN** the caller names no files
- **THEN** the brief has neither these instructions nor the whole text of any file

### Requirement: No review when a named file can't be used

When a named file doesn't exist, can't be read, is a directory or something else that isn't a regular file, isn't UTF-8 text, or has no content apart from whitespace, the command SHALL NOT start the reviewer, and SHALL exit 1 and say which file it is and why. For a directory, it SHALL say to name the files in it one by one. When the path named is empty, the command SHALL exit 2.

#### Scenario: The file doesn't exist

- **WHEN** there is no file at the path that the caller names
- **THEN** the command doesn't start the reviewer, exits 1, and says which path it is and why

#### Scenario: A directory is named

- **WHEN** the path that the caller names is a directory
- **THEN** the command doesn't start the reviewer, exits 1, and says to name the files in it one by one

#### Scenario: Not UTF-8 text

- **WHEN** the file that the caller names isn't UTF-8 text, for example an image
- **THEN** the command doesn't start the reviewer, exits 1, and says that the file is not UTF-8 text

#### Scenario: The file is empty

- **WHEN** the file that the caller names is empty, or holds only whitespace
- **THEN** the command doesn't start the reviewer, exits 1, and says that the file is empty

#### Scenario: The path is empty

- **WHEN** the caller passes an empty value to the option that names a file
- **THEN** the command exits 2, and doesn't start the reviewer

### Requirement: Naming a file doesn't widen what the reviewer can read

Naming a file SHALL NOT change what the reviewer can read in the round. A named file SHALL reach the reviewer only through the brief, and the command SHALL NOT list it among the files outside the run's directory that may be read. What the reviewer can read SHALL still be only the files in the run's directory and the configuration's `implementer` rule files.

#### Scenario: A file outside the repository is named

- **WHEN** the caller names a file outside the repository, and the configuration's `[rules]` lists no `implementer`
- **THEN** the round allows the reviewer to read no file outside the repository, and the read-only instructions in the brief still require it not to read files outside the repository
- **AND** the content of this file is only in the brief

### Requirement: Reviews outside a git repository

When the command runs in a directory outside a git repository and the caller names files, the round SHALL run as usual: there is no diff, and the reviewer SHALL run in that directory, which is the one that the caller points the command at, or else the current one. The brief SHALL say that this directory isn't in a git repository, and that this round has no diff. Where this spec speaks elsewhere of files in the repository or outside it, that SHALL then mean files in this directory or outside it.

#### Scenario: Outside a repository with a named file

- **WHEN** the command runs in a directory that isn't a git repository, and the caller names a file in this directory
- **THEN** the command starts the reviewer, and the reviewer runs in this directory
- **AND** the brief says that this directory isn't in a git repository and that there is no diff, and carries the file's whole text

#### Scenario: The read-only boundary goes by the directory

- **WHEN** a round runs in a directory that isn't a git repository
- **THEN** the read-only instructions in the brief require the reviewer not to read files outside this directory that aren't listed

### Requirement: What can't be reviewed outside a git repository

When the directory that the command runs in isn't in a git repository and no file is named, the command SHALL NOT start the reviewer, and SHALL exit 1 and say to send what is under review by naming files. When a base or paths are given outside a repository, the command SHALL NOT start the reviewer, and SHALL exit 1 and say that these two work only in a git repository.

#### Scenario: No file is named

- **WHEN** the command runs in a directory that isn't a git repository, and the caller names no files
- **THEN** the command doesn't start the reviewer, exits 1, and says to name the files to review

#### Scenario: A base is given

- **WHEN** the command runs in a directory that isn't a git repository, and the caller names a file and also gives a base
- **THEN** the command doesn't start the reviewer, exits 1, and says that a base works only in a git repository

### Requirement: A git error doesn't count as being outside a repository

Only when git reports that the directory that the command runs in isn't in a repository SHALL the command treat it as outside one. When git can't be run or reports another error, the command SHALL exit 1 and say why, and SHALL NOT go on with the review as if the directory were outside a repository.

#### Scenario: Git reports another error

- **WHEN** the caller names a file, and the directory that the command runs in is in a repository that git can't open, for example because the directory that its `.git` points to is gone
- **THEN** the command doesn't start the reviewer, exits 1, and gives git's error message

#### Scenario: An environment variable points the repository to a place that doesn't exist

- **WHEN** the caller names a file, and `GIT_DIR` in the environment points to a path that doesn't exist
- **THEN** the command doesn't start the reviewer, exits 1, gives git's error message, and doesn't treat the directory as outside a repository

#### Scenario: No git on the machine

- **WHEN** the caller names a file, and the `git` command can't be found on the machine
- **THEN** the command doesn't start the reviewer, exits 1, and says that it can't run git

### Requirement: What can't be read to check the change against goes into the notes

The brief SHALL require the following of the reviewer: when something that it needs to check the change against, such as a spec or a file that the focus mentions, is neither in the brief nor readable in this round, it says in the notes what it couldn't read, and doesn't guess at the content. This requirement SHALL be fixed in the brief, is there in every round, and isn't replaced along with the rules.

#### Scenario: A spec that the focus mentions can't be read

- **WHEN** the focus says that the change must conform to a spec, the spec wasn't named as a file, and the reviewer can't read it either
- **THEN** as the brief requires, the reviewer says in the notes that it couldn't read this spec

#### Scenario: The reviewer's rules are replaced

- **WHEN** the configuration lists the user's own rule files under `reviewer`
- **THEN** the brief still carries this requirement

### Requirement: The target line gives the named files

The line on the target at the start of the output SHALL give each file that the caller named. When the round has no diff, this line SHALL say that there are no changes since the starting commit. Outside a git repository, it SHALL say that this is not a git repository. When no file is named, this line SHALL be the same as without this option.

#### Scenario: A diff and named files

- **WHEN** a round has both a diff and named files
- **THEN** this line has the name of the repository, the commit that the diff starts from, and each named file

#### Scenario: No changes in the repository

- **WHEN** a round runs in a repository, the diff is empty, and the caller named files
- **THEN** this line says that there are no changes since the starting commit, and gives each named file

#### Scenario: Outside a git repository

- **WHEN** a round runs in a directory that isn't a git repository
- **THEN** this line has the name of the directory, says that it is not a git repository, and gives each named file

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
