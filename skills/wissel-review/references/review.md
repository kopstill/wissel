# Running a review

A review has the reviewer read a design or a change in a separate session that may only read, and give a verdict. The reviewer is the first agent on the list in the user's configuration that isn't you, or a separate session of your own agent when the list holds only you. Every round runs through `scripts/review.py`, whichever agent reviews. A round passes only when the command exits 0 and the header it prints reads `Verdict: approve`. Only findings that meet the bar in the reviewer's rules hold a change back. The tier of the review, regular or high-risk, sets its limit of rounds, as the stations in [SKILL.md](../SKILL.md) say.

## The reviewer's rules

The command puts the reviewer's rules into every round's brief. They say how to review, and they set the bar: which problems hold a change back, while everything else is a note. Read them before the first round, because you check and handle the findings against the same bar. They are the files that the user's configuration lists under `reviewer` in `[rules]`, or [rules/reviewer.md](../rules/reviewer.md) in this skill when it lists none. [SKILL.md](../SKILL.md) says where the configuration is.

## Before the first round

Check the change yourself for what the reviewer will look for: failure paths and edge cases in code; contradictions, ambiguity, broken references, and claims stronger than their evidence in rules and docs. The first round is the only one that reads the whole change: a problem you could have caught costs a round, and one the reviewer misses there may not be looked at again.

## Run a round

