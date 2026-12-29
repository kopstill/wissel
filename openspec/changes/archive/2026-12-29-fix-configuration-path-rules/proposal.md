# Proposal

## Why

Two sentences of the configuration spec promise more than the command does, and the spec is about to be published. In both places the command's rule is the intended one, and every other file that states the rule agrees with the command:

- **Where the configuration is.** The spec puts it under `$XDG_CONFIG_HOME` unless that variable "is unset or empty". The command uses the variable only when it is an absolute path, as the XDG Base Directory specification says to: a relative value would resolve against the current directory, and could pick up a file inside the repository under review. The README and both skills say the same, and a test covers it.
- **Which paths the configuration takes.** The spec says that a rule file's path may "start with `~`". The command refuses `~other/rules.md` as relative, and its error says `~/`. So do the README, for every path in the configuration, the spec's own requirement for the handoff directory, and the `wissel-handoff` skill, for that directory. The command has one more case, which a comment in `config.py` records as a known limit and no test covers: it takes `~` alone as the home directory, while the `wissel-handoff` skill treats such a handoff directory as a problem and uses `/tmp`.

## What Changes

- The spec's requirement on where the configuration is says what the command does: `XDG_CONFIG_HOME` counts only when it is an absolute path, and a scenario covers a relative value.
- The spec's requirement on the paths of rule files says `~/`, and that anything else that isn't absolute counts as relative, with `~other/rules.md` and `~` alone in one scenario.
- The command stops taking `~` alone, for a rule file and for the handoff directory, so that one rule holds everywhere: a path is absolute or starts with `~/`. It reports `~` alone as it reports any relative path. The comment that records the known limit goes, and the docstring of the check says `~/`. This is the only change in behavior, and no released version had the old one.
- Tests: `~other/rules.md` in `[rules]`, and `~` alone in `[rules]` and as the handoff directory.

The README and the skills don't change: wherever one of them states one of the two rules, it already states it this way. The README states both. `skills/wissel-review/SKILL.md` states only where the configuration is. `skills/wissel-handoff/SKILL.md` states where the configuration is, and the rule for paths only for the handoff directory.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `configuration`: the requirements "One global configuration file" and "Paths of rule files" are corrected to the rules that the command goes by.

## Impact

- `skills/wissel-review/scripts/config.py`: the check of a path no longer takes `~` alone, and the comment on that known limit is removed.
- `tests/test_config.py`: tests for the cases above.
- `openspec/specs/configuration/spec.md`, through the delta.
- A configuration that names `~` alone as the handoff directory or as a rule file is refused, with the same error as a relative path. The `wissel-handoff` skill already tells the agent to treat such a `directory` as a problem.
