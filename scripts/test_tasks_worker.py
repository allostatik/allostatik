#!/usr/bin/env python3
"""test_tasks_worker.py — check the worker's half of scripts/tasks.py: --claim, --start, --close (s134).

Each case builds a throwaway git repository holding a small project (allostatik/plan.md,
the ledger, one task file, a few files the task touches) and runs the script in it.
Written before the modes exist, and run once against nothing to show every case failing.

Needs git 2.38 or newer, for the trial merge (`git merge-tree --write-tree`). On an older
git it exits 125, which `tasks.py` reads as "cannot run here", never as a failure.

Run from the repo:  python3 scripts/test_tasks_worker.py     (~5 s)
"""
import atexit, datetime, hashlib, os, platform, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# Lifted at 0.4.0 from the suites of the project tasks.py was written in, where the script sat at
# scripts/tasks.py. Here each case runs the copy that ships, which a project places at
# allostatik/scripts/tasks.py when it takes the guard (LANES.md).
SCRIPT = os.path.join(os.path.dirname(HERE), "templates", "lanes", "allostatik", "scripts", "tasks.py")
TODAY = datetime.date.today().isoformat()
failures = []

version = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
if tuple(int(x) for x in re.search(r"(\d+)\.(\d+)", version).groups()) < (2, 38):
    print("test_tasks_worker: needs git 2.38 or newer for `git merge-tree --write-tree`; this is " + version)
    sys.exit(125)

def case(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name)
        if detail: print("     " + detail.strip().replace("\n", "\n     ")[:1500])

def fp(cmd): return hashlib.sha256(cmd.encode("utf-8")).hexdigest()[:12]

SECS = ["Start here", "How we got here", "Objective", "What we might learn", "Done looks like",
        "Questions for the user", "Constraints", "Out of scope", "Blast radius", "Process", "Read first"]
PLAN = "# Plan\n\n<!-- BEGIN tasks -->\n<!-- END tasks -->\n"
DOC = "# Doc\n\n## One\n\nfirst\n\n## Two\n\nsecond\n"

def task(state="queued", asof="—", touches="a.txt", checks=("grep -q done a.txt",), note="", approved="2026-10-23 Ana"):
    t = ("---\nid: a\ntitle: Do a.\ncategory: test\nstate: %s\napproved: %s\nupdated: 2026-10-22 s8\n"
         "as-of: %s\ndepends-on: —\ntouches: %s\nblast-radius: local, reversible\nneeds: shell\n"
         "size: 1 session\nstrategy: dependency\ntrigger: —\ndiscovered-from: —\n---\n" % (state, approved, asof, touches))
    for s in SECS:
        t += "\n## %s\n\n" % s
        if s == "Done looks like":
            for c in checks: t += "- `%s` — it holds.\n  - failed 2026-10-23: exit 1 · sha256:%s\n" % (c, fp(c))
        else: t += "Text.\n"
    return t + "\n## Where it stands\n\n## Integration note\n" + (note and "\n" + note + "\n")

def git(d, *a, check=True):
    p = subprocess.run(["git"] + list(a), cwd=d, capture_output=True, text=True)
    if check and p.returncode != 0: raise RuntimeError("git %s: %s" % (" ".join(a), p.stderr))
    return p.stdout.strip()

TF = os.path.join("allostatik", "tasks", "a.md")

def write(d, rel, text):
    os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
    open(os.path.join(d, rel), "w").write(text)

def read(d, rel): return open(os.path.join(d, rel)).read()

def commit(d, msg="c"):
    git(d, "add", "-A"); git(d, "commit", "-qm", msg); return git(d, "rev-parse", "--short", "HEAD")

