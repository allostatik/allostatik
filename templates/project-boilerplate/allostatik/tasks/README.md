# Tasks

A task is one piece of work that outlives a session, written down so that any session can pick it up. One task, one file: `allostatik/tasks/<id>.md`, where the id is a short name in lower case with hyphens, as `fix-session-timeout`. The file says what the work is for, how anyone will know it is finished, and where it stands.

Most work needs no task file: a change that fits in one session and is undone by a revert is made in the session. Write one for work that spans sessions, that waits on something, or that the user asks to have written down. `plan.md` keeps the order of the work, and a plan item points at its task file.

An empty folder is correct at the first session. These rules are the project's own to change.

## The header

A task file starts with a header: a line `---`, one `key: value` per line, and a closing `---`. A value of `—`, or nothing, means unset.

    ---
    id: fix-session-timeout
    title: Idle sessions are logged out after twenty minutes, not sixty.
    state: queued
    depends-on: —
    touches: src/session.py, docs/config.md#timeouts
    trigger: —
    ---

- `id`: the file's name without `.md`.
- `title`: one plain sentence.
- `state`: `queued`, waiting to be picked up; `parked`, waiting on its `trigger` (a date, a fact that can be checked, or the user's call); `done`; or `released`, given up, with the reason under *Where it stands*.
- `depends-on`, where used: the ids of the tasks that come first, separated by commas.
- `touches`, where used: the files the work will edit or create, as paths from the project root, separated by commas. `<path>#<heading>` is one section of a file, its heading in lower case, punctuation dropped, spaces as hyphens. A path ending in `/` is a whole folder. Two tasks in flight share no entry.

`grep -H '^state: ' allostatik/tasks/*.md` shows every task and its state.

## The sections

After the header come `## ` headings. Three are worth having; add others as the task needs them.

**`## Objective`** says why the task exists, in the user's own words.

**`## Done looks like`** is the finish line, written as commands. Each is a list item whose line starts with a dash, a space and a backtick: one command in backticks, then what it shows.

    - `sh tests/session-timeout.sh` — a session idle for thirty minutes is still logged in.

A command passes when it exits 0. Write the finish line before the work, run it, and see it fail: a check that already passes checks nothing. When the work is finished, run it again and see it pass. Keep any file a check runs out of `touches`, so the work cannot move its own finish line.

**`## Where it stands`** is kept while the task spans sessions, and rewritten at each close: what is done and checked, what comes next, and the first thing to do on picking it up.

## A question for the user

A question that comes up mid-work goes under *Where it stands*, on a line of its own that starts `Question for the user:`, with the options and a default. Take the default only when the choice can be undone and does not change the quality of the work. Otherwise that part waits, and the rest goes on. When the user answers, rewrite the line to start `Ruled <YYYY-MM-DD>:`, with their words.

## When a task is done

A task is done when every command under *Done looks like* passes, run now and not remembered. Set `state: done`. The file stays where it is, and satisfies any `depends-on` that names it.

## With lanes on: workers and the guard

This half is for a project with lanes on, one that holds `allostatik/scripts/lanes.sh`. Any other project skips it.

There, a session can hand a task to a **worker**: a session that takes one task on its own branch, `task/<id>`, writes only that branch, and hands it back to be merged. The steps are in the lane routine, `allostatik/workflow-lanes.md`: `## A worker's steps`, and `## Merging a worker's work` for the session that takes the work in. Each step there has its git command, so none needs a script. This half says what those steps need from the task file.

**The header gains two states and three keys, and `touches` is required.**

- `state: claimed` is a task handed to a worker. `state: review` is one finished on its branch and waiting for its merge.
- `parent`: the lane the work returns into, as `parent: session`. Unset means the main branch. `lanes.sh` reads `parent` and `state` to name a lane's live workers.
- `approved`: the user's yes to the brief, as `<YYYY-MM-DD> <name>`. A worker has no one to ask, so the yes comes before the work.
- `as-of`: the commit the brief was last checked against. The worker's branch starts there, and the worker stops if a file in `touches` has changed since.

**The brief says more, because a worker has no one to ask.** Beside the three sections above it has `## Start here`, `## How we got here`, `## What we might learn`, `## Questions for the user`, `## Constraints`, `## Out of scope`, `## Blast radius`, `## Process` and `## Read first`. The worker's report goes under `## Integration note`, as the worker's steps say.

**The finish line is recorded failing before the work.** Under each command goes one line, indented two spaces, with the date, the exit code and the command's fingerprint:

      - failed 2026-03-02: exit 1 · sha256:15b07fc9913b

The fingerprint is the first 12 characters of the command's SHA-256: `printf '%s' 'sh tests/session-timeout.sh' | shasum -a 256` (`sha256sum` where there is no `shasum`). A command edited after it was recorded no longer matches, so the edit shows.

**The guard is three checks before a merge.** The session that merges makes them, never the worker:

1. The branch stayed inside its task's files: it changed only its `touches`, as the parent's copy of the task file names them, and its own task file.
2. It left its finish line alone: the commands and their fingerprints are the parent's, unchanged.
3. The finish line passes on the merged result, not only on the branch.

A branch that fails one goes back to a worker. One that passes is merged with a merge commit, and the task is set `done` on the parent's branch.

**`allostatik/scripts/tasks.py` is an offered script that runs the same checks**, for a project with Python 3.9 or newer. It prints the task list and the open questions, records a finish line failing (`--record`), and makes the guard's three checks on a trial merge (`--verify`). Its top comment says what else it does, and what more it asks of a brief. On GitHub, `.github/workflows/allostatik-guard.yml` runs `--verify` on each pull request from a task's branch: a signal, while the merging session's own check stays the gate. Both are offered when lanes are turned on (`LANES.md` in the tool's repo), behind the `guard` setting, and are the project's own once placed.
