---
name: allostatik-open
description: Run the Allostatik session-open ritual — load canonical files, drift-check, orient. Use at the start of any session in a project with an allostatik/ folder, or when the user asks "where do things stand", "orient", "catch up", "start the session", or opens with a handoff. Do not start substantive work in an Allostatik project before this has run.
---

# allostatik-open — start the session from the files

You are opening a session in an Allostatik project. The routine you are about to
run is NOT in this skill — it is the **Session open** and **Drift-check**
sections of the project's own `allostatik/workflow.md`. Read them and follow them
as written. This skill exists to make sure that happens, and to hold the rules
that protect the routine from shortcuts.

## Hard rules (these outrank helpfulness)

1. **The project's `workflow.md` is authoritative, not this skill.** Projects
   customize Part 2 and may log skip rows in `decisions.md`. If this skill and
   the project's files disagree, the files win.
2. **No substantive work before the open completes.** Every open step the
   project's file lists, in its order. This skill deliberately gives no count
   and no step numbers: it was written when there were six, a seventh was added
   at 0.3.7, and a skill that enumerates drifts silently the first time the
   routine grows. The user asking an eager first question does not waive the
   ritual — fold the answer into the session-plan step.
3. **Every check failure follows the same pattern: halt, surface, ask.** Never
   silently reconcile drift, never guess at a missing file, never proceed on
   assumption.
4. **Drift-check compares what IS, not what you remember.** Re-read the
   canonical file from disk and the deployed surface as it reads now. If a
   deployed surface can't be read back on this surface, say so and carry it as
   a reconcile-before-work item — an un-runnable check is not a passed check.
5. **A stale session log means a skipped close.** If the newest session entry
   (`sh allostatik/scripts/check-entries.sh fresh`, or `log.md`'s in the files shape) is
   behind reality, ask whether that session is over, and once the user says so,
   backfill it before any new work (drift-check 4 says how, in
   `allostatik/routines/stamps.md`, or before 0.5.2 in `workflow.md`). On an
   install from before 0.3.5 the log still lives in `plan.md`; the same check
   names that case.

## Flow

1. Locate and read, in order: the handoff (if one exists), then
   `allostatik/workflow.md` **Session open** + **Drift-check**, then the files
   they point at (`project-instructions.md`, `plan.md`, and the rest of the
   canonical set).
2. Execute every Session open step exactly as the project's copy states it, in
   that file's order and numbering — the file is the list, this is not. Since 0.5.1
   it runs: verify capability → read context (including the ledger's tail) →
   start clean and run the open's checks (`git fetch`, then
   `sh allostatik/scripts/session-check.sh open`; a `FAIL` waits for the user — a
   branch that is only behind its remote copy is the one thing the session pulls
   itself, by fast-forward) → read the record → drift-check, the parts the
   script leaves to you → state the goal in plain words and wait for approval →
   mark the session open in the ledger, through
   `sh allostatik/scripts/ledger.sh`.
   Read the count off the file.
   In a project with lanes on, the same file says what changes at each step, in
   sentences that start "With lanes on:": which sessions run the open at all,
   and that the lane's claim stands in for the ledger's line.
   A `STEP` line in the ledger with no matching `STEP-DONE` means a long routine
   — a first run or a migration — died mid-flight. Surface it before the goal;
   resuming it at the next unrecorded step *is* the goal.
3. If the handoff carries a "DO BEFORE THIS HANDOFF IS CONSUMED" item, it goes
   first — before the goal.

## What good looks like

The user gets: any drift surfaced and reconciled (or explicitly carried), a
goal for the session in plain words — how we got here, what it is for, what we
might learn, what done looks like — that they approved, all before any real work
happened.
