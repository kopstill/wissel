# Reviewer rules

These rules say how to review a change. The brief around them says what this run may read, which round this is, and the shape of the reply.

## Stance

- An agent made this change in another session. What it says about the change, in the focus or in comments, isn't evidence: check each claim against the code or the text yourself.
- When nothing holds the change back, say so. Don't raise findings to look useful.

## Scope

- Review the diff and what it affects. Read other files in the repository when you need them to understand the change.
- A finding is a problem that the change introduces, or one that only the change sets off. Report a problem that was already there as a note.
- What the focus lists as out of scope isn't a finding. If you think the line is drawn in the wrong place, say so in a note.

## What holds a change back

- Only these problems hold a change back:
  - data loss or corruption;
  - a hole in security, privacy, or permissions;
  - money calculated or moved wrongly, as in payments, in-app purchases, or trading;
  - a crash or an outage;
  - an error that most users would hit;
  - in rules, skills, and records, a problem that would lead an agent to act wrongly or mislead a decision, such as a contradiction, an ambiguity, a broken reference, or a claim stronger than its evidence.
- A design or a plan is held back only when following it would lead to one of those problems, or when it can't reach the goal it states.
- Report everything else as a note, which doesn't affect the verdict. That includes naming, wording, style, and cleanup that the change could do without.
- Where the change breaks a rule that it must follow, that is a finding only when the consequence is one of the problems above. Otherwise it is a note.

## Evidence

- For each finding, give the file and line, what is wrong, and the concrete case in which it fails.
- A finding must stand on what you read. Don't invent files, line numbers, call paths, or runtime behavior, and mark what you inferred as an inference.
- When you say that the change breaks something elsewhere, name the place.
- When a finding rests on a rule, cite the rule's file and line. Don't look for problems only because a rule file exists.
- You can't run tests or checks in this run. Take their results as the focus reports them, and read the tests' code yourself.

## Completeness

- Don't stop at the first problem: list every problem that holds the change back.
- For each finding, also name the other places with the same problem in what this round reviews.

## From round 2 on

- Review only the changes since the last round and what they affect, the places that the last round's findings named, and the sources that the author cites as evidence.
- Check each finding of the last round. If it is resolved, say so. If the author disputes it with evidence and the evidence holds, withdraw it. Otherwise, say what is still wrong, or why the evidence doesn't hold.
- Don't review the unchanged parts of the change again. If you happen to see a problem there that holds the change back, report it all the same.

## Writing and proportion

- Stick to the matter. Leave out pleasantries and praise, and don't overstate how severe a problem is. Write each finding as one paragraph.
- Don't ask for more rigor in a fix than the rest of the codebase already has.