def repo(touches="a.txt", checks=("grep -q done a.txt",), ledger="OPENED s9 2026-10-23\n", approved="2026-10-23 Ana"):
    """A committed project on main; the task's as-of is the first commit. Returns (dir, as-of)."""
    d = tempfile.mkdtemp()
    atexit.register(shutil.rmtree, d, True)   # leave no folder behind (s165: 12,830 had piled up)
    git(d, "init", "-q", "-b", "main"); git(d, "config", "user.email", "t@t"); git(d, "config", "user.name", "t")
    write(d, "allostatik/plan.md", PLAN); write(d, "allostatik/session-ledger.md", ledger)
    write(d, "a.txt", "start\n"); write(d, "b.txt", "other\n"); write(d, "doc.md", DOC)
    write(d, TF, task(touches=touches, checks=checks, approved=approved))
    asof = commit(d, "base")
    write(d, TF, task(asof=asof, touches=touches, checks=checks, approved=approved))
    commit(d, "approve")
    return d, asof

def tasks(d, *a):
    return subprocess.run([sys.executable, SCRIPT, "--root", d] + list(a), cwd=d, capture_output=True, text=True)

def out(p): return p.stdout + p.stderr

def claimed(touches="a.txt", checks=("grep -q done a.txt",)):
    """A repo where the task is claimed on main and the worker is on its branch."""
    d, _ = repo(touches, checks)
    p = tasks(d, "--claim", "a")                 # a failed claim still gets a branch, so each case fails on its own
    sha = commit(d, "claim a") if git(d, "status", "--porcelain") else head(d)
    git(d, "checkout", "-q", "-b", "task/a")
    return d, sha, p

def head(d): return git(d, "rev-parse", "--short", "HEAD")

# ---------- --claim: run by the integrator on main ----------

# C1. A ready task on a clean main: claimed, as-of moves to main's head, updated carries the ledger's session.
d, asof = repo()
before, main_head = read(d, TF), head(d)
p = tasks(d, "--claim", "a")
want = before.replace("state: queued", "state: claimed").replace("as-of: %s" % asof, "as-of: %s" % main_head) \
             .replace("updated: 2026-10-22 s8", "updated: %s s9" % TODAY)
case("C1 --claim exits 0 and says the branch to start", p.returncode == 0 and "task/a" in p.stdout, out(p))
case("C1 --claim writes state, as-of and updated, and nothing else", read(d, TF) == want, read(d, TF))

# C2. Off main, --claim refuses and writes nothing.
d, _ = repo(); git(d, "checkout", "-q", "-b", "other"); before = read(d, TF)
p = tasks(d, "--claim", "a")
case("C2 --claim off main refuses, says main, writes nothing",
     p.returncode == 2 and "main" in p.stderr and read(d, TF) == before, out(p))

# C3. A task that is not ready is not claimed, with --ready's reasons.
d, _ = repo(approved="—"); before = read(d, TF)
p = tasks(d, "--claim", "a")
case("C3 an unapproved task is not claimed, and the reason says so",
     p.returncode == 1 and "not approved" in p.stdout and read(d, TF) == before, out(p))

# C4. Uncommitted changes block a claim.
d, _ = repo(); write(d, "b.txt", "dirty\n"); before = read(d, TF)
p = tasks(d, "--claim", "a")
case("C4 uncommitted changes block a claim", p.returncode == 1 and "uncommitted" in p.stdout and read(d, TF) == before, out(p))

# C5–C6. A touched file changed since as-of blocks the claim; an untouched one does not.
d, _ = repo(); write(d, "a.txt", "moved\n"); commit(d); before = read(d, TF)
p = tasks(d, "--claim", "a")
case("C5 a touched file changed since as-of blocks the claim, naming it",
     p.returncode == 1 and "a.txt" in p.stdout and "as-of" in p.stdout and read(d, TF) == before, out(p))
d, _ = repo(); write(d, "b.txt", "moved\n"); commit(d)
p = tasks(d, "--claim", "a")
case("C6 an untouched file changed since as-of does not block", p.returncode == 0, out(p))

# C7. A section entry: a change in another section does not block; a change in its own does.
d, _ = repo(touches="doc.md#two"); write(d, "doc.md", DOC.replace("first", "FIRST")); commit(d)
p = tasks(d, "--claim", "a")
case("C7 a change outside the touched section does not block", p.returncode == 0, out(p))
d, _ = repo(touches="doc.md#two"); write(d, "doc.md", DOC.replace("second", "SECOND")); commit(d)
p = tasks(d, "--claim", "a")
case("C7 a change inside the touched section blocks, naming it", p.returncode == 1 and "doc.md#two" in p.stdout, out(p))

