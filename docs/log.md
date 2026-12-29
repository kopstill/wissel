# Log

What git history and the OpenSpec changes don't hold goes here: research findings, directions dropped, and what a review came to. New entries go at the top, and an entry isn't revised later; [AGENTS.md](../AGENTS.md) says how to write one.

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
