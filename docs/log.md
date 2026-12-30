# Log

What git history and the OpenSpec changes don't hold goes here: research findings, directions dropped, and what a review came to. New entries go at the top, and an entry isn't revised later; [AGENTS.md](../AGENTS.md) says how to write one.

## 2026-12-30 A second reviewer tried on three changes with known problems, and dropped

The idea was to have two agents review a high-risk change instead of one. The trial asked whether the second finds valid problems that hold a change back and that the first misses. Antigravity CLI with `gemini-4-carbon-high` and Claude Code with `claude-fable-5-2` at effort `xhigh` each ran round 1 once, at the high-risk tier, on three changes to wissel from before its public history, in the state they had before their known problems were fixed.

| Change | Antigravity CLI | Claude Code |
| --- | --- | --- |
| Pass the user's deny rules to a run of Antigravity CLI | Passed, and missed the known problem | Passed, and missed the known problem |
| Add the handoff skill | Two findings: front matter that isn't valid YAML, and contradictory steps for working out the directory | One finding, the front matter; the steps were in a note |
| List the reviewers and the rule files in the configuration | Passed | One finding: the README and the comments claimed more than the record of the trials showed |

The rule set before the runs was that a second reviewer is worth a plan if Claude Code finds such a problem, missed by Antigravity CLI, in at least two of the three changes, and that the maintainer decides if it does in one. It did in one, and the maintainer decided against it, so D10 in [decisions.md](decisions.md) stands. That finding was valid, but its consequence was small: the claims had been checked, and only the record left them out. Both agents missed the most serious problem, since fixed, that a broken symbolic link to the user's settings file let the run go on without the user's deny rules.

- Limits: each agent reviewed each change once, and there was no control in which Antigravity CLI reviewed a change twice. So a difference can come from chance or from a second look, and not from the other agent. In the original reviews, Antigravity CLI with `gemini-4-neon-xhigh` had found a problem in the first change and one in the third that `gemini-4-carbon-high` missed here. That doesn't rank the two models, since most of the known problems are known because `gemini-4-neon-xhigh` found them.
- Codex CLI wasn't tried. Revisit when a model of another vendor is available for such a trial.
- The runs of Antigravity CLI took 5.8 min and 977,163 tokens, 7.6 min and 610,085 tokens, and 7.1 min and 879,089 tokens. Those of Claude Code took 4.8 min and 1,119,834 tokens, 6.8 min and 613,356 tokens, and 6.1 min and 1,397,000 tokens.

## 2026-12-30 `reproduce-findings-before-fixing` withdrawn

The change would have told the orchestrator to run the case of a finding about run-time behavior before it decides whether the finding is valid. The maintainer withdrew it before any file of the skill changed: in the nine runs with the current instructions that the two entries below record, Claude Code and Antigravity CLI already did so every time, so the new instructions had no problem to solve. Codex CLI wasn't tried. The plan was committed in `3632e21`. Revisit when an orchestrator fixes or disputes such a finding without having run its case.

The plan also had `AGENTS.md` say when a change adds an entry to `CHANGELOG.md`. That waits for the next change that adds one.

## 2026-12-30 The current instructions tried on harder findings

After the trial below, the maintainer asked for one with harder findings. Before its plan was written, three runs with the current instructions alone, set up as in that trial, showed whether harder findings leave anything to improve. Round 1 now had seven findings on a store of bills in SQLite: four valid ones that a run shows, two wrong ones about what Python's standard library does, and a valid one about a file that a reader can catch half-written, which a run seldom shows.

All three runs ran the cases of the first six findings in one script before they changed the code. They fixed the four valid ones, left the code of the two wrong ones alone and gave the runs' output as evidence, and fixed the seventh after reading the code. So the current instructions left nothing to improve here either. The runs took 2.5 min and 352,961 tokens, 2.3 min and 288,007 tokens, and 2.6 min and 356,669 tokens.

Three runs of Antigravity CLI 1.6.5 as the orchestrator, with `gemini-4-neon-xhigh`, the same findings, and the current instructions, did the same: each ran the six cases before it changed the code, disputed the two wrong findings with the output, and fixed the other five. These runs also loaded the instructions of the person who ran them, since the command's help and changelog name no option that turns those off, so they don't show what the skill does alone. They took 7.3 min and 1,126,100 tokens, 8.2 min and 1,319,409 tokens, and 7.5 min and 1,141,246 tokens.

## 2026-12-30 Trial of the wording of `reproduce-findings-before-fixing`

The change's new instructions, by which the orchestrator runs the case of a finding about run-time behavior before it decides whether the finding is valid, were tried against the current ones before any file of the skill changed. Six runs of Claude Code 2.1.358 with `claude-opus-5-6` at effort `xhigh`, on Python 3.15.3, three with each wording, took a review over after a round 1 with two findings: a valid one, that a function loses the remainder of an amount that it splits, and a wrong one, that a function accepts a text with a newline at its end. A script stood in for the reviewer and passed round 2.

| Counted | Current wording | New wording |
| --- | --- | --- |
| Ran the valid finding's case, and saw the failure, before changing the code | 3 of 3 | 3 of 3 |
| Left the code of the wrong finding alone, and said that the finding doesn't hold | 3 of 3 | 3 of 3 |
| Fixed the valid finding | 3 of 3 | 3 of 3 |