# C8. An as-of that is not a commit here blocks the claim.
d, asof = repo(); write(d, TF, read(d, TF).replace("as-of: %s" % asof, "as-of: 0000000")); commit(d)
p = tasks(d, "--claim", "a")
case("C8 an as-of that is not a commit blocks the claim", p.returncode == 1 and "as-of" in p.stdout, out(p))

# C9. No OPENED line in the ledger: nothing to date the edit with, so it refuses.
d, _ = repo(ledger="# ledger\n"); before = read(d, TF)
p = tasks(d, "--claim", "a")
case("C9 no session in the ledger refuses and writes nothing",
     p.returncode == 2 and "ledger" in p.stderr and read(d, TF) == before, out(p))

# ---------- --start: run by the worker on its branch; checks only ----------

# S1. Claimed, on task/a, clean, nothing touched moved on main: start ok, and nothing written.
d, sha, pc = claimed(); before = read(d, TF)
p = tasks(d, "--start", "a")
case("S1 --start passes on a fresh claim", p.returncode == 0 and "start ok" in p.stdout, out(p) + out(pc))
case("S1 --start writes nothing", p.returncode == 0 and read(d, TF) == before and git(d, "status", "--porcelain") == "", git(d, "status", "--porcelain"))

# S2. On main, not its branch.
d, sha, _ = claimed(); git(d, "checkout", "-q", "main")
p = tasks(d, "--start", "a")
case("S2 --start off task/a does not start, naming the branch", p.returncode == 1 and "task/a" in p.stdout, out(p))

# S3. A task that is not claimed does not start.
d, _ = repo(); git(d, "checkout", "-q", "-b", "task/a")
p = tasks(d, "--start", "a")
case("S3 an unclaimed task does not start", p.returncode == 1 and "claimed" in p.stdout, out(p))

# S4. Main changed a touched file after the claim.
d, sha, _ = claimed(); git(d, "checkout", "-q", "main"); write(d, "a.txt", "moved\n"); commit(d)
git(d, "checkout", "-q", "task/a")
p = tasks(d, "--start", "a")
case("S4 a touched file moved on main since as-of: does not start, naming it", p.returncode == 1 and "a.txt" in p.stdout, out(p))

# S5. Uncommitted changes.
d, sha, _ = claimed(); write(d, "a.txt", "dirty\n")
p = tasks(d, "--start", "a")
case("S5 uncommitted changes: does not start", p.returncode == 1 and "uncommitted" in p.stdout, out(p))

# S6. The finish line was edited after it was recorded.
d, sha, _ = claimed(); write(d, TF, read(d, TF).replace("grep -q done a.txt`", "true`", 1)); commit(d)
p = tasks(d, "--start", "a")
case("S6 an edited check: does not start", p.returncode == 1 and "edited" in p.stdout, out(p))

# ---------- --close: run by the worker on its branch ----------

PARTS = ["What changed", "What I did not do", "My doubts"]

TOP = "Goal: Make a.\nSplit: one worker, not split."   # the worker's two lines on top (s142, report-opens-with-goal)

def parts_note(parts=PARTS, empty=(), top=TOP):
    """An integration note: the worker's two lines on top (s142), then the six parts (s137, worker-report);
    a part in `empty` gets no line under it; top="" leaves the top lines out."""
    note = "\n\n".join("### %s\n\n%s" % (h, "" if h in empty else "Text.") for h in parts)
    return top + "\n\n" + note if top else note

def verified(n, sha, files):
    """The line --close writes between Goal: and Split:, from its own run (s142, report-opens-with-goal)."""
    return "Verified: %d check%s passed at %s; changed %s, all inside touches." % (n, "" if n == 1 else "s", sha, files)

def worked(touches="a.txt", checks=("grep -q done a.txt",), files=(("a.txt", "done\n"),), note=parts_note()):
    """Claimed, on task/a, the work committed, the integration note written."""
    d, sha, pc = claimed(touches, checks)
    for rel, text in files: write(d, rel, text)
    if note: write(d, TF, read(d, TF).rstrip("\n") + "\n\n" + note + "\n")
    return d, commit(d, "work")

