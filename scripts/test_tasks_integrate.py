#!/usr/bin/env python3
"""test_tasks_integrate.py — check the integrator's half of scripts/tasks.py: --verify, --done, and a task sent back (s134).

Each case builds a throwaway git repository with one task, taken through the worker's
half (--claim on main, the work on task/a, --close) or, in the W cases (s143), only worked on
worktree-a as `claude -w a` names it, then runs the integrator's modes.
Written before the modes exist, and run once against nothing to show every case failing.

Needs git 2.38 or newer, like the worker's close; on an older git it exits 125.

The X cases, last but the lanes', stop one git call at a time under every mode, the worker's too: no answer
turns from a no into a yes, and nothing is written.

Run from the repo:  python3 scripts/test_tasks_integrate.py     (~30 s)
"""
import atexit, concurrent.futures, datetime, hashlib, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# Lifted at 0.4.0 from the suites of the project tasks.py was written in, where the script sat at
# scripts/tasks.py. Here each case runs the copy that ships, which a project places at
# allostatik/scripts/tasks.py when it takes the guard (LANES.md).
SCRIPT = os.path.join(os.path.dirname(HERE), "templates", "lanes", "allostatik", "scripts", "tasks.py")
TODAY = datetime.date.today().isoformat()
failures = []

version = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
if tuple(int(x) for x in re.search(r"(\d+)\.(\d+)", version).groups()) < (2, 38):
    print("test_tasks_integrate: needs git 2.38 or newer for `git merge-tree --write-tree`; this is " + version)
    sys.exit(125)

def case(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name)
        if detail: print("     " + detail.strip().replace("\n", "\n     ")[:1500])

def fp(cmd): return hashlib.sha256(cmd.encode("utf-8")).hexdigest()[:12]

SECS = ["Start here", "How we got here", "Objective", "What we might learn", "Done looks like",
        "Questions for the user", "Constraints", "Out of scope", "Blast radius", "Process", "Read first"]
TF = os.path.join("allostatik", "tasks", "a.md")
CHECK = "grep -q done a.txt"

def task(touches="a.txt", checks=(CHECK,)):
    t = ("---\nid: a\ntitle: Do a.\ncategory: test\nstate: queued\napproved: 2026-10-23 Ana\n"
         "updated: 2026-10-22 s8\nas-of: —\ndepends-on: —\ntouches: %s\nblast-radius: local, reversible\n"
         "needs: shell\nsize: 1 session\nstrategy: dependency\ntrigger: —\ndiscovered-from: —\n---\n" % touches)
    for s in SECS:
        t += "\n## %s\n\n" % s
        if s == "Done looks like":
            for c in checks: t += "- `%s` — it holds.\n  - failed 2026-10-23: exit 1 · sha256:%s\n" % (c, fp(c))
        else: t += "Text.\n"
    return t + "\n## Where it stands\n\n## Integration note\n"

def git(d, *a, check=True):
    p = subprocess.run(["git"] + list(a), cwd=d, capture_output=True, text=True)
    if check and p.returncode != 0: raise RuntimeError("git %s: %s" % (" ".join(a), p.stderr))
    return p.stdout.strip()

def write(d, rel, text):
    os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
    open(os.path.join(d, rel), "w").write(text)

def read(d, rel): return open(os.path.join(d, rel)).read()

def commit(d, msg="c"):
    if git(d, "status", "--porcelain"): git(d, "add", "-A"); git(d, "commit", "-qm", msg)
    return git(d, "rev-parse", "--short", "HEAD")

def tasks(d, *a):
    return subprocess.run([sys.executable, SCRIPT, "--root", d] + list(a), cwd=d, capture_output=True, text=True)

def out(p): return p.stdout + p.stderr

def approved(touches="a.txt", checks=(CHECK,)):
    """A repository whose main holds one approved task, a, not yet claimed."""
    d = tempfile.mkdtemp()
    atexit.register(shutil.rmtree, d, True)   # leave no folder behind (s165: 12,830 had piled up)
    git(d, "init", "-q", "-b", "main"); git(d, "config", "user.email", "t@t"); git(d, "config", "user.name", "t")
    write(d, "allostatik/plan.md", "# Plan\n\n<!-- BEGIN tasks -->\n<!-- END tasks -->\n")
    write(d, "allostatik/session-ledger.md", "OPENED s9 2026-10-23\n")
    write(d, "a.txt", "start\n"); write(d, "b.txt", "other\n")
    write(d, TF, task(touches, checks)); asof = commit(d, "base")
    write(d, TF, read(d, TF).replace("as-of: —", "as-of: %s" % asof)); commit(d, "approve")
    return d

def in_review(touches="a.txt", checks=(CHECK,), files=(("a.txt", "done\n"),), before_close=None):
    """A task claimed on main, worked on task/a, closed and committed: state review on the branch."""
    d = approved(touches, checks)
    tasks(d, "--claim", "a"); commit(d, "claim")
    git(d, "checkout", "-q", "-b", "task/a")
    for rel, text in files: write(d, rel, text)
    write(d, TF, read(d, TF).rstrip("\n") + "\n\nGoal: Make a.\nSplit: one worker, not split.\n\n"   # the worker's two lines on top (s142, report-opens-with-goal)
          + "\n\n".join("### %s\n\nText." % h for h in ("What changed", "What I did not do", "My doubts")) + "\n")
    if before_close: before_close(d)
    commit(d, "work")
    pc = tasks(d, "--close", "a"); commit(d, "close")
    git(d, "checkout", "-q", "main")
    return d, pc

def worked(files=(("a.txt", "done\n"),), before_commit=None):
    """A task approved on main and worked on worktree-a, as `claude -w a` names it: never claimed, never closed (s143)."""
    d = approved()
    git(d, "checkout", "-q", "-b", "worktree-a")
    for rel, text in files: write(d, rel, text)
    if before_commit: before_commit(d)
    commit(d, "work"); git(d, "checkout", "-q", "main")
    return d

def worktrees(d): return git(d, "worktree", "list", "--porcelain").count("worktree ")

def clean(d): return git(d, "status", "--porcelain") == ""

# ---------- --verify: the integrator's check of a task in review, before any merge ----------

# V1. The happy path: verified, and nothing written, merged or left behind.
d, pc = in_review(); main0, wt0 = git(d, "rev-parse", "main"), worktrees(d)
p = tasks(d, "--verify", "a")
case("V1 --verify exits 0 and says verified", p.returncode == 0 and "verified" in p.stdout, out(p) + out(pc))
case("V1 --verify writes and merges nothing, and leaves no worktree behind",
     p.returncode == 0 and clean(d) and git(d, "rev-parse", "main") == main0 and worktrees(d) == wt0,
     git(d, "status", "--porcelain") + git(d, "worktree", "list"))

