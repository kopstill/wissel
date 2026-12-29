# Tasks

Approved by the maintainer on 2026-12-29, with `~` alone refused as the plan has it. The plan passed the high-risk review, by Antigravity CLI with `gemini-4-neon-xhigh`, in round 2.

## 1. One rule for paths in the configuration

- [ ] 1.1 Add tests to `tests/test_config.py`, and then change the check of a path in `skills/wissel-review/scripts/config.py` so that it no longer takes `~` alone. The tests: `~other/rules.md` under `reviewer` and under `implementer` is refused as relative; `~` alone under each of them is refused the same way; `directory = "~"` in `[handoff]` is refused the same way. With the check, remove the `Known limit:` comment on the `[handoff]` table that says that a bare `~` passes, and make the docstring of the check say `~/`. Verify: the tests for `~` alone fail before the check changes, the ones for `~other/rules.md` pass before and after, `python3 -I -B -m unittest discover -s tests` passes after, and no comment in `config.py` still says that `~` alone passes.

## 2. The whole change

- [ ] 2.1 Run `python3 -I -B -m unittest discover -s tests` and `openspec validate fix-configuration-path-rules --type change --strict`, and read `README.md`, `skills/wissel-review/SKILL.md`, and `skills/wissel-handoff/SKILL.md` for the two rules of the delta. Verify: every test passes; the validation prints no error, warning, or note; and wherever one of the three files states one of the two rules, it agrees with the delta, so none of them needs a change. The README states both rules, `skills/wissel-review/SKILL.md` only where the configuration is, and `skills/wissel-handoff/SKILL.md` where the configuration is and, for the handoff directory, the rule for paths.

## Workflow follow-up

- Have the implementation reviewed at the regular tier.
- Archive the change, and then run `openspec validate --specs --strict`.