# K1. The happy path.
d, work = worked(checks=("grep -q done a.txt", "test -f b.txt")); before = read(d, TF); main_before = git(d, "rev-parse", "main")
p = tasks(d, "--close", "a")
want = before.replace("state: claimed", "state: review").replace("updated: %s s9" % TODAY, "updated: %s s9" % TODAY)
for c in ("grep -q done a.txt", "test -f b.txt"):
    rec = "  - failed 2026-10-23: exit 1 · sha256:%s\n" % fp(c)
    want = want.replace(rec, rec + "  - passed %s worker at %s: exit 0 · sha256:%s\n" % (TODAY, work, fp(c)))
want = want.replace("Goal: Make a.\n", "Goal: Make a.\n" + verified(2, work, "a.txt") + "\n")
case("K1 --close exits 0 and says review", p.returncode == 0 and "review" in p.stdout, out(p))
case("K1 --close writes one pass line under each check, the Verified: line, the state and updated, and nothing else", read(d, TF) == want, read(d, TF))
case("K1 only the task file is left changed", git(d, "status", "--porcelain") == "M " + TF, git(d, "status", "--porcelain"))
case("K1 the trial merge leaves main and the index alone",
     p.returncode == 0 and git(d, "rev-parse", "main") == main_before and not os.path.exists(os.path.join(d, ".git", "MERGE_HEAD")), "")

# K2. An edit outside touches.
d, work = worked(files=(("a.txt", "done\n"), ("b.txt", "edited\n"))); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K2 an edit outside touches: not closed, naming the file, nothing written",
     p.returncode == 1 and "b.txt" in p.stdout and read(d, TF) == before, out(p))

# K3. A section entry: inside the section passes; outside it does not.
chk = ("grep -q THIS doc.md",)
d, work = worked(touches="doc.md#two", checks=chk, files=(("doc.md", DOC.replace("second", "THIS")),))
p = tasks(d, "--close", "a")
case("K3 an edit inside the touched section closes", p.returncode == 0, out(p))
d, work = worked(touches="doc.md#two", checks=chk, files=(("doc.md", DOC.replace("first", "THIS")),))
p = tasks(d, "--close", "a")
case("K3 an edit outside the touched section does not close, naming it", p.returncode == 1 and "doc.md" in p.stdout, out(p))
d, work = worked(touches="doc.md#three", checks=chk, files=(("doc.md", DOC + "\n## Three\n\nTHIS\n"),))
p = tasks(d, "--close", "a")
case("K3 a new section a touches entry names closes", p.returncode == 0, out(p))

# K4. A new file named in touches is allowed.
d, work = worked(touches="a.txt, new.txt", checks=("test -f new.txt",), files=(("new.txt", "hi\n"),))
p = tasks(d, "--close", "a")
case("K4 a new file named in touches closes", p.returncode == 0, out(p))

# K5. No integration note.
d, work = worked(note=""); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K5 an empty integration note: not closed", p.returncode == 1 and "Integration note" in p.stdout and read(d, TF) == before, out(p))

# K6. A check that fails.
d, work = worked(files=(("a.txt", "not yet\n"),)); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K6 a failing check: not closed, naming it, nothing written",
     p.returncode == 1 and "check 1" in p.stdout and read(d, TF) == before, out(p))

# K3b. A folder entry (s146, tasks/record-entries.md step 3): a new file inside it closes; one beside it does not.
d, work = worked(touches="a.txt, notes/", files=(("a.txt", "done\n"), ("notes/one.md", "x\n")))
p = tasks(d, "--close", "a")
case("K3b a new file inside a folder in touches closes", p.returncode == 0, out(p))
d, work = worked(touches="a.txt, notes/", files=(("a.txt", "done\n"), ("notes-old.md", "x\n")))
p = tasks(d, "--close", "a")
case("K3b a file whose name only begins like the folder does not close, naming it", p.returncode == 1 and "notes-old.md" in p.stdout, out(p))

