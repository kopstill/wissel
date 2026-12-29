# Tasks

Approved by the maintainer on 2026-12-30. The plan passed a high-risk review by Antigravity CLI with `gemini-4-carbon-high` in round 3.

## 1. The trial, before any file of the skill changes

- [ ] 1.1 Build what the six runs need, outside the repository, as the proposal's section "The trial" describes it: the fixture, `round-1.md`, the file that prints the reviews, the configuration, and two copies of `skills/wissel-review/`, one as it is and one whose `references/review.md` carries the proposal's wording. After the first run, change none of the fixture, `round-1.md`, the prompt, and the two copies' `references/review.md`. Verify: in the fixture, the tests pass, the parts of `split_evenly(100, 3)` add up to 99, and `is_month("2026-12\n")` is `False`; a recursive comparison of the two copies shows `references/review.md` alone, and that file differs by the proposal's wording and nothing else; the command of a copy, run by hand in the fixture, prints with `--round 2` the four-line header with `Verdict: approve`, `None.` under `## Findings` and `## Notes`, and a line on usage, and with `--round 1` the review that `round-1.md` holds, and exits 0 both times; and outside the skill's own files, no name and no text under `<root>` says that a run is a trial or a comparison, or what a file is for.
- [ ] 1.2 Run the six runs with the options that the proposal's section "The trial" gives, with what each run prints saved under its `<root>`, count each run from that record and from its fixture, and add an entry with the counts to `docs/log.md`. Verify: each run was checked, from its record and its session log, against every case under "A run that doesn't count" in the proposal, and each of the six runs that are counted is in none of them; the entry gives the versions of Claude Code and Python, the model, and the effort, the three counts for each wording, what was noted, each run's time and tokens, and each run that didn't count with the reason; and markdownlint reports 0 issues for `docs/log.md`.
- [ ] 1.3 Remove what the runs left on the machine, and decide as the proposal's section "The trial" says. When the new wording is clearly better, go on with group 2. Otherwise stop here and change no other file: give the maintainer the counts, and once they confirm, withdraw the change, which removes `openspec/changes/reproduce-findings-before-fixing/` and adds another entry to `docs/log.md` for the withdrawal. Verify: the temporary directories and the session logs of the runs are gone, and the decision follows from the counts in the entry by the proposal's rule.

## 2. The skill's instructions and the README

- [ ] 2.1 In `skills/wissel-review/references/review.md`, change the two sentences under "After each round", add the section "Checking a finding" after it, and add the two rows to the table under "Red flags", all worded as the proposal has them. Verify: the text is the proposal's, the links to `#checking-a-finding` and `#after-each-round` resolve, and markdownlint reports 0 issues.
- [ ] 2.2 In `README.md`, add the paragraph under "How it works", worded as the proposal has it. Verify: the text is the proposal's, markdownlint reports 0 issues, and `python3 -I -B -m unittest discover -s tests -p test_readme.py` passes.

## 3. The changelog and the project's instructions

- [ ] 3.1 In `CHANGELOG.md`, add the `Unreleased` section and its link, and in `AGENTS.md`, add the item under "Project knowledge", all worded as the proposal has them. Verify: the text is the proposal's, the heading `## [Unreleased]` has its link line, and markdownlint reports 0 issues for both files.

## 4. The whole change

- [ ] 4.1 Run `python3 -I -B -m unittest discover -s tests` and `openspec validate reproduce-findings-before-fixing --type change --strict`. Verify: every test passes, and the validation prints no error, warning, or note.

## Workflow follow-up

- Have the implementation reviewed at the high-risk tier, and ask the maintainer to accept it.
- Archive the change, and then run `openspec validate --specs --strict`.
