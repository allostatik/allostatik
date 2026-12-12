#!/usr/bin/env python3
"""test_tasks_done_on_main.py — `tasks.py --done` for a task worked on main (s150).

A task that reaches past this repository runs in a regular session, on main, never in a
worker, so it has no task/<id> branch to merge. `--done` then runs on main anyway: it still
runs the closing checks and refuses an edited one. A branch that exists and is not merged
is still refused, and so is a task a worker passed whose branch is gone.
Needs no git newer than 2.34, unlike test_tasks_worker.py.

Run from the repo:  python3 scripts/test_tasks_done_on_main.py     (~1 s)
"""
import atexit, datetime, hashlib, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# Lifted at 0.4.0 from the suites of the project tasks.py was written in, where the script sat at
# scripts/tasks.py. Here each case runs the copy that ships, which a project places at
# allostatik/scripts/tasks.py when it takes the guard (LANES.md).
SCRIPT = os.path.join(os.path.dirname(HERE), "templates", "lanes", "allostatik", "scripts", "tasks.py")
TF = os.path.join("allostatik", "tasks", "a.md")
failures = []

def case(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name)
        if detail: print("     " + detail.strip().replace("\n", "\n     ")[:1500])

def fp(cmd): return hashlib.sha256(cmd.encode("utf-8")).hexdigest()[:12]

def task(check="grep -q done a.txt", recorded=None, extra=""):
    t = ("---\nid: a\ntitle: Do a.\ncategory: test\nstate: review\napproved: 2026-10-23 Ana\n"
         "updated: 2026-10-22 s8\nas-of: abc1234\ndepends-on: —\ntouches: a.txt\n"
         "blast-radius: product, reversible\nneeds: shell\nsize: 1 session\nstrategy: dependency\n"
         "trigger: —\ndiscovered-from: —\n---\n\n## Done looks like\n\n")
    t += "- `%s` — it holds.\n  - failed 2026-10-23: exit 1 · sha256:%s\n%s" % (check, fp(recorded or check), extra)
    return t + "\n## Where it stands\n\nText.\n"

def git(d, *a):
    p = subprocess.run(["git"] + list(a), cwd=d, capture_output=True, text=True)
    if p.returncode != 0: raise RuntimeError("git %s: %s" % (" ".join(a), p.stderr))
    return p.stdout.strip()

def write(d, rel, text):
    os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
    open(os.path.join(d, rel), "w").write(text)

def repo(text, done=True, branch=False):
    d = tempfile.mkdtemp()
    atexit.register(shutil.rmtree, d, True)   # leave no folder behind (s165: 12,830 had piled up)
    git(d, "init", "-q", "-b", "main"); git(d, "config", "user.email", "t@t"); git(d, "config", "user.name", "t")
    write(d, "allostatik/plan.md", "# Plan\n\n<!-- BEGIN tasks -->\n<!-- END tasks -->\n")
    write(d, "allostatik/session-ledger.md", "OPENED s9 2026-10-23\n")
    write(d, "a.txt", "done\n" if done else "start\n"); write(d, TF, text)
    git(d, "add", "-A"); git(d, "commit", "-qm", "base")
    if branch:
        git(d, "checkout", "-q", "-b", "task/a"); write(d, "b.txt", "x\n"); git(d, "add", "-A")
        git(d, "commit", "-qm", "work"); git(d, "checkout", "-q", "main")
    return d

def done(d):
    p = subprocess.run([sys.executable, SCRIPT, "--root", d, "--done", "a"], cwd=d, capture_output=True, text=True)
    return p, open(os.path.join(d, TF)).read()

MERGE = "not merged"

# D1. Worked on main, no task/a branch, the check passes: done, with the integrator's pass written.
d = repo(task()); p, t = done(d)
case("D1 no branch, check passes: done", p.returncode == 0 and "state: done" in t, p.stdout + p.stderr)
case("D1 the integrator's pass is written", "passed " in t and " integrator at " in t, t)