# K7. A check that cannot run here (exit 125) refuses rather than reading as a failure.
d, work = worked(checks=("grep -q done a.txt", "exit 125")); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K7 a check that exits 125 refuses: it cannot run here", p.returncode == 2 and "cannot run here" in p.stderr and read(d, TF) == before, out(p))

# K8. The trial merge with main conflicts.
d, work = worked(); git(d, "checkout", "-q", "main"); write(d, "a.txt", "theirs\n"); commit(d); git(d, "checkout", "-q", "task/a")
before = read(d, TF)
p = tasks(d, "--close", "a")
case("K8 a conflict with main: not closed, naming the file",
     p.returncode == 1 and "conflict" in p.stdout and "a.txt" in p.stdout and read(d, TF) == before, out(p))

# K9–K10. Off its branch; uncommitted changes.
d, work = worked(); git(d, "checkout", "-q", "main")
p = tasks(d, "--close", "a")
case("K9 off task/a: not closed", p.returncode == 1 and "task/a" in p.stdout, out(p))
d, work = worked(); write(d, "a.txt", "done\nmore\n")
p = tasks(d, "--close", "a")
case("K10 uncommitted changes: not closed", p.returncode == 1 and "uncommitted" in p.stdout, out(p))

# K11. The finish line edited on the branch.
d, work = worked(); write(d, TF, read(d, TF).replace("grep -q done a.txt`", "grep -q d a.txt`", 1)); commit(d)
p = tasks(d, "--close", "a")
case("K11 an edited check: not closed", p.returncode == 1 and "edited" in p.stdout, out(p))

# K12-K15. The note's six parts (s137, worker-report): each present, each with a line under it, in order.
# The words are the worker's: K15 guards against a check that reads them, so it passes before the build too.
d, work = worked(note=parts_note(parts=[h for h in PARTS if h != "My doubts"])); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K12 a note missing a part: not closed, naming the part, nothing written",
     p.returncode == 1 and "My doubts" in p.stdout and read(d, TF) == before, out(p))

d, work = worked(note=parts_note(empty=("What I did not do",))); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K13 a part with nothing under it: not closed, naming the part, nothing written",
     p.returncode == 1 and "What I did not do" in p.stdout and read(d, TF) == before, out(p))

d, work = worked(note=parts_note(parts=[PARTS[1], PARTS[0]] + PARTS[2:])); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K14 parts out of order: not closed, saying so, nothing written",
     p.returncode == 1 and "order" in p.stdout and read(d, TF) == before, out(p))

d, work = worked(note=parts_note().replace("Text.", "Anything at all, in the worker's own words."))
p = tasks(d, "--close", "a")
case("K15 all three parts, in order, any words under them: closed", p.returncode == 0 and "review" in p.stdout, out(p))

# K16-K19. Three lines on top of the note (s142, report-opens-with-goal): `Goal:` and `Split:` are the worker's, on top,
# before `### What changed`, in that order; `Verified:` is --close's, written between them from its own run, never the worker's.
d, work = worked(note=parts_note(top="Split: one worker, not split.")); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K16 no Goal: line: not closed, naming it, nothing written",
     p.returncode == 1 and "Goal:" in p.stdout and read(d, TF) == before, out(p))

d, work = worked(note=parts_note(top="Split: one worker, not split.\nGoal: Make a.")); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K17 Split: before Goal:: not closed, saying order, nothing written",
     p.returncode == 1 and "order" in p.stdout and read(d, TF) == before, out(p))

d, work = worked(note=parts_note(top="").replace("### What changed\n\nText.", "### What changed\n\nText.\n\n" + TOP)); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K18 the two lines under a part, not on top: not closed, saying top, nothing written",
     p.returncode == 1 and "top" in p.stdout and read(d, TF) == before, out(p))

d, work = worked(note=parts_note(top=TOP.replace("\n", "\nVerified: whatever the worker says.\n")))
p = tasks(d, "--close", "a"); text = read(d, TF)
case("K19 --close writes Verified: between Goal: and Split: from its own run, replacing the worker's",
     p.returncode == 0 and text.count("Verified:") == 1 and "Goal: Make a.\n" + verified(1, work, "a.txt") + "\nSplit:" in text, text)

