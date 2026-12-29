# Tasks

Approved by the maintainer on 2026-12-29. The plan passed a high-risk review by Antigravity CLI with `gemini-4-carbon-high` in round 2.

## 1. The adapter refuses a brief that `agy` would cut off

- [ ] 1.1 Add tests for the `agy` adapter to `tests/test_agents.py`, and then the check to `skills/wissel-review/scripts/agents.py`. The tests: a brief of 190,000 bytes starts `agy`; a brief of 190,001 bytes raises an error before `agy` runs, which reads `the brief is 190,001 bytes, and agy takes at most 190,000: it cuts a longer message off without an error`; a brief of 70,000 characters that take 3 bytes each is refused the same way, with 210,000 as its length. The check: the adapter refuses a brief of more than 190,000 bytes of UTF-8 before it starts `agy`. Its comment records what the limit rests on, which is the tries in the proposal's Why section, on 1.6.5, and has a line that starts with `Known limit:` for the first known limit in the proposal, with when to revisit it. In `skills/wissel-review/scripts/review.py`, the `Known limit:` comment on a named file of any size, which says that the context of the reviewer's model bounds a brief, also says that an adapter refuses a brief that its agent would cut off. Verify: the two refusal tests fail before the check is added, and `python3 -I -B -m unittest discover -s tests` passes after.
- [ ] 1.2 Try the command itself in a new temporary git repository outside this one, which holds one untracked text file of 200,000 bytes: run `review.py --author claude --tier regular --round 1` there with a short focus and, through `--config`, a configuration whose only reviewer is `agy`. Verify: it exits 1, standard error ends with the error and the brief's length, standard output has no `Verdict:` line, and no line on usage follows, since `agy` wasn't started. Remove the temporary repository and the configuration.

## 2. The skill's instructions

- [ ] 2.1 In `skills/wissel-review/references/review.md`, add the item "Exit 1, brief too long", worded as the proposal has it. Verify: the text is the proposal's, the link to `#run-a-round` resolves, markdownlint reports 0 issues, and the tests pass.
- [ ] 2.2 In `skills/wissel-review/references/opinion.md`, add the cause to the item "Exit 1 before the reviewer ran", worded as the proposal has it. Verify: the text is the proposal's, markdownlint reports 0 issues, and the tests pass.

## 3. The README and the records

- [ ] 3.1 In `README.md`, add the sentence under "How it works" and the two items under "Antigravity CLI", worded as the proposal has them. Verify: the text is the proposal's, markdownlint reports 0 issues, and the tests pass.
- [ ] 3.2 Add D26 to `docs/decisions.md`, as the proposal's What Changes and Choices sections describe it, and correct the figure in the entry of 2026-12-29 in `docs/log.md` to about 466,000 bytes. Verify: D26 has a date, a status, a decision, a reason, and a source, its links resolve, and markdownlint reports 0 issues.

## 4. The whole change

- [ ] 4.1 Run `python3 -I -B -m unittest discover -s tests` and `openspec validate refuse-brief-over-agy-limit --type change --strict`. Verify: every test passes, and the validation prints no error, warning, or note.

## Workflow follow-up

- Have the implementation reviewed at the high-risk tier, and ask the maintainer to accept it.
- Archive the change, and then run `openspec validate --specs --strict`.
