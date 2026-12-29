---
name: wissel-review
description: Use when starting a change to code, configuration, rules, or skills, to decide how much design, review, and approval it gets; when a design or a finished change should be reviewed in a separate session, usually by another agent; or when the user asks for a second opinion or for what another agent thinks.
---

# wissel-review

This skill is part of wissel, which gives the coding agents that the user works with one workflow with three roles. You are the orchestrator, the agent the user is talking to: you work out what is wanted with the user, design the change, set its tier, have it reviewed, handle the review's findings, wait for the user where the stations below say, and report. You are also the implementer: you make every change yourself, and never hand the implementation to another agent. The reviewer reviews designs and changes and gives second opinions, always in a separate read-only session. The user's configuration lists the agents that may review, in order: the commands take your name as the author and pick the first agent on the list that isn't you. When the list holds only you, the reviewer is a separate session of your own agent.

## Who can be the orchestrator

This version supports three agents as the orchestrator. Before you run a command, read your agent's reference: it gives the name to report and how to run a command that takes minutes.

| Agent | Name | Reference |
| --- | --- | --- |
| Claude Code | `claude` | [references/claude-code.md](references/claude-code.md) |
| Antigravity CLI | `agy` | [references/antigravity-cli.md](references/antigravity-cli.md) |
| Codex CLI | `codex` | [references/codex.md](references/codex.md) |

If you are any other agent, this version doesn't support you as the orchestrator. Tell the user so, and don't run the review or opinion commands.

## The user's configuration and rules

The user's configuration is `$XDG_CONFIG_HOME/wissel/config.toml` when `XDG_CONFIG_HOME` is set to an absolute path, and `~/.config/wissel/config.toml` otherwise. Read it with your file-reading tool. Its `[rules]` table may list rule files for two roles:

- `implementer`: the rules that a change must follow, and that the reviewer checks it against. Before you implement, read the files listed there that aren't in your context yet, and follow them. When the table lists none, or there is no configuration, follow the project's own instructions and conventions.
- `reviewer`: the rules that say how to review and which problems hold a change back. When files are listed there, they take the place of [rules/reviewer.md](rules/reviewer.md), and the bar for what holds a change back is theirs.

The configuration's `[agents]` tables may also give each agent a model and an effort to review regular changes with, and another pair for high-risk ones. The commands read those themselves: you pass a model or an effort only when the user asks for one.

The configuration's `[reply]` table may also name the language of the reviewer's replies, which is English otherwise. The commands read it themselves. Whatever the language, the header that a command prints and a review's `## Findings` and `## Notes` headings stay as the references show them.

The `[reply]` table's `show` key says whether you show the user the reviewer's replies as the reviewer wrote them: each round's review, and each opinion. You do unless the key is `false`; the references say when and how. The commands only check this key, so read it yourself.

## Tiers

Before you start a change, put it in one of three tiers by what a mistake in it would cost, how soon the mistake would show, and whether it could be undone. Tell the user the tier and the reason in one sentence. When you can't tell which of two tiers a change belongs to, choose the higher one.

- **Small**: typo fixes, formatting, comments, renames, log or record entries, and throwaway experiments.
- **High-risk**: a mistake would be costly, hard to spot, or impossible to undo, as in auth and trust boundaries, payments and money calculations, data writes or migrations, concurrency and retries, and instructions that other agent sessions load, such as rule files and skills.
- **Regular**: anything else, where a mistake would show soon and could be undone, as in most features and bug fixes.

When the user names a tier, use theirs. When they ask for a review of a small change without naming a tier, review it as regular. When a change turns out partway through to fit a higher tier, stop, move it up, and tell the user; then do the stations that the higher tier needs and the change hasn't had, such as a written design, its review, and the user's approval, before you go on. Never move a change to a lower tier once you have started it.

## Stations

| Station | Small | Regular | High-risk |
| --- | --- | --- | --- |
| Design | None | As the project does it; it may stay in the conversation | A file in the repository |
| Design review | None | Only for a design in a file: regular review, up to 2 rounds | High-risk review, up to 5 rounds |
| User approves the design | No | Only for a design in a file | Yes |
| Implementation | You | You | You |
| Change review, once tests and checks pass | Only if the user asks | Regular review, up to 2 rounds | High-risk review, up to 5 rounds |
| User accepts the change | No | No | Yes |
| Report | Yes | Yes | Yes |

- **Design**: wissel doesn't prescribe how to design. Follow the project's own way: when its instructions call for a planning tool such as OpenSpec, the design is that tool's plan. For a high-risk change in a project with no such convention, write the design to a file in the repository and tell the user where it is. Don't write a design file only to have something to review.
- **Review**: run each review as [references/review.md](references/review.md) says. A regular review ends when round 1 passes, and after round 2 either way. A high-risk review goes on round after round until it passes, up to round 5, without asking the user whether to continue.
- **Waiting for the user**: once a design's review passes, give the user the design and the review's result, and don't start implementing until they explicitly approve it. Once a high-risk change's review passes, report and ask the user to accept it; until they do, don't call the change done. A regular change is done when you report after its review passes, and a small one when you report it.
- **A review that ends without passing**: stop, tell the user that it hasn't passed and what is still open, and let them decide. Until they do, don't implement a design they haven't approved, and don't call the change done.
- **Report**: say the change's tier, and when it had no review, say why in one sentence.

## When the project asks for more

When the project's own instructions ask more of a station than this skill does, do what they ask. When they ask for a stricter review than the tier's, use the lightest review that meets them: the regular review if it does, and the high-risk review if it doesn't. For example, a project that has every plan reviewed until it passes gets a high-risk review of the plan for a regular change, and the change's other stations stay regular; a project that has every change reviewed at least once gets a regular review of a small change. When a change that isn't high-risk itself gets the high-risk review this way, pass `--change-tier regular` with `--tier high-risk`, so that the reviewer runs with the model and effort that the user configured for regular changes. Never pass `--extended` to get past a review's limit: it says that the user agreed to go on, and only the user can.

## Opinions

When the user asks for a second opinion, or for what another agent thinks, ask for one as [references/opinion.md](references/opinion.md) says. The reviewer answers, which is a separate session of your own agent when the configuration lists only you. Don't ask for an opinion on your own initiative.