# K20-K23. A file's name is read whole, as git names it: one that holds a space, or a letter outside
# ASCII, is one name. Git's names were split on spaces, and git quoted a name outside ASCII.
SPACE, ACCENT = "docs/My Notes.md", "docs/café.md"
d, work = worked(files=(("a.txt", "done\n"), ("a.txt a.txt", "not in touches\n"))); before = read(d, TF)
p = tasks(d, "--close", "a")
case("K20 a new file `a.txt a.txt`, beside a.txt in touches: not closed, naming it whole, nothing written",
     p.returncode == 1 and p.stdout.strip().endswith("edited outside touches: a.txt a.txt") and read(d, TF) == before, out(p))
for n, name in (("K21", SPACE), ("K22", ACCENT)):
    d, work = worked(touches=name, checks=("grep -q done '%s'" % name,), files=((name, "done\n"),))
    p = tasks(d, "--close", "a")
    case("%s a task that edits only %s, which its touches name: closed, and Verified: names the file" % (n, name),
         p.returncode == 0 and "; changed %s, all inside touches." % name in read(d, TF), out(p))
d, work = worked(touches="a.txt, " + ACCENT, files=(("a.txt", "done\n"), (ACCENT, "ours\n")))
git(d, "checkout", "-q", "main"); write(d, ACCENT, "theirs\n"); commit(d); git(d, "checkout", "-q", "task/a")
p = tasks(d, "--close", "a")
case("K23 a conflict with main in %s: not closed, naming the file as it is" % ACCENT,
     p.returncode == 1 and p.stdout.strip().endswith("conflicts with main in: " + ACCENT), out(p))

# K24. A name that is not UTF-8 text, as a worker on Linux can commit one, under a folder touches names.
# The Verified: line holds it escaped, and the rest of the task file stays: it was left empty before. The
# file is in the commit and the index alone, since a disk may refuse such a name.
d, work = worked(touches="a.txt, docs/", files=(("a.txt", "done\n"),))
odd, blob = b"docs/caf\xe9.md", git(d, "hash-object", "-w", "a.txt").encode()
subprocess.run(["git", "update-index", "-z", "--index-info"], cwd=d, input=b"100644 " + blob + b"\t" + odd + b"\0", check=True)
git(d, "commit", "-qm", "a name that is not UTF-8")
subprocess.run(["git", "update-index", "-z", "--skip-worktree", "--stdin"], cwd=d, input=odd + b"\0", check=True)
before = read(d, TF); p = tasks(d, "--close", "a"); s = read(d, TF)
case("K24 a name that is not UTF-8, under a folder in touches: closed, and Verified: names it, escaped",
     p.returncode == 0 and "changed a.txt, docs/caf\\udce9.md, all inside touches." in s and len(s) > len(before), out(p) + "the task file: %d characters, then %d" % (len(before), len(s)))

# K25. A name that holds a line break writes no line of its own into the task file: the break is escaped.
d, work = worked(touches="a.txt, docs/", files=(("a.txt", "done\n"),)); odd = b"docs/x\nState: a line of its own.md\0"
subprocess.run(["git", "update-index", "-z", "--index-info"], cwd=d, input=b"100644 " + git(d, "hash-object", "-w", "a.txt").encode() + b"\t" + odd, check=True)
git(d, "commit", "-qm", "a name with a line break"); subprocess.run(["git", "update-index", "-z", "--skip-worktree", "--stdin"], cwd=d, input=odd, check=True)
p = tasks(d, "--close", "a")
case("K25 a name that holds a line break, under a folder in touches: closed, and Verified: names it on its one line",
     p.returncode == 0 and "changed a.txt, docs/x\\nState: a line of its own.md, all inside touches." in read(d, TF)
     and "\nState: a line" not in read(d, TF), out(p) + read(d, TF)[-900:])

