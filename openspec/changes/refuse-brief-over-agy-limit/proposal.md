# Proposal

## Why

Antigravity CLI keeps only the first 192,000 bytes of a message and drops the rest without an error. A review whose brief is longer reaches the reviewer cut short, and the command still prints the verdict as if the reviewer had seen the whole change. On 2026-12-29, a review with a brief of about 466,000 bytes reached the reviewer cut off in the middle of the diff, without the two rule files that the brief gave in full after it, and came back with a verdict. Only a note that the reviewer happened to write showed it. A review tool that can report a pass for a change that the reviewer saw half of shouldn't be published that way.

What was tried, on Antigravity CLI 1.6.5, through wissel's adapter:

- The count includes what Antigravity CLI adds to the message itself: 415 bytes with `gemini-4-neon-low`, and 418 in reviews with `gemini-4-carbon-high`. The difference is the length of the model's name.
- A message of 191,585 bytes, which is 192,000 with the 415 bytes added, arrived whole. Messages of 192,000 and 192,001 bytes both arrived without their end.
- Four reviews with briefs of 126,089 to 156,573 bytes arrived whole.

## What Changes

- **The `agy` adapter refuses a brief of more than 190,000 bytes** before it starts `agy`, for reviews and opinions alike. The length is counted in bytes of UTF-8. The error reads, with the lengths of the case at hand: `the brief is 466,267 bytes, and agy takes at most 190,000: it cuts a longer message off without an error`. The command prints it after its name, as it prints any error of an adapter, and exits 1.
- **The skill says what the orchestrator does then**: it doesn't run the command again as it is, leaves nothing out that the review needs, and tells the user, who decides how the change gets reviewed. The wording is under [Wording of the skill's instructions](#wording-of-the-skills-instructions).
- **The README lists the limit**, with what was tried, and says in one sentence what happens to a change that is too large. The wording is under [Wording of the README](#wording-of-the-readme).
- **The comments in the code say what holds now.** The adapter's comment records what the limit rests on, which is the tries above and the version, and marks as a known limit that a later version may cut a message off sooner. The comment in `review.py` that says that only the context of the reviewer's model bounds a brief also names the adapter's refusal.
- **`docs/log.md`**: the entry of 2026-12-29 gives the first brief as about 467,000 bytes, which counted the text that Antigravity CLI put in place of the part it dropped. The figure is corrected to about 466,000.
- **`docs/decisions.md` gets D26**, "Refuse a brief that an agent would cut off, and let the user decide how a larger change is reviewed", dated with the day of the plan's approval, with the decision and the reasons under [Choices](#choices), and the maintainer's decision of 2026-12-29 to fix this before the first publication as its source.

Nothing changes for Claude Code and Codex CLI as reviewers, since neither is known to cut a brief off: Codex CLI stops with its own error at a brief of more than 1,048,576 characters, as tried on 0.180.0, and Claude Code's documentation says that a run fails when its input is over 10 MB. Such a run fails after the reviewer was started, so the orchestrator handles it as it handles any failed run, as before.

### Choices

- **Refuse, and don't deliver the brief another way.** The alternative is to put the diff in a file that the reviewer reads with its own tool. That moves the limit to that tool, makes what the reviewer sees depend on whether the model reads the file to its end, and changes how every review reaches every reviewer. A refusal keeps one way of delivering a brief, and fails where the problem is.
- **The user decides how a larger change is reviewed, and wissel prescribes no review in parts.** A first draft of this plan had the orchestrator divide the change into parts and review each. Its review showed how much such a procedure has to settle: the paths that a fix adds, a fix that reaches into a part that has passed, rounds that run at the same time, a change that can't be divided by path, the limit of rounds, and handoffs. That is a workflow of its own, for a case that came up once, with a change that translated every spec in the repository. So the command fails with a clear error, and the orchestrator goes to the user. Reviews that each name some of the paths with `--path` already work, each as a review of its own, and the user can ask for them.
- **190,000 bytes, not 192,000 less what was measured.** What Antigravity CLI adds depends on the model's name and may grow with a later version, so the limit leaves 2,000 bytes for it, about 1% of a brief.
- **Count bytes.** The first run kept 192,000 bytes, which were 140,322 characters, of a brief that held Chinese text, so the limit is in bytes.

### Known limits

- The limit rests on tries on 1.6.5. If a later version of Antigravity CLI cuts a message off sooner, or adds more than 2,000 bytes to it, a brief can be cut again without wissel noticing. The README says so.
- A change whose brief is too long for Antigravity CLI gets no review until the user decides how to go on. Revisit if briefs of that length turn out to be common.

### Wording of the skill's instructions

In `skills/wissel-review/references/review.md`, under "When a run fails", a new item follows the item "Exit 1 before the reviewer ran":

```markdown
- **Exit 1, brief too long**: the command refused the brief before it started the reviewer, and the message gives the brief's length and the longest that the reviewer takes. Running the command again as it is fails the same way. If the brief names a file that the review can do without, as [Run a round](#run-a-round) says about naming only what the review needs, leave that file out and run the round again. Otherwise leave nothing out to make the brief fit: tell the user both lengths, and let them decide how the change gets reviewed, for example in several reviews that each name some of the changed paths with `--path`, each one a review of its own, or by another agent, which takes a change to the configuration.
```

In `skills/wissel-review/references/opinion.md`, the item "Exit 1 before the reviewer ran" gets one more cause, after "because of a character in its path;":

```markdown
a question that makes the brief longer than the reviewer takes, which the message says with both lengths: shorten it, for example by naming files for the reviewer to read instead of quoting them;
```

### Wording of the README

Under "How it works", a sentence is added to the end of the paragraph that starts with "A review covers the changes that git sees in the repository.":

```markdown
When a change makes the brief longer than the 190,000 bytes that wissel sends Antigravity CLI, the script stops with an error before it starts the reviewer, and the agent tells you, so that you decide how the change gets reviewed: for example in several reviews of a part each, or by another agent.
```

Under "Antigravity CLI", a new item ends the list "Tried":

```markdown
- Antigravity CLI keeps only the first 192,000 bytes of a message and drops the rest without an error. The count includes what it adds to the message itself, which was 415 bytes with `gemini-4-neon-low` and 418 with `gemini-4-carbon-high`. On 1.6.5, through wissel's adapter, a message of 191,585 bytes arrived whole, and messages of 192,000 and 192,001 bytes arrived without their end. Before wissel checked the length, a review with a brief of about 466,000 bytes reached the reviewer cut off in the middle of the diff, without the files that the brief gave in full, and still came back with a verdict. So wissel sends Antigravity CLI no brief of more than 190,000 bytes: a review or an opinion with a longer one stops with an error before `agy` starts.
```

A new item ends the list "Known limits" of the same section:

```markdown
- The limit on a brief's length rests on the tries on 1.6.5 above. If a later version of Antigravity CLI cuts a message off sooner, or adds more than 2,000 bytes to it, a brief can be cut again, and wissel doesn't notice.
```

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agents`: a new requirement that an adapter refuses a brief that its agent would cut off, with the limit for `agy`.
- `review`: a new requirement on what the orchestrator does when the command refuses a brief for its length: it leaves nothing out, and goes to the user.

## Impact

- `skills/wissel-review/scripts/agents.py`: the `agy` adapter, and its comment.
- `skills/wissel-review/scripts/review.py`: one comment.
- `tests/test_agents.py`: tests for the refusal.
- `skills/wissel-review/references/review.md` and `skills/wissel-review/references/opinion.md`: instructions that every orchestrator loads, which is why this change is in the high-risk tier.
- `README.md`, `docs/decisions.md`, and `docs/log.md`.
- `openspec/specs/opinion/spec.md`: a capability that this change touches without a spec delta. An opinion whose brief is too long for `agy` now stops with the adapter's error, and the requirement "A run without a usable answer fails" already says how the opinion command exits after a failure before the reviewer is called.
- No dependency, configuration key, or option changes. A review of a change whose brief is over the limit, which came back from Antigravity CLI with a verdict before, now stops with an error.