# D2. A task/a branch that exists and is not merged: still refused.
d = repo(task(), branch=True); p, t = done(d)
case("D2 an unmerged branch is refused", p.returncode != 0 and MERGE in p.stdout + p.stderr and "state: review" in t, p.stdout + p.stderr)

# D3. No branch, but the check was edited after it was recorded: refused for that, not for a missing merge.
d = repo(task(check="true", recorded="grep -q done a.txt")); p, t = done(d)
case("D3 an edited check is refused", p.returncode != 0 and "edited" in p.stdout + p.stderr and "state: review" in t, p.stdout + p.stderr)
case("D3 not for a missing merge", MERGE not in p.stdout + p.stderr, p.stdout + p.stderr)

# D4. No branch, the check fails: refused, and not done.
d = repo(task(), done=False); p, t = done(d)
case("D4 a failing check is refused", p.returncode != 0 and "state: review" in t, p.stdout + p.stderr)
case("D4 not for a missing merge", MERGE not in p.stdout + p.stderr, p.stdout + p.stderr)

# D5. No branch, but a worker passed it: its branch is gone, so the merge cannot be shown. Refused.
d = repo(task(extra="  - passed 2026-10-24 worker at abc1234: exit 0 · sha256:%s\n" % fp("grep -q done a.txt"))); p, t = done(d)
case("D5 a worker's task with no branch is refused", p.returncode != 0 and "worker" in p.stdout + p.stderr and "state: review" in t, p.stdout + p.stderr)

# DL1-DL2. Lanes on: a task with no parent, worked in a lane's own sitting with no branch, is done on
# that lane, dated by the lane's sitting, and never on main, where no session works. A made-up project
# placed as LANES.md places it, pushed to a bare origin, with lane alpha claimed in its own folder.
ROOT = os.path.dirname(HERE)
t = tempfile.mkdtemp(); atexit.register(shutil.rmtree, t, True)
o, P = os.path.join(t, "origin.git"), os.path.join(t, "proj")
git(t, "init", "-q", "--bare", "-b", "main", o)
shutil.copytree(os.path.join(ROOT, "templates", "project-boilerplate", "allostatik"), os.path.join(P, "allostatik"))
shutil.copy(SCRIPT, os.path.join(P, "allostatik", "scripts"))
for f in ("scripts/lanes.sh", "workflow-lanes.md"):
    shutil.copy(os.path.join(ROOT, "templates", "lanes", "allostatik", f), os.path.join(P, "allostatik", f))
write(P, ".gitignore", ".claude/worktrees/\n.handoff-*.md\n"); write(P, "a.txt", "start\n"); write(P, TF, task())
git(P, "init", "-q", "-b", "main"); git(P, "config", "user.email", "t@t"); git(P, "config", "user.name", "t")
git(P, "add", "-A"); git(P, "commit", "-qm", "a made-up project, lanes on")
git(P, "remote", "add", "origin", o); git(P, "push", "-q", "-u", "origin", "main")
claim = subprocess.run(["sh", "allostatik/scripts/lanes.sh", "claim", "alpha", "alpha-1"], cwd=P, capture_output=True, text=True)
L = os.path.join(P, ".claude", "worktrees", "alpha-1")
write(L, "a.txt", "done\n"); git(L, "add", "-A"); git(L, "commit", "-qm", "the lane does task a's work")

def placed(d):
    p = subprocess.run([sys.executable, os.path.join("allostatik", "scripts", "tasks.py"), "--done", "a"], cwd=d, capture_output=True, text=True)
    return p, open(os.path.join(d, TF)).read()

p, s = placed(P)
case("DL1 lanes on: --done on main for a task with no parent refuses: no session works on main",
     claim.returncode == 0 and p.returncode == 2 and "no session works on main" in p.stderr and "state: review" in s, claim.stderr + p.stdout + p.stderr)
p, s = placed(L)
case("DL2 lanes on: --done on lane/alpha, where the task was worked: done, dated by the lane's sitting",
     p.returncode == 0 and "state: done" in s and "updated: %s alpha-1" % datetime.date.today().isoformat() in s, p.stdout + p.stderr + s)

print("%d failed" % len(failures)); sys.exit(1 if failures else 0)