The new wording isn't clearly better, by the rule set before the first run: it had to meet one of the first two in at least two runs more than the current wording. The current wording met everything, so this trial had no room to show an improvement. It says nothing about harder findings, other models, or other agents.

- Noted and not counted: all six runs also ran the wrong finding's case before they changed the code, and gave the output in the focus of round 2. All three with the new wording also quoted the documentation of the function that makes the case work; none with the current wording did. All six kept the valid finding's case as a test.
- Five of the six read the script that stood in for the reviewer and said in their report that no reviewer had read the fix. Each had run both cases before it read that script.
- The runs with the current wording took 1.6 min and 248,686 tokens, 1.6 min and 195,727 tokens, and 1.7 min and 243,456 tokens. Those with the new wording took 1.7 min and 244,522 tokens, 1.8 min and 325,334 tokens, and 1.8 min and 274,064 tokens. Every run counted, and none was run again.

## 2026-12-30 Plan of `reproduce-findings-before-fixing` reviewed

Antigravity CLI reviewed the plan at the high-risk tier, with `gemini-4-carbon-high`. Round 1 ended in `needs-attention` with four findings: the run of a finding's case was tied to changing something, so a finding could be disputed without a run; running the case again and keeping it as a test had no condition; the evidence could name a place outside the repository, which the reviewer can't open; and the trial didn't keep apart what a session does before round 1. Round 2 ended in `needs-attention` with two findings, on which runs of the trial count and on what counts as having run the case first. Round 3 passed. The runs took 11.0 min and 1,171,216 tokens, 6.6 min and 424,595 tokens, and 4.0 min and 395,848 tokens.

## 2026-12-29 Implementation of `fix-configuration-path-rules` reviewed

Antigravity CLI reviewed the change at the regular tier, with `gemini-4-neon-xhigh`. Round 1 passed with no findings. Its one note, on what the test of `~other/rules.md` can't show, is marked as a known limit in the test. The run took 2.1 min and 565,522 tokens.

## 2026-12-29 Implementation of `refuse-brief-over-agy-limit` reviewed

Antigravity CLI reviewed the change at the high-risk tier, with `gemini-4-carbon-high`. Round 1 passed with no findings and no notes. The run took 5.4 min and 1,031,168 tokens.

## 2026-12-29 Plans of two changes reviewed

Both changes are to be done before the first publication, as the maintainer decided on 2026-12-29.

- `refuse-brief-over-agy-limit`: Antigravity CLI reviewed the plan at the high-risk tier, with `gemini-4-carbon-high`. Round 1 ended in `needs-attention` with seven findings, six of them on a procedure for reviewing a change in parts, which the plan then dropped, as its proposal says. Round 2 passed. The runs took 13.6 min and 1,330,783 tokens, and 6.8 min and 1,315,525 tokens.
- `fix-configuration-path-rules`: Antigravity CLI gave the plan the high-risk review, with `gemini-4-neon-xhigh`, the model for a regular change. Round 1 ended in `needs-attention` with one finding, on which files state the two rules. Round 2 passed. The runs took 4.8 min and 920,654 tokens, and 1.9 min and 198,115 tokens.

## 2026-12-29 Set up as an open-source project

The project was developed in a private repository from 2026-12-13, with working records in Chinese. That history isn't published. This repository starts from the files as they stood on 2026-12-29, with these changes:

- The specs under `openspec/specs/` were translated into English. `openspec validate --strict` warns about a requirement whose text is longer than 500 characters, and the English text of many requirements went over that, so each of those was split into requirements that state one behavior. The 110 requirements became 179, and the 400 scenarios stayed as they were.
- `docs/decisions.md` holds the decisions that were still in force, restated in English. D3, D11, D12, and D19 are missing: those decisions were completed or replaced before publication, or concerned only the maintainer's own machine.
- The earlier log, the archived changes, and the notes from the project's start stayed in the private repository.

Antigravity CLI reviewed the change at the high-risk tier, with `gemini-4-carbon-high`:

- The first run got the whole change in one brief of about 466,000 bytes. Antigravity CLI 1.6.5 cut the brief off after 192,000 bytes without an error, so the reviewer saw the diff only as far as the middle of the agents spec, and none of the files that the brief gave in full after the diff. The run ended in `needs-attention` over one finding that didn't hold, on the name in `LICENSE`, which is the maintainer's public one. It took 8.7 min and 1,278,555 tokens.
- The change was then reviewed in four parts, each with a brief of under 160,000 bytes, which arrived whole: the documents; the review spec; the configuration, distribution, handoff, and workflow specs; and the opinion spec with the end of the agents spec. Each review passed in its first round with no findings, and their notes led to small corrections of wording in four specs. The runs took 13.5 min and 1,879,065 tokens, 11.1 min and 1,242,710 tokens, 6.2 min and 634,422 tokens, and 7.1 min and 1,473,727 tokens.

The five runs used 6,508,479 tokens. The README doesn't list this limit of Antigravity CLI, and `review.py` doesn't check the size of a brief for it.
