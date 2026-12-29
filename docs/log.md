# Log

What git history and the OpenSpec changes don't hold goes here: research findings, directions dropped, and what a review came to. New entries go at the top, and an entry isn't revised later; [AGENTS.md](../AGENTS.md) says how to write one.

## 2026-12-29 Set up as an open-source project

The project was developed in a private repository from 2026-12-13, with working records in Chinese. That history isn't published. This repository starts from the files as they stood on 2026-12-29, with these changes:

- The specs under `openspec/specs/` were translated into English. `openspec validate --strict` warns about a requirement whose text is longer than 500 characters, and the English text of many requirements went over that, so each of those was split into requirements that state one behavior. The 110 requirements became 179, and the 400 scenarios stayed as they were.
- `docs/decisions.md` holds the decisions that were still in force, restated in English. D3, D11, D12, and D19 are missing: those decisions were completed or replaced before publication, or concerned only the maintainer's own machine.
- The earlier log, the archived changes, and the notes from the project's start stayed in the private repository.

Antigravity CLI reviewed the change at the high-risk tier, with `gemini-4-carbon-high`:

- The first run got the whole change in one brief of about 467,000 bytes. Antigravity CLI 1.6.5 cut the brief off after 192,000 bytes without an error, so the reviewer saw the diff only as far as the middle of the agents spec, and none of the files that the brief gave in full after the diff. The run ended in `needs-attention` over one finding that didn't hold, on the name in `LICENSE`, which is the maintainer's public one. It took 8.7 min and 1,278,555 tokens.
- The change was then reviewed in four parts, each with a brief of under 160,000 bytes, which arrived whole: the documents; the review spec; the configuration, distribution, handoff, and workflow specs; and the opinion spec with the end of the agents spec. Each review passed in its first round with no findings, and their notes led to small corrections of wording in four specs. The runs took 13.5 min and 1,879,065 tokens, 11.1 min and 1,242,710 tokens, 6.2 min and 634,422 tokens, and 7.1 min and 1,473,727 tokens.

The five runs used 6,508,479 tokens. The README doesn't list this limit of Antigravity CLI, and `review.py` doesn't check the size of a brief for it.