Run the command from the repository under review, and give it the focus on standard input in a quoted here-document, shaped as [The focus](#the-focus) says:

```bash
python3 <this skill's directory>/scripts/review.py --author <your name> --tier <regular|high-risk> --round <n> <<'WISSEL_FOCUS'
Goal: ...
WISSEL_FOCUS
```

- Quote the marker, as in `<<'WISSEL_FOCUS'`: the shell then passes the focus as you wrote it, with its quotes, backticks, and dollar signs. If a whole line of the focus is the same as the marker, use another marker.
- `--author` is the name that your agent's reference gives. The command reads the user's configuration and picks the reviewer from its list.
- `--tier` is the tier whose review this is: the change's tier, or the one that the project's stricter rules call for, as SKILL.md says. It sets the review's limit of rounds. `--round` counts from 1.
- The reviewer's model and effort come from the user's configuration, by the change's own tier, which the command takes to be `--tier`. When the project's stricter rules give the high-risk review to a change that isn't high-risk itself, also pass `--change-tier regular`: the review keeps the high-risk limit of rounds, and the reviewer runs with the model and effort for a regular change.
- A round takes minutes. The command stops the reviewer when it has printed nothing for `--idle-timeout` seconds, 1800 unless you pass another, or when the round has run for `--timeout` seconds, 3600 unless you pass another. A reviewer that is stopped gave no review, so the run failed, as [When a run fails](#when-a-run-fails) says. Run the command the way your agent's reference says. The command reaches the network, and the reviewer that it starts writes its own files outside the repository; if your agent can't run such a command for that long, ask the user before the first round.
- While the reviewer runs, the command prints a line a minute on standard error that says how long the round has run and how long ago the reviewer last printed anything, or that it has printed nothing yet, such as `review: agy has run for 12 min; its last output came 3 min ago`. A reviewer prints nothing while its model thinks, which can take ten minutes or more, so a long gap alone isn't a failure: the command stops a reviewer whose gap reaches `--idle-timeout`. When the user asks how the review is going, read the command's output so far the way your agent's reference says, and tell them what the last of those lines says; in the first minute, there is only the line that the command prints when it starts the reviewer. Don't read it otherwise: wait for the command to end.
- Pass `--model` or `--effort` only when the user asks for a model or an effort for this run; either one applies to this run only. The command refuses, with exit 2, an `--effort` that it doesn't set for the reviewer. It sets none for Antigravity CLI, whose level is part of the model's name.
- The command needs Python 3.11 or later. With an older `python3`, it says which version it needs and exits 1; tell the user.
- The reviewer gets one diff, from a commit to the working tree, and reads the files as they stand in the working tree. By default the commit is `HEAD`, so the diff is every uncommitted change, untracked files included and ignored files left out. For work already committed on a branch, pass `--base <ref>`: the diff then starts where the branch left `<ref>`. If the working tree holds changes that aren't under review, such as the user's own work in progress, name what is under review with `--path <path>`, relative to the repository root, once for each file or directory.
- The diff leaves out a file that git ignores and a file outside the repository, which includes one behind a symbolic link that leads out of it. The reviewer can read the first in the repository, but not the second. To give the reviewer such a file, pass `--file <path>`, once for each file, with an absolute path or one relative to the repository root: the command puts the file's whole text into the brief, after the diff, each line with its number. Name a file when it is under review and the diff doesn't carry it, or when the reviewer has to check the change against it, as against a spec, and can't read it. The command doesn't tell those two apart: your focus does, as [The focus](#the-focus) says. With a file named, the command also runs when the working tree holds no changes: the round then has no diff.
- Name only what the review needs. Everything you name goes into the brief in full, and so to the model service behind the reviewer: don't name a file that holds credentials, or anything else that the user wouldn't send there. Name single files, since the command refuses a directory. Leave out a file that the diff carries, and one that isn't under review and that the reviewer can read in the repository. For a long file in which only a few passages changed, quote those passages in the focus instead of naming the file.
- `-C <directory>` points the command at a directory other than the one you are in. Outside a git repository there is no diff, so name every file under review with `--file`; a relative path then starts from the directory that `-C` names, or from the current one without it. The reviewer runs in that directory and can read every file in it, so run the command in the directory that holds what is under review, not in a wider one such as the home directory. `--base` and `--path` work only in a repository. The command still needs git, to ask it whether the directory is in a repository.
- A later round gets the same diff and the same named files as the first, with your fixes in them, so pass the same `--file` options in every round. The brief says which round it is, and the focus's `Since the last round` line tells the reviewer what changed since the last one.

The command's standard output starts with a four-line header: `# Review`, `Reviewer: <agent>, <model>`, `Target:`, and `Verdict: approve` or `Verdict: needs-attention`. The `Reviewer:` line ends with `, effort <level>` when the command set an effort for the reviewer. The review follows, as `## Findings` and `## Notes`, and then a line on what the run used. A `Verdict:` line anywhere other than the header doesn't count. When the command says on stderr that it has no usage to report, tell the user so, and don't work the numbers out another way. The status lines are on standard error, so where your agent gives you both streams as one, they come before the header.

## The focus

```text
Goal: <what the change is for>
Files (when you pass `--file`): <for each file, whether it is under review or only there to check the change against; for a file under review that isn't new, what changed in it>
Scrutinize: <the risky parts>
Out of scope: <what the change deliberately doesn't handle, and why; or none>
Checks run: <the tests and checks you ran, and their results>
Since the last round (round 2 on): <each finding of the last round, the places it named, and the change that answers it, or your evidence if you dispute it; every other change since the last round; where else you fixed the same problem>
```

- Leave out what the reviewer's rules already say, such as which problems hold a change back.
- Fill in `Out of scope` from the first round. Without it, a reviewer keeps raising narrower edge cases, and the change grows past what it needs. List what the change deliberately leaves alone, such as cases the user accepted as limits. Treat a finding inside those bounds as a disputed finding, with the bound as your evidence, instead of widening the change. If where the bounds lie is a judgment call that the user hasn't made, ask them.
- The reviewer's run may only read, so it can't run your checks. Under `Checks run`, give the results and say that the checks needn't be rerun; the reviewer still reads the tests themselves.
- For a file that you name with `--file`, the reviewer has its text and nothing to compare it with. Under `Files`, say for each one whether it is under review or only there to check the change against: the reviewer takes a file that you don't mention as under review. For a file under review that you changed and didn't write new, say what changed, by section or by line: otherwise the reviewer takes the whole file as new, and reports what was already there as part of the change.
- Outside the repository, the reviewer can read only the implementer's rule files that the user's configuration lists and, when it is Codex CLI, some system files. It can't read anything else there, not even through a symbolic link in the repository, and with Antigravity CLI such a read ends the run without a review. When part of the working tree lies outside the repository, say on a line of its own in the focus which part that is, and tell the reviewer not to open files there; name with `--file` what it needs from there. Don't put this under `Out of scope`: what you name from there may be under review.

## When a run fails

- **Exit 2**: the command line was wrong, such as a missing option, an author that has no adapter, a round past the tier's limit, an effort that the command doesn't set for the reviewer, or no focus on standard input. Fix the command and run it again; this isn't a failed run. For a round past the limit, the fix is to ask the user, as [Limits](#limits) says.
- **Exit 1 before the reviewer ran**: a problem in the configuration, whose message starts with the configuration file's path; a rule file that can't be read, or reviewer rules that aren't UTF-8 text; nothing to review, which is no diff and no file named; a file named with `--file` that the command can't use; `--base` or `--path` outside a git repository; git that can't be run, or an error from it; the reviewer's command not found, or a settings file of its own that can't be read or used; a reviewer that wissel runs only on another operating system; a directory or a file that wissel can't give the reviewer to read, because of a character in its path; or Python older than 3.11. Don't rerun: fix the cause if it is yours to fix, and tell the user otherwise.
- **Exit 1, brief too long**: the command refused the brief before it started the reviewer, and the message gives the brief's length and the longest that the reviewer takes. Running the command again as it is fails the same way. If the brief names a file that the review can do without, as [Run a round](#run-a-round) says about naming only what the review needs, leave that file out and run the round again. Otherwise leave nothing out to make the brief fit: tell the user both lengths, and let them decide how the change gets reviewed, for example in several reviews that each name some of the changed paths with `--path`, each one a review of its own, or by another agent, which takes a change to the configuration.
- **Exit 1, read-only boundary**: when the reason on stderr says that the read-only boundary didn't hold and not to rerun, don't rerun, and tell the user right away. The command shows nothing that the reviewer wrote.
- **Any other exit 1**: the reviewer ran and gave no usable review. The command prints `review: <the reason>` on stderr, and when the reviewer wrote something that isn't a review, it prints that first, quoted. Bring the round's target, focus, and checks up to date, run it once more with the same `--round`, and if it fails again, tell the user the error. A failed run doesn't count as a round.
- A command that your agent refused to start, for example because a permission or a sandbox escalation was denied, is for the user to settle: tell them instead of trying again.

## Limits

- A regular review ends when its first round passes. When it doesn't, handle the findings and run the next round to check the fixes. When the last round that the tier's limit allows doesn't pass, stop.
- A high-risk review goes on round after round until one passes, without asking the user whether to continue. When the last round that the tier's limit allows doesn't pass, stop.
- When you stop, don't fix or dispute that round's findings, and don't start another round. Tell the user that the review hasn't passed and what is still open, and let them decide.
- The command refuses, with exit 2, a round past the tier's limit unless `--extended` says that the user agreed to go on. When the user agrees, first handle the last round's findings as [After each round](#after-each-round) says, following any ruling they gave. Then go on numbering the rounds from the last one, each with `--extended`, for at most as many more rounds as the tier's limit, or as many as the user says. When those rounds end without a pass, stop again and let the user decide. With `--extended`, the command no longer checks the limit, so keep count yourself.

## After each round

First, show the user the round's review. Say which round it was, who reviewed, and the verdict, then give the `## Findings` and `## Notes` sections exactly as the command printed them, in full and set apart from your own words, for example as a block quote. Don't summarize, translate, shorten, or reorder them, and show them even when both say `None.`. Do this for every round, before you handle its findings. Showing the review isn't a question: don't wait for an answer, and go on as this section and [Limits](#limits) say. A reply without a tool call ends your turn, so when the round leaves work to do, show the review in the same reply as the first tool call for that work, such as reading a file that a finding names.

A failed run has no review to show. When the `[reply]` table in the user's configuration sets `show = false`, leave out both showing the reviews and telling the user how you handled each round: the user then hears about the rounds only in the report.

- **Passed**: check the round's findings and notes against the change. If that turns up a problem in the change that meets the bar in the reviewer's rules, the round hasn't passed after all: handle it as a round that didn't pass. Otherwise the review is done. Since a fix made now won't be reviewed, make one only if it is the kind of change that the small tier holds, such as a typo or a comment, and it stays within the change; rerun the checks it affects. Record the other problems as known limits, and report a finding or note about anything outside the change instead of acting on it.
- **Not passed, and the limit allows another round**: check every finding and note against the change, without asking the user first, and handle each as below. Then rerun the tests and checks whose inputs have changed. Tell the user how you handled each finding and note, and in the same reply start the next round, whose focus lists under `Since the last round` each finding with the places it named and how you answered it, and every other change since the last round.
  - A valid finding that meets the bar: fix it, and search the whole change for the same problem, since a reviewer usually cites only one place.
  - A valid finding below the bar: fix it if that is cheap and stays within the change, or record it as a known limit. Either way, say in the next focus that it doesn't block, and why.
  - A finding you have verified to be wrong: leave the change as it is, and put your evidence in the next focus.
  - A note about something outside the change: report it, and don't act on it.
  - Valid findings in the same part of the change, or of the same kind, in three different rounds: re-check that whole part, or every place in the change where that kind could occur, and fix them as a whole rather than at the cited places.
- **Not passed, at the limit**: stop, as [Limits](#limits) says.

Stop and ask the user, and go on as they decide, when:

- the reviewer raises again a finding that you disputed with evidence;
- the reviewer still holds as blocking a finding that you said doesn't meet the bar;
- a fix needs a change to the architecture or a data structure, a new dependency, or work beyond the change's scope.

## When the work moves to another session

When a review hasn't ended and the work has to go on in another session, that session has only what you write down. It has to run the next round, handle the findings of later rounds as above, and write the report. So write down what those need, where your handoffs go: as the `wissel-handoff` skill says if you have it, and otherwise where the user or the project hands work over.

- **The command's options**: `--tier`, and `--change-tier` if you passed it; `--base`, or when you passed none, the commit that `HEAD` was at; and `--path`, `--file`, and `-C`, as you passed them. Any `--model` or `--effort` that the user asked for in this review, and which reviewer it was for.
- **Each run, failed ones included**: its round, the header's `Reviewer:` line, its verdict, and the line on what it used, as the command printed them. A failed run has no `Reviewer:` line or verdict: write the error it reported, and any usage it printed. The report gives each run's reviewer, model, and usage.
- **Each round's findings**: the part of the change that each one is in and its kind, and how you handled it: what you changed, how a dispute ended, and which you recorded as known limits. Also the notes about something outside the change. The report needs these, and so does counting whether the same part or kind came up in three rounds.
- **Each finding of the last round**: the places it named, and how you handled it, or that you haven't yet. The next round's `Since the last round` line is written from these.
- **The rest of the focus**: `Goal`, `Files`, `Scrutinize`, `Out of scope`, and `Checks run`, as the last round sent them.
- **The user's agreement to go past the limit**, if they gave it: the round they agreed to go up to. With `--extended`, the command no longer checks the limit, so write the round's number, not how many more rounds.

When a round is still running, wait for its result before you hand over. If you can't wait and stop it, write that the round was stopped and doesn't count.

The session that takes over goes on numbering the rounds from the last one, and doesn't start again at round 1; it reruns a stopped round with the same number. When it is in another agent, the reviewer changes as the configuration says. A model or an effort that the user chose for the earlier reviewer doesn't carry over: don't pass it to the new one, and tell the user.

## Report

Tell the user which agent reviewed, with the model and any effort, as the header's `Reviewer:` line gives them, and when that is your own agent, that a separate session of the same agent did the review. Say at which tier it ran, whether the review passed, after how many rounds, what the review changed, how any disputed finding ended, which problems you recorded as known limits instead of fixing, and any note about something outside the change. Give each run's usage as the command printed it, failed runs included, or say that a run reported none, and give the total of the runs that reported theirs, marked as a subtotal when any run is missing. Don't paste the reviews again in the report: whether the user sees each one as written is settled after its round, as [After each round](#after-each-round) says.

## Red flags

| Thought | Reality |
| --- | --- |
| "Only small findings are left; one more round will pass." | At the limit, stop and let the user decide. Before it, handle each finding as above. |
| "The fix is one line; it doesn't need another round." | Until the review passes, every fix goes through another round. |
| "The summary says it is mostly fine." | Only the header's `Verdict: approve`, in a run that exited 0, counts. Even then, check the round's findings and notes. |
| "This has taken many rounds; I should check with the user." | Before the limit, the number of rounds isn't a reason to ask. |
| "I'll pass `--extended` and finish the review." | Only the user's agreement allows `--extended`. |
| "The run broke the read-only boundary, but its review looks right." | Don't use it, and don't rerun it: tell the user. |
| "Calling the reviewer's command directly is quicker." | Run `review.py`: it gives the reviewer the diff and the rules, holds it to reading, and reports what the run used. |
| "The review is long; a summary serves the user better." | Show each round's review as written, then say how you handled it. Only `show = false` in the configuration turns that off. |
| "I showed the review, so I'll wait for the user's reply." | Showing isn't asking. Go on with the round in the same reply, unless a rule here has you stop. |
