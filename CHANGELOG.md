# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-29

The first public release.

### Added

- The `wissel-review` skill: the agent that you're talking to puts each change in one of three tiers, which set how much design, review, and approval the change gets, and has it reviewed in a separate read-only session. When you ask for one, it also gets a second opinion from another agent.
- The `wissel-handoff` skill: an agent writes work in progress to a file outside the repository, and another session, of the same agent or another one, picks it up from there.
- Support for Claude Code, Antigravity CLI, and Codex CLI in every role. Codex CLI reviews only on macOS.
- One configuration file, which lists the agents that may review, in order, with the model and effort that each one runs with, the rule files of the reviewer and the implementer, the language of the reviewer's replies and whether you see them as written, and the directory for handoffs.

[0.1.0]: https://github.com/kopstill/wissel/releases/tag/v0.1.0
