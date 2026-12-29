# Asking for a second opinion

`scripts/opinion.py` asks the reviewer for its view on one question, in a separate session that may only read. The reviewer is the first agent on the list in the user's configuration that isn't you, or a separate session of your own agent when the list holds only you. It gives no verdict, and nothing loops on it: you take the answer to the user.

## When to ask

Ask only when the user asks for a second opinion or for what another agent thinks. Don't ask on your own initiative, also not when you're unsure about a design choice: then tell the user what you're unsure of, and they can ask for an opinion.

## Write the question

The question holds everything that the reviewer needs to judge on its own:

- what is to be decided;
- the facts you know, and where each comes from;
- the constraints;
- the options you considered, side by side, each with what you know for and against it.

Leave out which answer you lean to: no "I think", no options ordered by preference, and no words that favor one of them. The reviewer can read the files in the directory it runs in, so point to files there rather than pasting them.

## Run it

Give the command the question on standard input, in a quoted here-document:

```bash
python3 <this skill's directory>/scripts/opinion.py --author <your name> <<'WISSEL_QUESTION'
<the question>
WISSEL_QUESTION
```

- Quote the marker, as in `<<'WISSEL_QUESTION'`: the shell then passes the question as you wrote it, with its quotes, backticks, and dollar signs. If a whole line of the question is the same as the marker, use another marker.
- `--author` is the name that your agent's reference gives. The command reads the user's configuration and picks the reviewer from its list.
- The run happens in the current directory, or in the one that `-C <directory>` names; it needn't be a git repository. The reviewer may read files there and nothing outside it.
- A run takes minutes. The command stops the reviewer when it has printed nothing for `--idle-timeout` seconds, 1800 unless you pass another, or when the run has lasted `--timeout` seconds, 3600 unless you pass another; a reviewer that is stopped gave no answer. While it runs, the command prints a line a minute on standard error that says how long the run has lasted and how long ago the reviewer last printed anything, or that it has printed nothing yet, such as `opinion: agy has run for 4 min; its last output came 35 s ago`. A reviewer prints nothing while its model thinks, which can take ten minutes or more. When the user asks how it is going, read the command's output so far the way your agent's reference says, and tell them what the last of those lines says; in the first minute, there is only the line that the command prints when it starts the reviewer. Don't read it otherwise. Run the command the way your agent's reference says. The command reaches the network, and the reviewer that it starts writes its own files outside the directory; if your agent can't run such a command for that long, ask the user first.
- The reviewer runs with the model and effort that the user's configuration gives it for regular changes: an opinion has no tier. Pass `--model` or `--effort` only when the user asks for a model or an effort for this run; either one applies to this run only. The command refuses, with exit 2, an `--effort` that it doesn't set for the reviewer. It sets none for Antigravity CLI, whose level is part of the model's name.

The command's standard output starts with two lines, `# Opinion` and `From: <agent>, <model>`. The `From:` line ends with `, effort <level>` when the command set an effort for the reviewer. The answer follows, and then a line on what the run used. When the command says on stderr that it has no usage to report, tell the user so, and don't work the numbers out another way. The status lines are on standard error, so where your agent gives you both streams as one, they come before these two lines.

When the command fails, it says why on stderr:

- **Exit 2**: the command line was wrong, or no question came on standard input. Fix the command and run it again.
- **Exit 1 before the reviewer ran**: a problem in the configuration, whose message starts with the configuration file's path; no such directory; the agent's command not found, or a settings file of its own that can't be read or used; an agent that wissel runs only on another operating system; a directory or a file that wissel can't give the agent to read, because of a character in its path; a question that makes the brief longer than the reviewer takes, which the message says with both lengths: shorten it, for example by naming files for the reviewer to read instead of quoting them; or Python older than 3.11. Fix the cause if it is yours to fix, and tell the user otherwise.
- **Exit 1, read-only boundary**: when the reason says that the read-only boundary didn't hold and not to rerun, don't rerun, and tell the user right away.
- **Any other exit 1**: the reviewer ran and gave no usable answer. Run the command once more, and if it fails again, tell the user the error.
- A command that your agent refused to start, for example because a permission or a sandbox escalation was denied, is for the user to settle: tell them instead of trying again.

## Tell the user

First show the user the reviewer's answer exactly as the command printed it, in full and set apart from your own words, for example as a block quote, and say who answered, as the `From:` line gives it. Don't summarize, translate, or shorten it. Then give your own judgment and reasons, say where the two differ, and let the user decide. When the `[reply]` table in the user's configuration sets `show = false`, don't show the answer as written: give the reviewer's judgment, its reasons, what it would check, and where it isn't sure in your own words instead. Don't ask again to make the two views agree; ask a follow-up only when the user asks for one. Give the run's usage as the command printed it.