# V2. No branch for the task.
d, _ = in_review(); git(d, "branch", "-q", "-D", "task/a")
p = tasks(d, "--verify", "a")
case("V2 no task/a branch: not verified, naming it", p.returncode == 1 and "task/a" in p.stdout, out(p))

# V4. The finish line rewritten on the branch, record line and all, so the branch agrees with itself.
def forge(d):
    s = read(d, TF).replace("`%s`" % CHECK, "`true`").replace("sha256:%s" % fp(CHECK), "sha256:%s" % fp("true"))
    write(d, TF, s)
d, pc = in_review(before_close=forge)
p = tasks(d, "--verify", "a")
case("V4 a finish line rewritten on the branch, against main's: not verified",
     p.returncode == 1 and "finish line" in p.stdout, out(p) + out(pc))

# V5. Touches widened on the branch: the integrator reads main's touches, not the worker's.
def widen(d):
    write(d, TF, read(d, TF).replace("touches: a.txt", "touches: a.txt, b.txt")); write(d, "b.txt", "edited\n")
d, pc = in_review(before_close=widen)
p = tasks(d, "--verify", "a")
case("V5 touches widened on the branch: not verified, naming the file",
     p.returncode == 1 and "b.txt" in p.stdout, out(p) + out(pc))

# V7. Main moved the same line since: the merge conflicts.
d, _ = in_review(); write(d, "a.txt", "theirs\n"); commit(d, "main moves")
p = tasks(d, "--verify", "a")
case("V7 a conflict with main: not verified, naming the file", p.returncode == 1 and "conflict" in p.stdout and "a.txt" in p.stdout, out(p))

# V8. The checks pass on the branch and fail on the merge: main gained a file the check forbids.
two = (CHECK, "test ! -f c.txt")
d, pc = in_review(checks=two); write(d, "c.txt", "new on main\n"); commit(d, "main adds c.txt")
wt0 = worktrees(d)
p = tasks(d, "--verify", "a")
case("V8 a check that fails on the merge, though it passed on the branch: not verified, naming it",
     p.returncode == 1 and "check 2" in p.stdout and "merge" in p.stdout, out(p) + out(pc))
case("V8 a failed verify leaves no worktree behind", p.returncode == 1 and worktrees(d) == wt0 and clean(d), git(d, "worktree", "list"))

# V9-V11. A file's name is read whole, as git names it: one that holds a space, or a letter outside
# ASCII, is one name. Git's names were split on spaces, and git quoted a name outside ASCII.
SPACE, ACCENT = "docs/My Notes.md", "docs/café.md"
d = worked(files=(("a.txt", "done\n"), ("a.txt a.txt", "not in touches\n")))
p = tasks(d, "--verify", "a")
case("V9 a new file `a.txt a.txt`, beside a.txt in touches: not verified, naming it whole",
     p.returncode == 1 and p.stdout.strip().endswith("edited outside main's touches: a.txt a.txt"), out(p))
for n, name in (("V10a", SPACE), ("V10b", ACCENT)):
    d, pc = in_review(touches=name, checks=("grep -q done '%s'" % name,), files=((name, "done\n"),))
    p = tasks(d, "--verify", "a")
    case("%s a task that edits only %s, which its touches name: verified" % (n, name),
         p.returncode == 0 and "verified" in p.stdout, out(p) + out(pc))
d, _ = in_review(touches="a.txt, " + ACCENT, files=(("a.txt", "done\n"), (ACCENT, "ours\n")))
write(d, ACCENT, "theirs\n"); commit(d, "main adds the same file")
p = tasks(d, "--verify", "a")
case("V11 a conflict with main in %s: not verified, naming the file as it is" % ACCENT,
     p.returncode == 1 and p.stdout.strip().endswith("conflicts with main in: " + ACCENT), out(p))

# V12. A name that holds a line break is printed on the one line, the break escaped: as it is, it writes lines
# of its own into the answer, and the guard's log takes one that starts `::` as GitHub's own command.
d = worked(); git(d, "checkout", "-q", "worktree-a")
subprocess.run(["git", "update-index", "-z", "--index-info"], cwd=d, check=True, input=b"100644 " + git(d, "hash-object", "-w", "a.txt").encode()
               + b"\tx\n::warning::from a name\na: verified \x1b[1m.txt\0")
git(d, "commit", "-qm", "a name with line breaks"); git(d, "checkout", "-q", "-f", "main")
p = tasks(d, "--verify", "a")
case("V12 a name that holds line breaks: not verified, and it writes no line of its own",
     p.returncode == 1 and len(p.stdout.splitlines()) == 2
     and p.stdout.strip().endswith("touches: x\\n::warning::from a name\\na: verified \\x1b[1m.txt"), out(p))

# V13. A submodule moved outside touches is an edit, also where the project's settings hide it from git diff.
d = approved(); git(d, "update-index", "--add", "--cacheinfo", "160000,%s,sub" % git(d, "rev-parse", "HEAD~1")); git(d, "commit", "-qm", "a submodule"); os.makedirs(os.path.join(d, "sub"))
git(d, "checkout", "-q", "-b", "task/a"); write(d, "a.txt", "done\n"); git(d, "add", "a.txt")
git(d, "update-index", "--cacheinfo", "160000,%s,sub" % git(d, "rev-parse", "HEAD")); git(d, "commit", "-qm", "work"); git(d, "checkout", "-q", "main"); git(d, "config", "diff.ignoreSubmodules", "all")
p = tasks(d, "--verify", "a")
case("V13 a submodule moved outside touches, and diff.ignoreSubmodules set: not verified, naming it",
     p.returncode == 1 and p.stdout.strip().endswith("edited outside main's touches: sub"), out(p))

# F1-F4. Check two agrees with the lane routine's second hand check, which prints each copy's list items
# that start with a command under `## Done looks like`, whole, and asks that the two print the same lines:
#   git show <ref>:allostatik/tasks/<id>.md | awk '/^## /{f=($0=="## Done looks like")} f && /^- `/'
# F2 held before the change too; F1, F3 and F4 passed a finish line the hand check refuses.
AWK = "awk '/^## /{f=($0==\"## Done looks like\")} f && /^- `/'"
def hand_check_two(d, ref):
    return subprocess.run("git show %s:%s | %s" % (ref, TF, AWK), shell=True, cwd=d, capture_output=True, text=True).stdout