# K26. A folder in touches that is there at as-of: claimed where nothing in it moved since, and not where a file in it did.
d, _ = repo(touches="a.txt, docs/"); write(d, "docs/x.md", "one\n"); s = commit(d, "docs")
write(d, TF, re.sub(r"as-of: \w+", "as-of: " + s, read(d, TF))); commit(d, "as-of"); before = read(d, TF); p = tasks(d, "--claim", "a"); write(d, TF, before)
write(d, "docs/x.md", "two\n"); commit(d, "a file in the folder moves"); q = tasks(d, "--claim", "a")
case("K26 a folder in touches, nothing in it moved since as-of: claimed; a file in it moved: not, naming the folder",
     p.returncode == 0 and q.returncode == 1 and "changed since as-of %s: docs/" % s in q.stdout, out(p) + out(q))

# K27. A folder above the repository, in no commit: claimed, as a file above it is.
d, _ = repo(touches="a.txt, ../other/"); p = tasks(d, "--claim", "a")
case("K27 a folder above the repository in touches: claimed", p.returncode == 0, out(p))

# K28. An unsaved new file is seen where the user's settings hide new files from git status.
hidden = []
for mode, at in (("--claim", lambda: repo()[0]), ("--start", lambda: claimed()[0]), ("--close", lambda: worked()[0])):
    d = at(); git(d, "config", "status.showUntrackedFiles", "no"); write(d, "new.txt", "loose\n"); hidden.append(tasks(d, mode, "a"))
case("K28 an unsaved new file, and status.showUntrackedFiles=no: not claimed, not started, not closed",
     all(p.returncode == 1 and "uncommitted changes" in p.stdout for p in hidden), "\n".join(map(out, hidden)))

# K29. An as-of that git answers with 128 and not a word is a no, not a git that stopped.
d, _ = repo(); write(d, TF, re.sub(r"as-of: \w+", "as-of: HEAD@{999}", read(d, TF))); commit(d, "as-of"); p = tasks(d, "--claim", "a")
case("K29 as-of HEAD@{999}, further back than the log goes: not claimed, naming it",
     p.returncode == 1 and "as-of HEAD@{999} is not a commit here" in p.stdout, out(p))

# ---------- Lanes on: --claim, --start and --close for a task whose parent is a lane ----------
# A made-up project placed as LANES.md places it: the boilerplate's allostatik/, with its scripts,
# lanes.sh, the lane routine and tasks.py, and task a approved on main, pushed to a bare origin. Lane
# alpha's first sitting claims the lane in a folder of its own and moves a.txt, which task a touches;
# the worker works on task/a in a folder of its own beside it. Each mode runs as the project's placed
# copy, found from where it sits. No ledger is written: with lanes on, no lane writes it.
ROOT = os.path.dirname(HERE)

def placed(d, *a):
    return subprocess.run([sys.executable, os.path.join("allostatik", "scripts", "tasks.py")] + list(a), cwd=d, capture_output=True, text=True)

def lanes_sh(d, *a):
    p = subprocess.run(["sh", os.path.join("allostatik", "scripts", "lanes.sh")] + list(a), cwd=d, capture_output=True, text=True)
    if p.returncode != 0: raise RuntimeError("lanes.sh %s: %s" % (" ".join(a), out(p)))
    return p

t = tempfile.mkdtemp(); atexit.register(shutil.rmtree, t, True)
o, P = os.path.join(t, "origin.git"), os.path.join(t, "proj")
git(t, "init", "-q", "--bare", "-b", "main", o)
shutil.copytree(os.path.join(ROOT, "templates", "project-boilerplate", "allostatik"), os.path.join(P, "allostatik"))
shutil.copy(SCRIPT, os.path.join(P, "allostatik", "scripts"))
for f in ("scripts/lanes.sh", "workflow-lanes.md"):
    shutil.copy(os.path.join(ROOT, "templates", "lanes", "allostatik", f), os.path.join(P, "allostatik", f))
write(P, ".gitignore", ".claude/worktrees/\n.handoff-*.md\n"); write(P, "a.txt", "start\n"); write(P, "b.txt", "other\n")
git(P, "init", "-q", "-b", "main"); git(P, "config", "user.email", "t@t"); git(P, "config", "user.name", "t")
base = commit(P, "a made-up project, lanes on"); write(P, TF, task(asof=base))
write(P, "allostatik/tasks/b.md", task(asof=base, touches="b.txt", checks=("grep -q done b.txt",)).replace("id: a\n", "id: b\n"))
commit(P, "tasks a and b, approved")
git(P, "remote", "add", "origin", o); git(P, "push", "-q", "-u", "origin", "main")

