#!/usr/bin/env python3
"""test_tasks_verify_keeps_folders.py — the finish line for the task `verify-prunes-worktrees` (s172).

`scripts/tasks.py --verify` checks a task's branch on a trial merge, in a temporary folder it
removes afterwards. It then runs `git worktree prune`, which drops every folder git cannot
reach from here. A session's own folder made on another side of the same repository, as a
Cowork session's is from the Mac, reads exactly so (LANES.md: no session runs `git worktree prune`),
and a prune cuts a live session off from its work. Each case is a throwaway
repository with one task worked on worktree-a, as test_tasks_integrate.py's W cases build it, and
another session's folder that has been moved away, which is how git sees one it cannot reach.

  P1  after a --verify that passes, the other session's folder is still in git's list
  P2  after a --verify that refuses the branch on a failing check, it is still there too
  P3  --verify leaves no folder of its own behind (holds today, and must keep holding)

Needs git 2.38 or newer, like --verify itself; on an older git it exits 125.
"""
import atexit, hashlib, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# Lifted at 0.4.0 from the suites of the project tasks.py was written in, where the script sat at
# scripts/tasks.py. Here each case runs the copy that ships, which a project places at
# allostatik/scripts/tasks.py when it takes the guard (LANES.md).
SCRIPT = os.path.join(os.path.dirname(HERE), "templates", "lanes", "allostatik", "scripts", "tasks.py")
failures = []

version = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
if tuple(int(x) for x in re.search(r"(\d+)\.(\d+)", version).groups()) < (2, 38):
    print("test_tasks_verify_keeps_folders: needs git 2.38 or newer; this is " + version)
    sys.exit(125)

SECS = ["Start here", "How we got here", "Objective", "What we might learn", "Done looks like",
        "Questions for the user", "Constraints", "Out of scope", "Blast radius", "Process", "Read first"]
TF = os.path.join("allostatik", "tasks", "a.md")
CHECK = "grep -q done a.txt"


def case(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name)
        if detail:
            print("     " + detail.strip().replace("\n", "\n     ")[:1500])


def fp(cmd):
    return hashlib.sha256(cmd.encode("utf-8")).hexdigest()[:12]


def git(d, *a):
    p = subprocess.run(["git"] + list(a), cwd=d, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(a), p.stderr))
    return p.stdout.strip()


def write(d, rel, text):
    os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
    with open(os.path.join(d, rel), "w") as f:
        f.write(text)


def commit(d, msg):
    git(d, "add", "-A")
    git(d, "commit", "-qm", msg)
    return git(d, "rev-parse", "--short", "HEAD")


def worked(result):
    """One approved task, a, worked on worktree-a and never claimed or closed; a.txt holds RESULT."""
    t = tempfile.mkdtemp(prefix="test_verify_keeps_")
    atexit.register(shutil.rmtree, t, True)
    d = os.path.join(t, "proj")
    os.makedirs(d)
    git(d, "init", "-q", "-b", "main")
    git(d, "config", "user.email", "t@t")
    git(d, "config", "user.name", "t")
    body = ("---\nid: a\ntitle: Do a.\ncategory: test\nstate: queued\napproved: 2026-10-23 Ana\n"
            "updated: 2026-10-22 s8\nas-of: —\ndepends-on: —\ntouches: a.txt\nblast-radius: local, reversible\n"
            "needs: shell\nsize: 1 session\nstrategy: dependency\ntrigger: —\ndiscovered-from: —\n---\n")
    for s in SECS:
        body += "\n## %s\n\n" % s
        body += ("- `%s` — it holds.\n  - failed 2026-10-23: exit 1 · sha256:%s\n" % (CHECK, fp(CHECK))
                 if s == "Done looks like" else "Text.\n")
    write(d, "allostatik/plan.md", "# Plan\n")
    write(d, "allostatik/session-ledger.md", "OPENED s9 2026-10-23\n")
    write(d, "a.txt", "start\n")
    write(d, TF, body + "\n## Where it stands\n\n## Integration note\n")
    asof = commit(d, "base")
    with open(os.path.join(d, TF)) as f:
        text = f.read()
    write(d, TF, text.replace("as-of: —", "as-of: %s" % asof))
    commit(d, "approve")
    git(d, "checkout", "-q", "-b", "worktree-a")
    write(d, "a.txt", result)
    commit(d, "work")
    git(d, "checkout", "-q", "main")
    return t, d


def other_sessions_folder(t, d):
    """A session's own folder that git cannot reach from here: made, then moved away."""
    other = os.path.join(t, "other-session")
    git(d, "worktree", "add", "-q", "-b", "lane/x", other)
    shutil.move(other, other + ".elsewhere")
    return os.path.realpath(t) + "/other-session"


def listed(d):
    return [os.path.realpath(l[9:]) if os.path.exists(l[9:]) else l[9:]
            for l in git(d, "worktree", "list", "--porcelain").splitlines() if l.startswith("worktree ")]


def verify(d):
    return subprocess.run([sys.executable, SCRIPT, "--root", d, "--verify", "a"], cwd=d, capture_output=True, text=True)


def still_there(d, other):
    return any(os.path.basename(p) == os.path.basename(other) for p in listed(d))


# P1. A verify that passes.
t, d = worked("done\n")
other = other_sessions_folder(t, d)
before = still_there(d, other)
p = verify(d)
case("P1 the made-up project lists the other session's folder before --verify runs", before, "\n".join(listed(d)))
case("P1 --verify passes the branch", p.returncode == 0 and "verified" in p.stdout, p.stdout + p.stderr)
case("P1 after a --verify that passes, the other session's folder is still in git's list",
     still_there(d, other), "git worktree list now:\n" + "\n".join(listed(d)))

# P2. A verify that refuses the branch: its check fails on the merge.
t, d = worked("not yet\n")
other = other_sessions_folder(t, d)
p = verify(d)
case("P2 --verify refuses a branch whose check fails", p.returncode == 1 and "not verified" in p.stdout, p.stdout + p.stderr)
case("P2 after a --verify that refuses, the other session's folder is still in git's list",
     still_there(d, other), "git worktree list now:\n" + "\n".join(listed(d)))

# P3. Its own temporary folder is gone, with no other folder in play.
t, d = worked("done\n")
n = len(listed(d))
p = verify(d)
case("P3 --verify leaves no folder of its own in git's list",
     p.returncode == 0 and len(listed(d)) == n and not any("tasks-verify-" in x for x in listed(d)),
     p.stdout + p.stderr + "\n".join(listed(d)))

print("%d failed" % len(failures))
sys.exit(1 if failures else 0)