for n, why, edit in [
        ("F1", "a check's words reworded, its command kept", lambda s: s.replace("— it holds.", "— it holds, mostly.")),
        ("F2", "a heading slipped between `## Done looks like` and its check", lambda s: s.replace("## Done looks like\n", "## Done looks like\n\n## Aside\n")),
        ("F3", "a second `## Done looks like` above the first, with a check of its own",
         lambda s: s.replace("## Start here\n", "## Done looks like\n\n- `true` — always.\n\n## Start here\n")),
        ("F4", "the heading written with a space after it", lambda s: s.replace("## Done looks like\n", "## Done looks like \n"))]:
    d = worked(before_commit=lambda d, edit=edit: write(d, TF, edit(read(d, TF))))
    differs = hand_check_two(d, "main") != hand_check_two(d, "worktree-a")
    p = tasks(d, "--verify", "a")
    case("%s %s: the hand check prints two different lists, and --verify says the finish line differs" % (n, why),
         differs and p.returncode == 1 and "finish line on worktree-a differs from main's" in p.stdout, out(p))

# O1-O6. The worker ran in another copy of the project and pushed its branch, so the merging session
# has origin/task/a, as last fetched, and perhaps a task/a of its own that is stale. --verify and --done
# say which branch and commit they judged. Where both are here and differ, they judge the one that holds
# the other, and say so; where neither holds the other, they judge neither, naming both commits.
def with_origin(d):
    """Give D a bare origin with its main pushed, and return a second copy of the project, cloned from it."""
    t = tempfile.mkdtemp(); atexit.register(shutil.rmtree, t, True)
    o = os.path.join(t, "origin.git"); git(t, "init", "-q", "--bare", "-b", "main", o)
    git(d, "remote", "add", "origin", o); git(d, "push", "-q", "origin", "main")
    c = os.path.join(t, "copy"); git(t, "clone", "-q", o, c)
    git(c, "config", "user.email", "t@t"); git(c, "config", "user.name", "t")
    return c

def pushed(d, c, files):
    """In copy C, on task/a, commit FILES and push them; fetch them into D, and return the commit as D names it."""
    git(c, "checkout", "-q", "-B", "task/a", "HEAD")
    for rel, text in files: write(c, rel, text)
    commit(c, "work"); git(c, "push", "-q", "origin", "task/a"); git(d, "fetch", "-q", "origin")
    return git(d, "rev-parse", "--short", "origin/task/a")

d = approved(); c = with_origin(d); there = pushed(d, c, (("a.txt", "done\n"),))
p = tasks(d, "--verify", "a")
case("O1 no task/a here, and origin/task/a holds the work: verified, judging origin/task/a, named with its commit",
     p.returncode == 0 and "a: judging origin/task/a at %s" % there in p.stdout
     and "merge of origin/task/a (%s)" % there in p.stdout, out(p))

d = approved(); c = with_origin(d); here = pushed(d, c, (("a.txt", "done\n"),))
git(d, "branch", "-q", "task/a", "origin/task/a")                    # the merging session's copy, taken then
there = pushed(d, c, (("b.txt", "edited outside touches\n"),))
p = tasks(d, "--verify", "a")
case("O2 task/a here is behind origin/task/a, which edits outside touches: judged origin/task/a, said so, not verified",
     p.returncode == 1 and "origin/task/a at %s, which holds task/a here at %s" % (there, here) in p.stdout
     and "edited outside main's touches: b.txt" in p.stdout, out(p))

d = approved(); c = with_origin(d); there = pushed(d, c, (("a.txt", "done\n"),))
git(d, "checkout", "-q", "-b", "task/a", "origin/task/a"); write(d, "a.txt", "done\nand more\n"); here = commit(d, "more")
git(d, "checkout", "-q", "main")
p = tasks(d, "--verify", "a")
case("O3 task/a here holds origin/task/a and one commit more: verified, judging task/a, said so",
     p.returncode == 0 and "task/a at %s, which holds origin/task/a at %s" % (here, there) in p.stdout
     and "merge of task/a (%s)" % here in p.stdout, out(p))

d = approved(); c = with_origin(d); there = pushed(d, c, (("a.txt", "done\n"),))
git(d, "checkout", "-q", "-b", "task/a"); write(d, "a.txt", "done, here\n"); here = commit(d, "other work"); git(d, "checkout", "-q", "main")
p = tasks(d, "--verify", "a")
case("O4 task/a here and origin/task/a each moved on from the other: not verified, naming both commits",
     p.returncode == 1 and "not verified" in p.stdout and here in p.stdout and there in p.stdout, out(p))

d = approved(); c = with_origin(d); there = pushed(d, c, (("a.txt", "done\n"),))
git(d, "branch", "-q", "task/a", "origin/task/a")
p = tasks(d, "--verify", "a")
case("O5 task/a here is origin/task/a: verified, judging task/a, and saying it is the same commit",
     p.returncode == 0 and "a: judging task/a at %s, the same commit as origin/task/a" % there in p.stdout, out(p))

# O6. The worker closed its task in another copy and pushed; the session merged origin/task/a with a merge commit.
d = approved(); tasks(d, "--claim", "a"); commit(d, "claim"); c = with_origin(d)
git(c, "checkout", "-q", "-b", "task/a"); write(c, "a.txt", "done\n")
write(c, TF, read(c, TF).rstrip("\n") + "\n\nGoal: Make a.\nSplit: one worker, not split.\n\n"
      + "\n\n".join("### %s\n\nText." % h for h in ("What changed", "What I did not do", "My doubts")) + "\n")
commit(c, "work"); pc = tasks(c, "--close", "a"); commit(c, "close"); git(c, "push", "-q", "origin", "task/a")
git(d, "fetch", "-q", "origin"); git(d, "merge", "-q", "--no-ff", "-m", "merge task/a", "origin/task/a")
p = tasks(d, "--done", "a")
case("O6 a worker that closed in another copy, merged from origin/task/a: done",
     pc.returncode == 0 and p.returncode == 0 and "state: done" in read(d, TF), out(pc) + out(p))

# O8. A fetch that lands while the checks run moves origin/task/a, and here main too. The answer names the two
# commits that were judged, never the ones that came after.
d = approved(checks=(CHECK, "git fetch -q origin && git update-ref refs/heads/main origin/task/a")); c = with_origin(d)
main0 = git(d, "rev-parse", "--short", "main"); there = pushed(d, c, (("a.txt", "done\n"),))
write(c, "b.txt", "edited outside touches\n"); commit(c, "more"); git(c, "push", "-q", "origin", "task/a")
p = tasks(d, "--verify", "a"); later = git(d, "rev-parse", "--short", "origin/task/a")
case("O8 a push fetched while the checks run: the answer names the commits judged, on both lines",
     p.returncode == 0 and there != later and "judging origin/task/a at %s;" % there in p.stdout
     and "merge of origin/task/a (%s) into main (%s)" % (there, main0) in p.stdout and later not in p.stdout, out(p))

