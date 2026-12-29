# wissel from Claude Code

Report yourself as `claude`: pass `--author claude` to `review.py` and `opinion.py`.

This skill's directory is the base directory that Claude Code names when it loads the skill. The commands are in its `scripts/` directory.

A review or an opinion can outlast a foreground command: the Bash tool waits at most 600 seconds, and a run can last 3600 seconds, or the `--timeout` that you pass. Start the command with the Bash tool and `run_in_background: true`, with its here-document as in a foreground command, then wait for the completion notification without polling. The notification names an output file; read it for the command's output, which ends with the line on what the run used, and check the exit code that the notification gives.

When the user asks how a run is going, read the output file that the Bash tool named when it started the command. Its last line that starts with `review:` or `opinion:` says how long the run has lasted and how long ago the reviewer last printed anything; in the first minute, it only says that the reviewer was started.

The command starts the reviewer's own command, which reaches the network and writes that agent's files outside the repository. With the Bash tool's sandbox off, this works. With the sandbox on, it wasn't tried: if the sandbox stops the command, run it outside the sandbox, which the user has to allow.

Tried on Claude Code 2.1.346. A review started in the background with a here-document was tried on 2.1.351, with the Bash tool's sandbox off. Tried on 2.1.353: reading the output file of a background command while the command was still running.
