# wissel from Antigravity CLI

Report yourself as `agy`: pass `--author agy` to `review.py` and `opinion.py`.

This skill's directory is the one that holds the `SKILL.md` you loaded, whose path your instructions show. The commands are in its `scripts/` directory.

A review or an opinion runs for minutes, and a run can last 3600 seconds, or the `--timeout` that you pass. Run the command with your `run_command` tool, with `WaitMsBeforeAsync` set to 10000 and `NotificationTimeoutSeconds` set to 300 more than that limit, which is 3900 unless you pass a `--timeout`, and with its here-document, as [review.md](review.md) and [opinion.md](opinion.md) show it. The command then goes on in the background as a task, and the system notifies you when it finishes: wait for that notification, without polling and without setting timers. The notification gives the exit code and the command's output, which ends with the line on what the run used, and it names the task's log file. If the output in the notification looks cut short, read the log file.

If instead you're notified that the command is still running after `NotificationTimeoutSeconds`, it has run well past its own time limit: tell the user.

When the user asks how a run is going, call `manage_task` with `Action` set to `status` for the command's task. The log output that it returns ends with the command's last status line, which says how long the run has lasted and how long ago the reviewer last printed anything; in the first minute, it only says that the reviewer was started.

With the terminal sandbox on, a command in the sandbox can't start the reviewer's command: `review.py` then exits 1 and reports `Operation not permitted`, which was tried on 1.5.32. So run the review or opinion command as a command of its own with `BypassSandbox` set, without trying it in the sandbox first. That needs the user's approval, or a setting of theirs that allows it. Do the preparation, such as running the tests, in the sandbox as usual. A command in the sandbox also can't read this skill's files in `~/.agents/skills`, which was tried on 1.6.3: read them with your file-reading tool.

Tried on Antigravity CLI 1.5.30: the skill's path, and the waiting with a command that ran for 150 seconds.

Tried on 1.6.0, in runs without an interface, with the terminal sandbox on and the permission preset Auto: reading this skill's files from its installed copy with the file-reading tool, and running `review.py` with `BypassSandbox` and a here-document, which started without asking for approval. Claude Code reviewed in one run, and a separate session of Antigravity CLI in the other. Tried on 1.6.1, in a run without an interface: `manage_task` with `status` returned the lines that a background command had printed so far. Tried on 1.6.3, in a run without an interface, with the terminal sandbox on and the permission preset Auto: reading this skill's files with the file-reading tool from a copy in `~/.agents/skills`, and running `review.py --help` from that copy with `BypassSandbox`.