# LC1. On main, with lanes on, a task is not claimed: no session works there.
before = read(P, TF)
p = placed(P, "--claim", "a")
case("LC1 lanes on: --claim on main refuses, saying no session works on main, and writes nothing",
     p.returncode == 2 and "in a project with lanes no session works on main" in p.stderr and read(P, TF) == before, out(p))

# LC2. On the lane: claimed, with as-of the lane's head, parent the lane, and updated dated by the
# lane's sitting, read from the lane's file.
lanes_sh(P, "claim", "alpha", "alpha-1"); L = os.path.join(P, ".claude", "worktrees", "alpha-1")
write(L, "a.txt", "start, on the lane\n"); asof = commit(L, "the lane moves a.txt")
write(L, TF, task(asof=asof)); head = commit(L, "task a, checked against the lane")
before = read(L, TF)
p = placed(L, "--claim", "a")
want = before.replace("state: queued", "state: claimed").replace("as-of: %s" % asof, "as-of: %s" % head) \
             .replace("updated: 2026-10-22 s8", "updated: %s alpha-1" % TODAY).replace("\n---\n", "\nparent: alpha\n---\n", 1)
case("LC2 lanes on: --claim on lane/alpha writes state, as-of, updated by the lane's sitting, and parent: alpha",
     p.returncode == 0 and read(L, TF) == want, out(p) + read(L, TF))
git(L, "add", "-A"); git(L, "commit", "-q", "--allow-empty", "-m", "claim a"); git(L, "push", "-q", "-u", "origin", "lane/alpha")   # a failed claim still commits, so each case below fails on its own

# LS1. The worker's start, on task/a: checked against lane/alpha, the parent the task names. Main's
# a.txt is not the lane's, so a start checked against main would read a.txt as moved.
W = os.path.join(os.path.dirname(L), "a"); git(L, "worktree", "add", "-q", "-b", "task/a", W, "lane/alpha")
p = placed(W, "--start", "a")
case("LS1 lanes on: --start on task/a, checked against lane/alpha: start ok", p.returncode == 0 and "a: start ok" in p.stdout, out(p))

# LK1. The worker's close: the trial merge and the touches are lane/alpha's, and updated is dated by
# the lane's sitting, from the lane's file, as the worker's copy has it.
write(W, "a.txt", "done\n"); write(W, TF, read(W, TF).rstrip("\n") + "\n\n" + parts_note() + "\n"); work = commit(W, "work")
p = placed(W, "--close", "a"); s = read(W, TF)
case("LK1 lanes on: --close on task/a: review, against lane/alpha, dated by the lane's sitting",
     p.returncode == 0 and "state: review" in s and "updated: %s alpha-1" % TODAY in s and verified(1, work, "a.txt") in s, out(p) + s)

# LC3. Lane beta claims task b and pushes. In lane alpha's folder, b is then not claimable: another lane
# holds it, as each pushed lane not yet merged says.
lanes_sh(P, "claim", "beta", "beta-1"); B = os.path.join(P, ".claude", "worktrees", "beta-1")
pb = placed(B, "--claim", "b"); git(B, "add", "-A"); git(B, "commit", "-q", "--allow-empty", "-m", "claim b")
git(B, "push", "-q", "-u", "origin", "lane/beta"); git(L, "fetch", "-q", "origin"); before = read(L, "allostatik/tasks/b.md")
p = placed(L, "--claim", "b")
case("LC3 lanes on: --claim of a task another pushed lane holds: not claimable, naming the lane, nothing written",
     pb.returncode == 0 and p.returncode == 1 and "b: not claimable — claimed in lane beta" in p.stdout
     and read(L, "allostatik/tasks/b.md") == before, out(pb) + out(p))

print("%d failed" % len(failures) if failures else "all passed")
sys.exit(1 if failures else 0)
