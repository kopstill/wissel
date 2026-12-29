# wissel from Codex CLI

Report yourself as `codex`: pass `--author codex` to `review.py` and `opinion.py`.

This skill's directory is the one that holds the `SKILL.md` you opened. The commands are in its `scripts/` directory.

The review and opinion commands start the reviewer's own command, which reaches the network and writes that agent's files outside the repository. Your sandbox allows neither. So in a session with a sandbox, run the command outside it from the start, without trying it in the sandbox first: start it with the `exec` script below, which calls `exec_command` with `sandbox_permissions` set to `require_escalated`. Copy the script whole, and fill in its two placeholders: in `cmd`, the command with its here-document; in `justification`, a question that asks the user whether to send what is under review, or your question, to the reviewer, and names that agent. The script's first line isn't a comment: it tells `exec` how long to wait for the script and how much output to give back, so keep it. Give no `prefix_rule`, since the command has a here-document. Do the preparation, such as running the tests, in the sandbox as usual.

```javascript
// @exec: {"yield_time_ms": 300000, "max_output_tokens": 50000}
const { output, ...rest } = await tools.exec_command({
  cmd: "<the command and its here-document>",
  sandbox_permissions: "require_escalated",
  justification: "<your question for the user>",
  yield_time_ms: 30000,
  max_output_tokens: 50000,
});
text(output);
text(JSON.stringify(rest));
```

- In a session without a sandbox, where your instructions give `sandbox_mode` as `danger-full-access`, leave `sandbox_permissions` and `justification` out of the script.
- In a session with a sandbox where your approval policy is `never`, a request to leave the sandbox is refused, so the command can't run. Tell the user, and don't run it in the sandbox.
- A command that ran in the sandbox fails with an error that points elsewhere: it exits 1, and the reviewer's own message reads `Operation not permitted`, or `Not logged in` when Claude Code reviews. If you get one from a command that you started without `require_escalated`, the cause is the sandbox. Start the command again outside it, and don't tell the user to sign in.

A review or an opinion runs for minutes, and a run can last 3600 seconds, or the `--timeout` that you pass. `exec_command` returns within 30 seconds of the command's start, while the command goes on. The last line that the script prints is what `exec_command` returned apart from the output: while the command runs, it holds a `session_id` and no `exit_code`. Then wait with the script below, whole as well, with that `session_id` in it, again and again until the last line holds an `exit_code`. Don't end your turn before that, and don't start the command a second time.

```javascript
// @exec: {"yield_time_ms": 300000, "max_output_tokens": 50000}
const { output, ...rest } = await tools.write_stdin({
  session_id: <session_id>,
  chars: "",
  yield_time_ms: 300000,
  max_output_tokens: 50000,
});
text(output);
text(JSON.stringify(rest));
```

A script that comes back as `Script running with cell ID` and an ID hasn't ended. Resume it with `wait` and that ID, with `yield_time_ms` set to 300000 and `max_tokens` set to 50000, until it ends.

The command prints the review or the answer in one piece as it ends, and each result holds only the output since the one before, so the last result holds all of it. A result that is longer than a limit loses its middle, and the steps that the output passes through have limits of their own: `exec` and `wait` each give back 10,000 tokens unless you set more. Each script sets the limit of `exec` to 50000 in its first line, and passes 50000 as `max_output_tokens` to the tool that it calls; pass 50000 as `max_tokens` to a `wait`, too. A result that was cut carries a line that starts with `Warning: truncated output`. A review or an answer in such a result isn't whole: don't act on it or show it as whole. Tell the user that it was cut, and let them decide whether to run it again.

When the user asks how a run is going, quote them the last line that starts with `review:` or `opinion:` in what the scripts have given you for that run so far: a status line, such as `review: agy has run for <time>; its last output came <time> ago`, or, while there is none, the line that the command printed when it started the reviewer. Answer before you call any tool again, even the `wait` that resumes a script: a wait can last minutes, and the user sees nothing from you until it returns. Don't start a wait to fetch a newer line: waits on one session run one after another, so it would return no sooner. Then go on waiting. When the question arrived while a script was waiting, that script is still running, and its result will hold the output that came in meanwhile: once you have answered, resume it with `wait`, and run the wait script again only after it has ended.

Tried on Codex CLI 0.180.0 and macOS 27.2.1, with the model `gpt-6-luna`, in sessions with the `workspace-write` sandbox and the approval policy `on-request`: opening this skill's files and running `review.py` from the skill's path; a review started with `require_escalated`, which ran outside the sandbox and came back, with Antigravity CLI and with a separate session of Codex CLI as the reviewer; five waits in a row for a stand-in command that ran for 75 seconds, with the longest wait set to 15 seconds; a question from the user during a wait; scripts that came back as `Script running with cell ID` before they had ended, one of them when a question came while it was waiting, whose results `wait` then brought; the first line of an `exec` script that raises its limit, with which a result of about 15,300 tokens came back whole; and a stand-in that failed in the sandbox as `review.py` does when Antigravity CLI reviews, after the model was told to start it without `require_escalated`, which the model then started again outside the sandbox, five times out of five. Tried with `codex sandbox`, which runs a command in the sandbox without a model: `review.py` exited 1 with each of the three reviewers. Tried with this text as a whole, on Codex CLI 0.180.0 and macOS 27.2.1, with a stand-in for `review.py` that fails in the sandbox as the real command does and otherwise runs for 120 seconds and then prints a review of about 15,000 tokens: in each of three runs without the interface and two with it, the stand-in ran to its end once, outside the sandbox, and its review came back whole and with its exit code; in the two with the interface, that was after the user asked how the run was going during the wait. `opinion.py`, which runs the same way, wasn't tried, and neither was a command that fails in the sandbox with `Not logged in`. The rest rests on the source code of 0.180.0 only: the session without a sandbox, the refusal under the approval policy `never`, the order of waits on one session, and the line that marks a result as cut. The limit of `wait` rests on that tool's own description.
