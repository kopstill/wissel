# wissel

This repository is an open-source project.

wissel is for developers who work with AI coding agents, whether one or several. Its `wissel-review` skill gives them one vendor-neutral workflow with three roles. The agent that the user is talking to is the orchestrator, and it implements each change itself. A config file lists the agents that may review, in order, and the rule files for reviewing and for implementing, so working from another agent's session needs no change, and swapping a reviewer means changing the config. Its `wissel-handoff` skill writes work in progress to a file outside the repository, so that another session, of the same agent or another one, can pick it up.

## Layout

- `docs/index.md` — the entry point for project knowledge. It links every document and says what it holds.
- `docs/decisions.md` — the decisions that constrain later work.
- `docs/log.md` — the dated history of what git history and the OpenSpec changes don't hold.
- `openspec/` — the specs and changes, kept with [OpenSpec](https://github.com/Fission-AI/OpenSpec). `specs/` holds the current behavior, `changes/` holds each change's proposal, specs, tasks, and, when it has one, its design, and `config.yaml` holds the context that the CLI adds to every artifact's instructions.
- `skills/wissel-review/` — the `wissel-review` skill that users install. Every skill's name starts with `wissel-`, as D21 in `docs/decisions.md` says. `scripts/` holds its commands and the modules they share; they use only the Python standard library and need Python 3.11 or later. `rules/` holds the reviewer rules that ship with the skill: `review.py` puts them into a review's brief unless the configuration lists other rule files.
- `skills/wissel-handoff/` — the `wissel-handoff` skill that users install: `SKILL.md`, its instructions, with no scripts, and `NOTICE.md`, the upstream skill it is adapted from and that skill's license.
- `tests/` — the tests for the scripts. They stay in the repository and aren't installed with the skills. Run them all from the repository root with `python3 -I -B -m unittest discover -s tests`.

Describe new directories here as they arrive.

## Project knowledge

- Design and changes run on OpenSpec. Open a change under `openspec/changes/` when the work changes what the specs promise, an interface, a data structure or file format, the architecture, or security. That includes a new feature, a change to behavior, and a bug whose correct behavior the specs get wrong or leave out. A change gets a `design.md` only in the cases that OpenSpec's instructions for the design list, which `openspec instructions design --change <change>` prints. A trade-off within one change stays in that change, in its `design.md` when it has one and in its proposal otherwise; `docs/` holds what outlives a single change.
- Record a decision that constrains later work in `docs/decisions.md`, one entry each, with its date, reason, status, and source. When a decision is superseded, mark it in place and link the one that replaces it.
- Create a page once it has content, and link it from `docs/index.md` in the same change.
- `docs/log.md` is the dated history of what git history and the OpenSpec changes don't hold: research findings, directions dropped, and what a review came to. Add each entry at the top, and don't revise an entry later except to correct a mistake. Keep an entry short: say what happened, and point to the file that holds the details instead of repeating them. What no other file holds, such as the measurements from a test, stays in the entry. Leave out what git or another file already records, such as what is committed or pushed, which tasks of a change are done, and an approval that a change's `tasks.md` carries. For a review, give the reviewer, the rounds, the verdict, and the usage, and add a line only for what the change itself doesn't show, such as how a disputed finding was settled. Hand work over to another session with the `wissel-handoff` skill, not in this file.

## Conventions

- Everything that git tracks here is public. Keep personal paths, email addresses, account details, and anything from private notes or from other projects out of tracked files and commit messages, and use placeholders in examples. For the same reason, this file states the project's rules itself and doesn't point to rule files outside the repository, which other people don't have.
- Language: write every tracked file and every commit message in English. Text in another language that the code handles, such as a sample reply in a test, keeps its language.
- A record cites only what a reader can open: a file in this repository or a public address. In a record, the person who decides for the project is the maintainer.