# O9. The two names of a task's branch, one here and the other only on origin.
d = worked(); git(d, "branch", "-q", "-m", "worktree-a", "task/a"); git(d, "update-ref", "refs/remotes/origin/worktree-a", "task/a")
p = tasks(d, "--verify", "a")
case("O9 task/a here and worktree-a only on origin: not verified, naming both",
     p.returncode == 1 and "both task/a and worktree-a exist" in p.stdout, out(p))

# V14. A task's branch that shares no commit with main: git will not merge the two, and that is said.
d = worked(); git(d, "checkout", "-q", "--orphan", "alone", "worktree-a"); commit(d, "alone"); git(d, "branch", "-q", "-M", "worktree-a"); git(d, "checkout", "-q", "main")
p = tasks(d, "--verify", "a")
case("V14 a branch that shares no commit with main: refused, saying the trial merge could not run",
     p.returncode == 2 and "the trial merge could not run" in p.stderr, out(p))

# O7. A refusal after the judging line comes after it in one log, as the guard's is: the worker's copy
# names a parent lane this copy has no branch for.
d = approved(); c = with_origin(d)
there = pushed(d, c, ((TF, read(c, TF).replace("touches: a.txt", "touches: a.txt\nparent: ghost")),))
p = subprocess.run([sys.executable, SCRIPT, "--root", d, "--verify", "a"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
case("O7 the judging line, then the refusal, in that order in one log",
     p.returncode == 2 and p.stdout.split("\n")[:2] == ["a: judging origin/task/a at %s; there is no task/a here" % there,
                                                        "tasks: REFUSING — no lane/ghost branch here to merge into"], p.stdout)

# ---------- --done: the integrator, on main, after the merge ----------

# D1. Not merged yet.
d, _ = in_review(); before = read(d, TF)
p = tasks(d, "--done", "a")
case("D1 --done before the merge: not done, nothing written", p.returncode == 1 and "merged" in p.stdout and read(d, TF) == before, out(p))

# D2. Merged with a merge commit: the integrator's pass under each check, done, and nothing else.
d, _ = in_review(); git(d, "merge", "-q", "--no-ff", "-m", "merge task/a", "task/a")
before, head = read(d, TF), git(d, "rev-parse", "--short", "HEAD")
p = tasks(d, "--done", "a")
lines = before.split("\n")
want = []
for l in lines:
    want.append(l)
    if l.startswith("  - passed ") and " worker at " in l:
        want.append("  - passed %s integrator at %s: exit 0 · sha256:%s" % (TODAY, head, fp(CHECK)))
want = "\n".join(want).replace("state: review", "state: done")
case("D2 --done exits 0 and says done", p.returncode == 0 and "done" in p.stdout, out(p))
case("D2 --done writes the integrator's pass after the worker's, state done, and nothing else", read(d, TF) == want, read(d, TF))
case("D2 only the task file is left changed", git(d, "status", "--porcelain") == "M " + TF, git(d, "status", "--porcelain"))

# D3. A squash merge loses the branch's commits from main's history: not done.
d, _ = in_review(); git(d, "merge", "-q", "--squash", "task/a"); commit(d, "squash")
p = tasks(d, "--done", "a")
case("D3 a squash merge: not done, asking for a merge commit", p.returncode == 1 and "merge commit" in p.stdout, out(p))

# D4. A check that fails on main after the merge.
d, _ = in_review(); git(d, "merge", "-q", "--no-ff", "-m", "m", "task/a"); write(d, "a.txt", "broken\n"); commit(d, "breaks it")
before = read(d, TF)
p = tasks(d, "--done", "a")
case("D4 a check failing on main: not done, nothing written", p.returncode == 1 and "check 1" in p.stdout and read(d, TF) == before, out(p))

# D5. Off main.
d, _ = in_review(); git(d, "merge", "-q", "--no-ff", "-m", "m", "task/a"); git(d, "checkout", "-q", "-b", "elsewhere")
p = tasks(d, "--done", "a")
case("D5 --done off main refuses", p.returncode == 2 and "main" in p.stderr, out(p))

# D6. An unsaved new file, where the user's settings hide new files from git status.
d, _ = in_review(); git(d, "merge", "-q", "--no-ff", "-m", "m", "task/a"); git(d, "config", "status.showUntrackedFiles", "no"); write(d, "new.txt", "loose\n")
p = tasks(d, "--done", "a")
case("D6 an unsaved new file, and status.showUntrackedFiles=no: not done", p.returncode == 1 and "uncommitted changes" in p.stdout, out(p))

# ---------- A worker started by `claude -w`: no claim, no close (s143, parallel-promote) ----------

# W1. The guard alone: verified, and nothing written, merged or left behind.
d = worked(); main0, wt0 = git(d, "rev-parse", "main"), worktrees(d)
p = tasks(d, "--verify", "a")
case("W1 --verify passes a task on worktree-a that was never claimed or closed", p.returncode == 0 and "verified" in p.stdout, out(p))
case("W1 --verify writes and merges nothing, and leaves no worktree behind",
     p.returncode == 0 and clean(d) and git(d, "rev-parse", "main") == main0 and worktrees(d) == wt0,
     git(d, "status", "--porcelain") + git(d, "worktree", "list"))

# W2. An edit outside main's touches.
d = worked(files=(("a.txt", "done\n"), ("b.txt", "edited\n")))
p = tasks(d, "--verify", "a")
case("W2 worktree-a with an edit outside touches: not verified, naming the file", p.returncode == 1 and "b.txt" in p.stdout, out(p))

# W3. The finish line rewritten on the branch, record line and all.
d = worked(before_commit=forge)
p = tasks(d, "--verify", "a")
case("W3 worktree-a with its finish line rewritten: not verified", p.returncode == 1 and "finish line" in p.stdout, out(p))

# W4. Merged with a merge commit: done, with the integrator's pass and no worker's.
d = worked(); git(d, "merge", "-q", "--no-ff", "-m", "merge worktree-a", "worktree-a")
p = tasks(d, "--done", "a"); s = read(d, TF)
case("W4 --done marks worktree-a's task done after a merge commit, with no worker pass",
     p.returncode == 0 and "state: done" in s and s.count(" integrator at ") == 1 and " worker at " not in s, out(p) + s)

# W5. Two branches for one task: which one was reviewed is not the script's guess.
d = worked(); git(d, "branch", "task/a", "worktree-a")
p = tasks(d, "--verify", "a")
case("W5 both task/a and worktree-a: not verified, naming both", p.returncode == 1 and "task/a" in p.stdout and "worktree-a" in p.stdout, out(p))

# W6. A tag named main, pushed with touches widened: --verify reads the branch called main, never the tag.
d = worked(files=(("a.txt", "done\n"), ("b.txt", "edited\n")))
git(d, "checkout", "-q", "-b", "widened"); write(d, TF, read(d, TF).replace("touches: a.txt", "touches: a.txt, b.txt"))
commit(d, "widen"); git(d, "tag", "main"); git(d, "checkout", "-q", "main"); git(d, "branch", "-q", "-D", "widened")
p = tasks(d, "--verify", "a")
case("W6 a tag named main that widens touches: not verified, naming the file", p.returncode == 1 and "b.txt" in p.stdout, out(p))

# ---------- A task sent back: the worker resumes on its branch, in review ----------

# B1. --start and --close accept a task in review on its own branch, and a second close adds a second pass.
d, _ = in_review(); git(d, "checkout", "-q", "task/a")
ps = tasks(d, "--start", "a")
case("B1 --start accepts a task sent back in review", ps.returncode == 0 and "start ok" in ps.stdout, out(ps))
write(d, "a.txt", "done\nagain\n"); commit(d, "fix")
pc = tasks(d, "--close", "a")
case("B1 a second --close passes and adds a second worker pass under the check",
     pc.returncode == 0 and read(d, TF).count("  - passed ") == 2, out(pc) + read(d, TF))

# ---------- A git that stops: one call at a time, under each mode ----------
# A git that ran out of threads, memory or files ends with 128, as it does for a file that is not there,
# and one the system killed ends with no word at all. Neither is an answer. A git put first on PATH stops
# at its Nth call, and N walks over every call the mode makes. In each state below the mode must say no,
# or yes. With one call stopped, a no is never a yes, a yes is that same yes or a refusal, a refusal
# names the git call, and no refusal leaves a file, a ref or a worktree changed.
STOPS = tempfile.mkdtemp(); atexit.register(shutil.rmtree, STOPS, True)
write(STOPS, "git", """#!/bin/sh
read -r n < "$GIT_CALLS"; n=$((n + 1)); echo $n > "$GIT_CALLS"
if [ $n = "$STOP_AT" ]; then
  echo "$*" > "$GIT_CALLS.which"
  [ "$STOP_HOW" = killed ] && kill -9 $$
  echo "fatal: unable to create thread: Resource temporarily unavailable" >&2; exit 128
fi
exec "%s" "$@"
""" % shutil.which("git")); os.chmod(os.path.join(STOPS, "git"), 0o755)

def files_of(d):
    """Every file under D and its bytes, .git's too, but for git's store of objects, where a trial merge goes."""
    return {os.path.join(at, f): open(os.path.join(at, f), "rb").read() for at, _, fs in os.walk(d) if os.path.join(".git", "objects") not in at for f in fs}

def stopped_at(d, mode, at, how="said"):
    """MODE in a copy of D, with git stopping at call AT, never for 0. Returns (exit code, stdout, stderr,
    the calls made, the call stopped, whether the copy changed)."""
    t = tempfile.mkdtemp(dir=STOPS); c, calls = os.path.join(t, "p"), os.path.join(t, "calls"); shutil.copytree(d, c, symlinks=True)
    write(t, "calls", "0\n"); root = os.path.join(c, "in") if os.path.isdir(os.path.join(c, "in")) else c
    before = files_of(c)
    p = subprocess.run([sys.executable, SCRIPT, "--root", root] + mode, cwd=c, capture_output=True, text=True,
                       env=dict(os.environ, PATH=STOPS + os.pathsep + os.environ["PATH"], GIT_CALLS=calls, STOP_AT=str(at), STOP_HOW=how))
    which = read(t, "calls.which").strip() if os.path.exists(calls + ".which") else ""
    got = (p.returncode, p.stdout, p.stderr, int(read(t, "calls")), which.replace(c, "<root>"), files_of(c) != before)
    shutil.rmtree(t, True); return got

def stops(name, d, mode, no=None, hows=("said",)):
    """Every single stop of MODE in D. NO is what a no prints, None where the healthy answer is a yes."""
    code, text, err, n, _, _ = stopped_at(d, mode, 0)
    if n == 0 or ((no not in text + err) if no else code != 0): return case(name, False, "healthy: exit %d after %d git calls\n%s%s" % (code, n, text, err))
    bad, jobs = [], [(i, how) for i in range(1, n + 1) for how in hows]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (i, how), (c, o, e, _, which, changed) in zip(jobs, pool.map(lambda j: stopped_at(d, mode, *j), jobs)):
            named = "REFUSING — un-runnable, not passed: git " in e or "REFUSING — could not " in e
            same = c == code and o == text                      # an answer that never needed that call
            if not (same or (c == 2 and named and not changed)):
                bad.append("%s, call %d of %d, git %s: exit %d%s: %s" % (how, i, n, which[:120], c, ", and it wrote" if changed else "", (o + e).strip().split("\n")[-1][:200]))
    case("%s: %d calls" % (name, n), not bad, "\n".join(bad))

def on(d, b): git(d, "checkout", "-q", b); return d

OUTSIDE = (("a.txt", "done\n"), ("b.txt", "edited outside touches\n"))
d = worked(); stops("X1 --verify of good work", d, ["--verify", "a"], hows=("said", "killed"))
d = worked(OUTSIDE); stops("X2 --verify of an edit outside touches", d, ["--verify", "a"], "outside main's touches: b.txt", ("said", "killed"))
d = worked(); git(d, "branch", "-q", "task/a", "worktree-a"); stops("X3 --verify where task/a and worktree-a both exist", d, ["--verify", "a"], "both task/a and worktree-a exist")
d = worked(OUTSIDE); git(d, "update-ref", "refs/remotes/origin/worktree-a", "worktree-a"); git(d, "branch", "-q", "-f", "worktree-a", "worktree-a~1")
on(d, "worktree-a"); write(d, "a.txt", "done\n"); commit(d, "work, as it stood here"); git(d, "update-ref", "refs/remotes/origin/worktree-a", git(d, "commit-tree", "refs/remotes/origin/worktree-a^{tree}", "-p", "HEAD", "-m", "more"))
on(d, "main"); stops("X4 --verify where origin's copy holds an edit outside touches that this one lacks", d, ["--verify", "a"], "outside main's touches: b.txt")
d = worked(); git(d, "checkout", "-q", "-b", "lane/beta"); stops("X5 --verify on another branch than the one the work returns into", d, ["--verify", "a"], "verify there")

d, _ = in_review(); git(d, "merge", "-q", "--no-ff", "-m", "merge", "task/a"); stops("X6 --done after the merge", d, ["--done", "a"])
write(d, "b.txt", "loose\n"); stops("X7 --done with uncommitted changes", d, ["--done", "a"], "uncommitted changes")
d, _ = in_review(); git(d, "merge", "-q", "--squash", "task/a"); commit(d, "squash"); stops("X8 --done after a squash merge", d, ["--done", "a"], "is not merged into main")

def at_close(files):
    """A task claimed and worked, its report written and committed, on task/a, for the worker's close."""
    d = approved(); tasks(d, "--claim", "a"); commit(d, "claim"); git(d, "checkout", "-q", "-b", "task/a")
    for rel, text in files: write(d, rel, text)
    write(d, TF, read(d, TF).rstrip("\n") + "\n\nGoal: Make a.\nSplit: one worker, not split.\n\n"
          + "\n\n".join("### %s\n\nText." % h for h in ("What changed", "What I did not do", "My doubts")) + "\n")
    commit(d, "work"); return d
stops("X9 --close of good work", at_close((("a.txt", "done\n"),)), ["--close", "a"])
stops("X10 --close of an edit outside touches", at_close(OUTSIDE), ["--close", "a"], "outside touches: b.txt")

stops("X11 --claim of a ready task", approved(), ["--claim", "a"])
d = approved(); write(d, "a.txt", "moved\n"); commit(d, "moved"); stops("X12 --claim where a file in touches moved since as-of", d, ["--claim", "a"], "changed since as-of")
d = approved(); write(d, "b.txt", "loose\n"); stops("X13 --claim with uncommitted changes", d, ["--claim", "a"], "uncommitted changes")
d = approved(); tasks(d, "--claim", "a"); commit(d, "claim"); git(d, "branch", "-q", "task/a"); stops("X14 --start of a claimed task", on(d, "task/a"), ["--start", "a"])
on(d, "main"); write(d, "a.txt", "moved\n"); commit(d, "moved"); stops("X15 --start where a file in touches moved on main", on(d, "task/a"), ["--start", "a"], "changed on main since as-of")

# A pushed lane, not merged, holds the task: the list says so, and --ready says no.
d = approved(); git(d, "update-ref", "refs/remotes/origin/main", "main"); git(d, "checkout", "-q", "-b", "lane/beta")
write(d, TF, read(d, TF).replace("state: queued", "state: claimed")); commit(d, "claimed on the lane"); git(d, "update-ref", "refs/remotes/origin/lane/beta", "lane/beta"); on(d, "main")
stops("X16 --ready for a task a pushed lane holds", d, ["--ready", "a"], "claimed in lane beta")
stops("X17 the list, with a task a pushed lane holds", d, [], "**claimed in lane beta**")
git(d, "config", "color.ui", "always"); p = tasks(d, "--ready", "a")
case("X17 --ready for that task, where git is set to colour what it prints: still held", p.returncode == 1 and "claimed in lane beta" in p.stdout, out(p))
# A submodule in touches, added since as-of, whose commit this repository happens to hold, so that git shows it.
d = approved(touches="a.txt, sub"); git(d, "update-index", "--add", "--cacheinfo", "160000,%s,sub" % git(d, "rev-parse", "HEAD")); git(d, "commit", "-qm", "a submodule"); os.makedirs(os.path.join(d, "sub"))
stops("X22 --claim where a submodule in touches was added since as-of", d, ["--claim", "a"], "changed since as-of")
# A project kept in a folder inside its repository: each mode refuses it before it reads a file.
d = approved(); shutil.rmtree(os.path.join(d, ".git")); u = tempfile.mkdtemp(); atexit.register(shutil.rmtree, u, True)
shutil.copytree(d, os.path.join(u, "in")); git(u, "init", "-q", "-b", "main"); git(u, "config", "user.email", "t@t"); git(u, "config", "user.name", "t"); commit(u, "all")
for x, m in (("X18", ["--check"]), ("X19", ["--record", "a"])): stops("%s %s in a project kept in a folder inside its repository" % (x, m[0]), u, m, "sits in a folder inside its repository")
# No repository at all is an answer, and the modes that need none go on. A .git that git will not read is not.
p, q = tasks(d, "--check"), tasks(d, "--ready", "a")
case("X20 no repository: --check and --ready still read the tasks", p.returncode == 0 and "tasks: OK, 1 open" in p.stdout and q.returncode == 0, out(p) + out(q))
write(d, ".git", "gitdir: /no/such/folder\n"); p = tasks(d, "--ready", "a")
case("X20 a .git file that points nowhere: --ready refuses, with git's own words",
     p.returncode == 2 and "un-runnable, not passed: git rev-parse stopped" in p.stderr and "exit 128: fatal: " in p.stderr, out(p))
# A stop nobody made: git status itself ends with 128 where a submodule's repository is gone, and the
# uncommitted change beside it went unseen.
d = approved(); os.makedirs(os.path.join(d, "sub")); git(d, "update-index", "--add", "--cacheinfo", "160000,%s,sub" % git(d, "rev-parse", "HEAD")); git(d, "commit", "-qm", "a submodule")
write(d, "sub/.git", "gitdir: ../.git/modules/gone\n"); write(d, "b.txt", "loose\n"); before = read(d, TF); p = tasks(d, "--claim", "a")
case("X21 --claim where git status cannot read a submodule: refused, nothing written",
     p.returncode == 2 and "un-runnable, not passed: git status stopped" in p.stderr and read(d, TF) == before, out(p))

# ---------- Lanes on: a task whose parent is a lane, and the guard's own step ----------
# A made-up project placed as LANES.md places it: the boilerplate's allostatik/, lanes.sh, the lane
# routine, tasks.py and the guard's workflow, pushed to a bare origin. Lane alpha's first sitting claims
# the lane in a folder of its own, moves a.txt, and hands task a to a worker on task/a, in a folder of
# its own beside it. Each mode runs as the project's placed copy, found from where it sits.
ROOT = os.path.dirname(HERE)
WORKFLOW = os.path.join(ROOT, "templates", "lanes", ".github", "workflows", "allostatik-guard.yml")
NOTE = ("\n\nGoal: Make a.\nSplit: one worker, not split.\n\n"
        + "\n\n".join("### %s\n\nText." % h for h in ("What changed", "What I did not do", "My doubts")) + "\n")

def placed(d, *a):
    return subprocess.run([sys.executable, os.path.join("allostatik", "scripts", "tasks.py")] + list(a), cwd=d, capture_output=True, text=True)

def lanes_sh(d, *a):
    p = subprocess.run(["sh", os.path.join("allostatik", "scripts", "lanes.sh")] + list(a), cwd=d, capture_output=True, text=True)
    if p.returncode != 0: raise RuntimeError("lanes.sh %s: %s" % (" ".join(a), out(p)))
    return p

def lanes_project():
    """The made-up project's main checkout, with lane alpha claimed by alpha-1 in its own folder. Returns
    (main checkout, the bare origin, lane alpha's folder)."""
    t = tempfile.mkdtemp(); atexit.register(shutil.rmtree, t, True)
    o, p = os.path.join(t, "origin.git"), os.path.join(t, "proj")
    git(t, "init", "-q", "--bare", "-b", "main", o)
    shutil.copytree(os.path.join(ROOT, "templates", "project-boilerplate", "allostatik"), os.path.join(p, "allostatik"))
    shutil.copy(SCRIPT, os.path.join(p, "allostatik", "scripts"))
    for f in ("scripts/lanes.sh", "workflow-lanes.md"):
        shutil.copy(os.path.join(ROOT, "templates", "lanes", "allostatik", f), os.path.join(p, "allostatik", f))
    os.makedirs(os.path.join(p, ".github", "workflows")); shutil.copy(WORKFLOW, os.path.join(p, ".github", "workflows"))
    write(p, ".gitignore", ".claude/worktrees/\n.handoff-*.md\n"); write(p, "a.txt", "start\n"); write(p, "b.txt", "other\n")
    git(p, "init", "-q", "-b", "main"); git(p, "config", "user.email", "t@t"); git(p, "config", "user.name", "t")
    commit(p, "a made-up project, lanes on"); git(p, "remote", "add", "origin", o); git(p, "push", "-q", "-u", "origin", "main")
    lanes_sh(p, "claim", "alpha", "alpha-1")
    return p, o, os.path.join(p, ".claude", "worktrees", "alpha-1")

def lane_worker():
    """Up to the worker's close, pushed: task a claimed on lane alpha, worked on task/a in the folder
    ../a beside the lane's, closed. Returns (main checkout, origin, lane's folder, worker's folder, the close's result)."""
    p, o, L = lanes_project()
    write(L, "a.txt", "start, on the lane\n"); asof = commit(L, "the lane moves a.txt")
    write(L, TF, task().replace("as-of: —", "as-of: " + asof)); commit(L, "task a, approved")
    placed(L, "--claim", "a"); commit(L, "claim a"); git(L, "push", "-q", "-u", "origin", "lane/alpha")
    W = os.path.join(os.path.dirname(L), "a"); git(L, "worktree", "add", "-q", "-b", "task/a", W, "lane/alpha")
    write(W, "a.txt", "done\n"); write(W, TF, read(W, TF).rstrip("\n") + NOTE); commit(W, "work")
    pc = placed(W, "--close", "a"); commit(W, "close"); git(W, "push", "-q", "-u", "origin", "task/a")
    return p, o, L, W, pc                     # a failed close is still pushed, so each case below fails on its own

def step_text():
    """The workflow's one `run: |` block, de-indented, as GitHub hands it to bash."""
    lines = open(WORKFLOW, encoding="utf-8").read().split("\n")
    at = [i for i, l in enumerate(lines) if re.match(r"^\s*run: \|\s*$", l)]
    if len(at) != 1: raise RuntimeError("the workflow holds %d `run: |` blocks, not one" % len(at))
    key, body, ind = len(lines[at[0]]) - len(lines[at[0]].lstrip()), [], None
    for l in lines[at[0] + 1:]:
        if not l.strip(): body.append(""); continue
        n = len(l) - len(l.lstrip())
        if n <= key: break
        ind = n if ind is None else ind
        body.append(l[ind:])
    return "\n".join(body) + "\n"

def pull_request(o, head_ref, base, head_sha=None, first_on_path=None):
    """The guard's step, run as GitHub runs it on a pull request from HEAD_REF into BASE: the pull
    request's merge commit checked out, detached, in a fresh clone that holds every branch under
    origin/ and none of its own, and only the environment the workflow gives it. HEAD_SHA is the head
    the run was started for, by default the branch's tip. FIRST_ON_PATH is a folder whose git stands in
    for the real one. Returns (exit code, output, what the step left in its temp folder and in .git)."""
    t = tempfile.mkdtemp(); atexit.register(shutil.rmtree, t, True)
    r, tmp, home = os.path.join(t, "runner"), os.path.join(t, "tmp"), os.path.join(t, "home")
    os.makedirs(tmp); os.makedirs(home)
    git(t, "clone", "-q", o, r)
    head_sha = head_sha or git(r, "rev-parse", "origin/" + head_ref)
    git(r, "checkout", "-q", "--detach", "origin/" + base)
    git(r, "-c", "user.name=github", "-c", "user.email=github@invalid", "merge", "-q", "--no-ff", "--no-edit", head_sha)
    for b in git(r, "for-each-ref", "--format=%(refname:short)", "refs/heads/").split("\n"):
        if b: git(r, "branch", "-q", "-D", b)
    step = os.path.join(t, "step.sh"); write(t, "step.sh", step_text())
    env = {"PATH": (first_on_path + os.pathsep if first_on_path else "") + os.environ["PATH"], "HOME": home, "TMPDIR": tmp, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "HEAD_REF": head_ref, "HEAD_SHA": head_sha, "BASE_REF": base, "GITHUB_WORKSPACE": r}
    p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", step], cwd=r, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout, sorted(os.listdir(tmp)) + [f for f in os.listdir(os.path.join(r, ".git")) if f.endswith(".tar")]

p, o, L, W, pc = lane_worker(); close = git(L, "rev-parse", "--short", "task/a")

# G1. The guard on the task's pull request into its lane: verified, naming the commit it judged, and
# its temp folder left empty.
code, text, left = pull_request(o, "task/a", "lane/alpha")
case("G1 the guard's step on task/a's pull request into lane/alpha: verified, judging task/a at its head",
     code == 0 and "a: judging task/a at %s\n" % close in text and "a: verified" in text and "into lane/alpha" in text, text + out(pc))
case("G1 the step leaves nothing in its temp folder", code == 0 and left == [], "left: %s\n%s" % (left, text))

# G2. The worker goes on in another copy of the project and pushes a commit outside touches. The run
# started for the earlier head judges that head, and passes; the run for the new head fails, naming the
# file. Each leaves its temp folder empty.
X = os.path.join(tempfile.mkdtemp(), "x"); atexit.register(shutil.rmtree, os.path.dirname(X), True)
git(os.path.dirname(X), "clone", "-q", "-b", "task/a", o, X); git(X, "config", "user.email", "t@t"); git(X, "config", "user.name", "t")
write(X, "b.txt", "edited outside touches\n"); commit(X, "outside"); git(X, "push", "-q", "origin", "task/a")
git(L, "fetch", "-q", "origin"); bad = git(L, "rev-parse", "--short", "origin/task/a")
code, text, left = pull_request(o, "task/a", "lane/alpha", head_sha=git(L, "rev-parse", close))
case("G2 a run started for the earlier head judges that head, not the branch's newer tip",
     code == 0 and "a: judging task/a at %s\n" % close in text, text)
code, text, left = pull_request(o, "task/a", "lane/alpha")
case("G2 the run for the new head: not verified, naming the file, and nothing left in its temp folder",
     code != 0 and "edited outside lane/alpha's touches: b.txt" in text and left == [], "left: %s\n%s" % (left, text))

# G6. The same for a branch named worktree-a, where origin also holds a branch under the other name, task/a/part.
two = os.path.join(tempfile.mkdtemp(), "origin.git"); atexit.register(shutil.rmtree, os.path.dirname(two), True); shutil.copytree(o, two)
git(two, "branch", "-q", "worktree-a", "task/a"); git(two, "branch", "-q", "-D", "task/a"); git(two, "branch", "-q", "task/a/part", "main")
code, text, left = pull_request(two, "worktree-a", "lane/alpha", head_sha=git(L, "rev-parse", close))
case("G6 worktree-a's run for its earlier head judges that head, whatever origin holds under task/a/",
     code == 0 and "a: judging worktree-a at %s\n" % close in text and "a: verified" in text, text)

# L1. --verify in the lane's folder, after a fetch: task/a here is the close, origin/task/a holds the
# commit outside touches, so origin/task/a is judged, said, and not verified. With the branch put back,
# it is verified against lane/alpha, the parent the worker's copy names.
pv = placed(L, "--verify", "a")
case("L1 lanes on: --verify judges origin/task/a, which holds task/a here, against lane/alpha, and finds b.txt",
     pv.returncode == 1 and "origin/task/a at %s, which holds task/a here at %s" % (bad, close) in pv.stdout
     and "edited outside lane/alpha's touches: b.txt" in pv.stdout, out(pv))
git(W, "push", "-q", "-f", "origin", "task/a"); git(L, "fetch", "-q", "origin")
pv = placed(L, "--verify", "a")
case("L1 lanes on: --verify passes the task on lane/alpha, into lane/alpha",
     pv.returncode == 0 and "into lane/alpha (" in pv.stdout, out(pv))

# L2. --verify in a child lane's folder, which holds the task as its parent alpha does: the work returns
# into lane/alpha, so it is verified there.
lanes_sh(p, "child", "alpha", "beta", "beta-1"); B = os.path.join(p, ".claude", "worktrees", "beta-1")
pv = placed(B, "--verify", "a")
case("L2 lanes on: --verify on lane/beta for a task whose parent is alpha: not verified, verify on lane/alpha",
     pv.returncode == 1 and "on lane/beta, but a's work returns into lane/alpha" in pv.stdout, out(pv))

# L3. --done in the lane's folder after the merge: the lane's sitting dates it, from the lane's file.
git(L, "merge", "-q", "--no-ff", "-m", "merge task/a", "task/a")
pd = placed(L, "--done", "a"); s = read(L, TF)
case("L3 lanes on: --done on lane/alpha after the merge: done, dated by the lane's sitting",
     pd.returncode == 0 and "state: done" in s and "updated: %s alpha-1" % TODAY in s and s.count(" integrator at ") == 1, out(pd) + s)
commit(L, "a done"); git(L, "worktree", "remove", W)

# G3. The guard on the lane's own pull request into main: its end check, run by the target's copy of
# lanes.sh, passes once the sitting has ended.
write(L, "allostatik/log/alpha-1-outcomes.md", "Sitting alpha-1 outcomes: task a done.\n"); commit(L, "alpha-1: log")
lanes_sh(L, "end", "alpha", "alpha-1"); git(L, "push", "-q", "origin", "lane/alpha")
code, text, left = pull_request(o, "lane/alpha", "main")
case("G3 the guard's step on lane/alpha's pull request into main: its end check passes",
     code == 0 and "allostatik-guard: lane alpha passed its end check" in text and left == [], "left: %s\n%s" % (left, text))

# G4. The same lane, with a git that writes an archive into a pipe as a busy machine can: up to its end
# mark, two empty blocks, and the padding after it a second later. macOS's tar stops at the mark, so git's
# last write met a closed pipe, and under pipefail the step ended with 141 and no word before the check ran.
# GNU tar reads to the end, so on Linux this case passed before the fix too.
slow = os.path.join(STOPS, "slow"); os.makedirs(slow)
write(slow, "git", """#!%s
import os, stat, subprocess, sys, time
real, a = %r, sys.argv[1:]
if "archive" not in a or not stat.S_ISFIFO(os.fstat(1).st_mode): os.execv(real, [real] + a)
p = subprocess.run([real] + a, stdout=subprocess.PIPE); data = p.stdout
end = (len(data.rstrip(b"\\0")) + 511) // 512 * 512 + 1024
for part in (data[:end], data[end:] or b"\\0" * 10240):
    try:
        while part: part = part[os.write(1, part):]
    except BrokenPipeError: os._exit(141)          # as bash reads a git the closed pipe stopped
    time.sleep(1)
sys.exit(p.returncode)
""" % (sys.executable, shutil.which("git"))); os.chmod(os.path.join(slow, "git"), 0o755)
code, text, left = pull_request(o, "lane/alpha", "main", first_on_path=slow)
case("G4 the scripts arrive whole however slowly git writes them, and the archive is not left behind",
     code == 0 and "allostatik-guard: lane alpha passed its end check" in text and left == [], "exit %d, left: %s\n%s" % (code, left, text))

# G5. A git that stops while the step asks whether the target holds its scripts is no answer: not a skip,
# which passes.
stop = os.path.join(STOPS, "stop"); os.makedirs(stop)
write(stop, "git", """#!/bin/sh
case "$*" in *:allostatik/scripts/lanes.sh) echo "fatal: unable to create thread: Resource temporarily unavailable" >&2; exit 128 ;; esac
exec "%s" "$@"
""" % shutil.which("git")); os.chmod(os.path.join(stop, "git"), 0o755)
code, text, left = pull_request(o, "lane/alpha", "main", first_on_path=stop)
case("G5 a git that stops at the step's own question: not passed, and not skipped",
     code == 2 and "allostatik-guard: un-runnable, not passed: git " in text and "skipped" not in text, "exit %d\n%s" % (code, text))

print("%d failed" % len(failures) if failures else "all passed")
sys.exit(1 if failures else 0)
