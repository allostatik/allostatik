#!/usr/bin/env python3
"""test_tasks.py — check scripts/tasks.py, the task list's printer (s132; printed, never saved, since s160).

Each case builds a throwaway project (allostatik/plan.md, which the script must leave
alone, and allostatik/tasks/*.md) and runs the script on it. Written before the script, and
run once against nothing to show every case failing.

Run from the repo:  python3 scripts/test_tasks.py     (~1 s)
"""
import atexit, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# A made-up project with no repository of its own is no folder of a repository further up, wherever the
# temp folder sits: git looks no higher than the temp folder.
os.environ["GIT_CEILING_DIRECTORIES"] = os.path.realpath(tempfile.gettempdir())
# Lifted at 0.4.0 from the suites of the project tasks.py was written in, where the script sat at
# scripts/tasks.py. Here each case runs the copy that ships, which a project places at
# allostatik/scripts/tasks.py when it takes the guard (LANES.md).
SCRIPT = os.path.join(os.path.dirname(HERE), "templates", "lanes", "allostatik", "scripts", "tasks.py")
failures = []

def case(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name)
        if detail: print("     " + detail.strip().replace("\n", "\n     ")[:1500])

PLAN = "# Plan\n\nWhere the project is going. No task list here.\n"

def task(tid, state="queued", title="Do a thing.", trigger="—", depends="—", extra=""):
    return ("---\nid: %s\ntitle: %s\ncategory: test\nstate: %s\napproved: —\n"
            "updated: 2026-10-21 s132\nas-of: abc1234\ndepends-on: %s\ntouches: —\n"
            "blast-radius: —\nneeds: —\nsize: —\nstrategy: —\ntrigger: %s\n"
            "discovered-from: —\n%s---\n\n## How we got here\n\nText.\n" % (tid, title, state, depends, trigger, extra))

def project(tasks, plan=PLAN):
    d = tempfile.mkdtemp()
    atexit.register(shutil.rmtree, d, True)   # leave no folder behind (s165: 12,830 had piled up)
    os.makedirs(os.path.join(d, "allostatik", "tasks"))
    open(os.path.join(d, "allostatik", "plan.md"), "w").write(plan)
    for name, text in tasks.items():
        open(os.path.join(d, "allostatik", "tasks", name), "w").write(text)
    return d

def run(d, *a):
    p = subprocess.run([sys.executable, SCRIPT, "--root", d] + list(a), capture_output=True, text=True)
    f = os.path.join(d, "allostatik", "plan.md")
    return p, open(f).read() if os.path.exists(f) else None

# 1. One line per open task, ordered queued, claimed, review, parked, then by id; done and released not listed.
d = project({"b.md": task("b"), "a.md": task("a", "parked", trigger="the next release"),
             "c.md": task("c", "claimed"), "z.md": task("z", "done"), "y.md": task("y", "released"),
             "r.md": task("r", "review"), "README.md": "# Writing a task file\n"})
p, plan = run(d)
out = p.stdout
ids = re.findall(r"^- .*?\[`([a-z]+)`\]", out, re.M)
case("1 lines ordered by state then id; done, released and README not listed",
     p.returncode == 0 and ids == ["b", "c", "r", "a"], out + p.stderr)
case("1 the count line names each state", "4 open" in out and "2 done or released" in out, out)
case("1 each line links its file", "(tasks/b.md)" in out, out)
case("1 no open questions says so", "Open questions: none." in out, out)

# 2. Printed, never saved (s160): plan.md is left alone, and a second run prints the same.
case("2 plan.md untouched", bool(ids) and plan == PLAN, plan)
p2, _ = run(d)
case("2 a second run prints the same", p2.returncode == 0 and bool(ids) and p2.stdout == out, p2.stdout)
os.remove(os.path.join(d, "allostatik", "plan.md"))
p2, _ = run(d)
case("2 no plan.md is no matter", p2.returncode == 0 and p2.stdout == out, p2.stdout + p2.stderr)

# 3. --check reads every task file, prints one line of counts, and writes nothing.
d = project({"b.md": task("b"), "z.md": task("z", "done")})
p, plan = run(d, "--check")
case("3 --check prints the counts and writes nothing",
     p.returncode == 0 and p.stdout.strip() == "tasks: OK, 1 open, 0 open questions" and plan == PLAN, p.stdout + p.stderr)

# 4. A trigger shows only when set; depends-on shows as After.
d = project({"a.md": task("a", "parked", trigger="the next release", depends="b"), "b.md": task("b")})
p, plan = run(d)
la = next((l for l in p.stdout.split("\n") if "`a`" in l), "")
lb = next((l for l in p.stdout.split("\n") if "`b`" in l), "")
case("4 trigger and depends-on shown when set", "Trigger: the next release" in la and "After `b`" in la, la)
case("4 nothing shown for a dash", bool(lb) and "Trigger" not in lb and "After" not in lb, lb)

# 5-8. Refusals: exit 2, plan.md untouched.
for n, files, plan_text, why, word in [
        ("5", {"a.md": task("b")}, PLAN, "an id that is not its file name", "id"),
        ("6", {"a.md": task("a", "doing")}, PLAN, "a state outside the list", "state"),
        ("7", {"a.md": "# no header\n"}, PLAN, "a file with no header", "header"),
        ("9", {"a.md": task("a", extra="title: Again.\n")}, PLAN, "a key given twice", "twice"),
        ("10", {"a.md": task("a", depends="ghost")}, PLAN, "depends-on naming no task", "ghost")]:
    d = project(files, plan_text)
    p, plan = run(d)
    case("%s refuses %s, says why, and writes nothing" % (n, why),
         p.returncode == 2 and p.stderr.startswith("tasks: REFUSING") and word in p.stderr and plan == plan_text,
         p.stdout + p.stderr)

# ---- Build step 3 (s133): --ready and --record. Written before the code, shown failing.
import datetime, hashlib
TODAY = datetime.date.today().isoformat()
SECS = ["Start here", "How we got here", "Objective", "What we might learn", "Done looks like",
        "Questions for the user", "Constraints", "Out of scope", "Blast radius", "Process", "Read first"]

def fp(cmd):
    return hashlib.sha256(cmd.encode("utf-8")).hexdigest()[:12]

def full(tid, state="queued", approved="2026-10-22 Ana", depends="—", touches="—", needs="shell",
         checks=("false",), recorded=True, empty=()):
    """A task with every part filled: ready unless a parameter takes something away."""
    t = ("---\nid: %s\ntitle: Do %s.\ncategory: test\nstate: %s\napproved: %s\n"
         "updated: 2026-10-22 s133\nas-of: abc1234\ndepends-on: %s\ntouches: %s\n"
         "blast-radius: local, reversible\nneeds: %s\nsize: 1 session\nstrategy: dependency\n"
         "trigger: —\ndiscovered-from: —\n---\n" % (tid, tid, state, approved, depends, touches, needs))
    for s in SECS:
        t += "\n## %s\n\n" % s
        if s in empty: continue
        if s == "Done looks like" and checks:
            for c in checks:
                t += "- `%s` — it holds.\n" % c
                if recorded: t += "  - failed %s: exit 1 · sha256:%s\n" % (TODAY, fp(c))
        else:
            t += "Text.\n"
    return t + "\n## Where it stands\n\n## Integration note\n"

def ready(d, *ids):
    p = subprocess.run([sys.executable, SCRIPT, "--root", d, "--ready"] + list(ids), capture_output=True, text=True)
    return p, {l.split(":")[0]: l for l in p.stdout.split("\n") if ":" in l}

def snapshot(d):
    out = {}
    for base, _, files in os.walk(d):
        for f in files: out[os.path.join(base, f)] = open(os.path.join(base, f), "rb").read()
    return out

# 11. A complete, approved, recorded task reads ready; asked by id, it exits 0.
d = project({"a.md": full("a")})
p, L = ready(d)
case("11 a complete task reads `a: ready`", p.returncode == 0 and L.get("a", "").strip() == "a: ready", p.stdout + p.stderr)
p, _ = ready(d, "a")
case("11 asked by id, a ready task exits 0", p.returncode == 0, p.stdout + p.stderr)

# 12. Each gap is named as a reason; asked by id, a task that is not ready exits 1.
for n, t, word in [
        ("12a", full("a", approved="—"), "approved"),
        ("12b", full("a", empty=("Objective",)), "Objective"),
        ("12c", full("a", needs="—"), "needs"),
        ("12d", full("a", checks=()), "no closing checks"),
        ("12e", full("a", recorded=False), "not recorded"),
        ("12f", full("a").replace("- `false`", "- `true`"), "edited")]:
    d = project({"a.md": t})
    p, L = ready(d)
    line = L.get("a", "")
    p1, _ = ready(d, "a")
    case("%s not ready, and the reason names %r" % (n, word),
         p.returncode == 0 and "not ready —" in line and word in line and p1.returncode == 1, p.stdout + p.stderr)

# 13. A task that is not queued gets its state as its only reason.
d = project({"a.md": task("a", "parked", trigger="later"), "b.md": task("b")})
p, L = ready(d)
case("13 a parked task's only reason is its state", L.get("a", "").strip() == "a: not ready — parked", p.stdout + p.stderr)
# A queued task whose brief is unwritten (every required part empty but *How we got here*) gets one
# reason, `no brief yet`, in place of the approval, value, section and check reasons (s135, from s133's first run).
case("13 a moved queued task reads `b: not ready — no brief yet`",
     L.get("b", "").strip() == "b: not ready — no brief yet", p.stdout + p.stderr)

# 13b. With no brief, what a brief cannot fix still shows: a wait on another task.
d = project({"a.md": task("a", depends="c"), "c.md": task("c")})
p, L = ready(d)
case("13b a task with no brief still names what it waits on",
     L.get("a", "").strip() == "a: not ready — no brief yet; waits on c (queued)", p.stdout + p.stderr)

# 13c. A brief begun but not finished keeps the full list of what is missing.
d = project({"a.md": full("a", approved="—", empty=("Objective",))})
p, L = ready(d)
case("13c a part-written brief still lists each gap",
     "not approved" in L.get("a", "") and "Objective" in L.get("a", "") and "no brief yet" not in L.get("a", ""),
     p.stdout + p.stderr)

# 13d. Empty headings (a file copied from the README's shape) are still an unwritten brief, and a shared
# touches entry still shows (s135, from the review: wrong versions that dropped `shares` passed 13-13c).
d = project({"a.md": full("a", approved="—", touches="x.py", empty=tuple(s for s in SECS if s != "How we got here")),
             "c.md": full("c", state="claimed", touches="x.py")})
p, L = ready(d)
case("13d an unwritten brief with empty headings: no brief yet, and what it shares",
     L.get("a", "").strip() == "a: not ready — no brief yet; shares x.py with c (claimed)", p.stdout + p.stderr)

# 13e, 13f. A brief begun keeps the full list: Objective and Done looks like still empty, or only Start here written.
for n, t in [("13e", full("a", approved="—", empty=("Objective", "Done looks like"))),
             ("13f", full("a", approved="—", empty=tuple(s for s in SECS if s != "Start here")))]:
    d = project({"a.md": t})
    p, L = ready(d)
    case("%s a begun brief keeps the full list" % n,
         "not approved" in L.get("a", "") and "no brief yet" not in L.get("a", ""), p.stdout + p.stderr)

# 13g. *How we got here* does not count either way: a file with every section empty has no brief yet.
d = project({"a.md": full("a", approved="—", empty=tuple(SECS))})
p, L = ready(d)
case("13g a file with nothing written has no brief yet",
     L.get("a", "").strip() == "a: not ready — no brief yet", p.stdout + p.stderr)

# 14. depends-on: ready only when every named task is done.
d = project({"a.md": full("a", depends="b"), "b.md": full("b")})
p, L = ready(d)
case("14 waits on a task that is not done, and names it", "not ready" in L.get("a", "") and "b" in L.get("a", "").split("—", 1)[-1], p.stdout + p.stderr)
d = project({"a.md": full("a", depends="b"), "b.md": full("b", state="done")})
p, L = ready(d)
case("14 ready once it is done", L.get("a", "").strip() == "a: ready", p.stdout + p.stderr)

# 15. touches: a claimed or review task on the same file blocks; a file covers its own #sections; parked does not block.
d = project({"a.md": full("a", touches="allostatik/workflow.md"),
             "c.md": full("c", state="claimed", touches="allostatik/workflow.md#close"),
             "e.md": full("e", touches="scripts/x.py, notes.md#one"),
             "f.md": full("f", state="review", touches="notes.md#two"),
             "g.md": full("g", touches="scripts/x.py"),
             "h.md": full("h", state="parked", touches="scripts/x.py")})
p, L = ready(d)
case("15 a file clashes with a claimed task's section of it, naming the task", "not ready" in L.get("a", "") and "c" in L.get("a", "").split("—", 1)[-1], p.stdout + p.stderr)
case("15 different sections of one file do not clash", L.get("e", "").strip() == "e: ready", p.stdout + p.stderr)
case("15 a parked or queued task's touches do not block", L.get("g", "").strip() == "g: ready", p.stdout + p.stderr)

# 16. --ready lists open tasks only, writes nothing, and refuses an unknown id.
d = project({"a.md": full("a"), "z.md": full("z", state="done"), "b.md": task("b")})
before = snapshot(d)
p, L = ready(d)
case("16 one line per open task; done not listed", sorted(L) == ["a", "b"], p.stdout + p.stderr)
case("16 --ready runs, and writes nothing", p.returncode == 0 and bool(L) and snapshot(d) == before, p.stdout + p.stderr)
p, _ = ready(d, "ghost")
case("16 refuses an unknown id", p.returncode == 2 and p.stderr.startswith("tasks: REFUSING") and "ghost" in p.stderr, p.stdout + p.stderr)

# 17. --record writes one line under each check, and only that; the task then reads ready.
def record(d, tid):
    return subprocess.run([sys.executable, SCRIPT, "--root", d, "--record", tid], capture_output=True, text=True)
d = project({"a.md": full("a", recorded=False)})
p = record(d, "a")
got = open(os.path.join(d, "allostatik", "tasks", "a.md")).read()
case("17 --record writes exactly the record line under the check", p.returncode == 0 and got == full("a"), p.stdout + p.stderr + got)
p, L = ready(d)
case("17 the recorded task reads ready", L.get("a", "").strip() == "a: ready", p.stdout + p.stderr)

# 18. It records the real exit code, and a second run replaces rather than adds.
d = project({"a.md": full("a", checks=("false", "exit 3"), recorded=False)})
record(d, "a"); p = record(d, "a")
got = open(os.path.join(d, "allostatik", "tasks", "a.md")).read()
case("18 records each check's exit code", "exit 3 · sha256:%s" % fp("exit 3") in got, got)
case("18 a second run leaves one record line per check", p.returncode == 0 and got.count("  - failed ") == 2, got)

# 19. Checks run from the project root.
d = project({"a.md": full("a", checks=("test ! -f allostatik/plan.md",), recorded=False)})
p = record(d, "a")
case("19 a check runs from the project root", p.returncode == 0, p.stdout + p.stderr)

# 20-21. Refusals: a check that already passes, or that the shell cannot run; the file is untouched.
for n, cmd, word, why in [("20", "true", "passes", "a check that already passes"),
                          ("21", "no-such-command-s133", "could not run", "a check the shell cannot run")]:
    t = full("a", checks=("false", cmd), recorded=False)
    d = project({"a.md": t})
    p = record(d, "a")
    got = open(os.path.join(d, "allostatik", "tasks", "a.md")).read()
    case("%s --record refuses %s, says why, and writes nothing" % (n, why),
         p.returncode == 2 and word in p.stderr and got == t, p.stdout + p.stderr)

# 22. The index is unchanged by the new modes: --record and --ready leave plan.md alone.
d = project({"a.md": full("a", recorded=False)})
p0, plan0 = run(d)
pr = record(d, "a"); pq, _ = ready(d)
case("22 --record and --ready run, and leave plan.md alone", pr.returncode == 0 and pq.returncode == 0 and open(os.path.join(d, "allostatik", "plan.md")).read() == plan0, pr.stderr + pq.stderr)

# 23. --record refuses a check that exits 125: it cannot run here, the code `git bisect run` reads the same way (s134).
t = full("a", checks=("false", "exit 125"), recorded=False)
d = project({"a.md": t})
p = record(d, "a")
got = open(os.path.join(d, "allostatik", "tasks", "a.md")).read()
case("23 --record refuses a check that exits 125, says it cannot run here, and writes nothing",
     p.returncode == 2 and "cannot run here" in p.stderr and got == t, p.stdout + p.stderr)

# 23b. --record --only N records one check, so a finish line amended mid-task can be recorded
# again while its other checks already pass (s163, `lanes`).
def record_only(d, tid, n):
    return subprocess.run([sys.executable, SCRIPT, "--root", d, "--record", tid, "--only", str(n)], capture_output=True, text=True)
t = full("a", checks=("true", "false"), recorded=False)
d = project({"a.md": t})
p = record_only(d, "a", 2)
got = open(os.path.join(d, "allostatik", "tasks", "a.md")).read()
case("23b --record --only 2 records check 2 although check 1 passes, and only check 2",
     p.returncode == 0 and got.count("  - failed ") == 1 and "exit 1 · sha256:%s" % fp("false") in got, p.stdout + p.stderr + got)
p = record_only(d, "a", 1)
case("23b --record --only refuses the check it names when that check passes",
     p.returncode == 2 and "passes" in p.stderr, p.stdout + p.stderr)
p = record_only(d, "a", 3)
case("23b --record --only refuses a check number the task does not have",
     p.returncode == 2 and "no check 3" in p.stderr, p.stdout + p.stderr)

# 24. Read first says why each item is listed (s137, read-first-why): each list item begins needed: or helpful:.
# 24b guards against refusing a marked list, so it passes before the build too.
def rf(items): return full("a").replace("## Read first\n\nText.\n", "## Read first\n\n" + "".join("- %s\n" % i for i in items))
d = project({"a.md": rf(["`a.md`, the steps."])})
p, L = ready(d)
case("24a an item that says neither needed nor helpful: not ready, naming Read first",
     "not ready" in L.get("a", "") and "Read first" in L.get("a", ""), p.stdout + p.stderr)
d = project({"a.md": rf(["needed: `a.md`, the steps.", "helpful: `b.md`, the model."])})
p, L = ready(d)
case("24b every item says needed or helpful: ready", L.get("a", "").strip() == "a: ready", p.stdout + p.stderr)
d = project({"a.md": rf(["needed: `a.md`.", "`b.md`.", "`c.md`."])})
p, L = ready(d)
case("24c it counts the items that say neither", "2" in L.get("a", "").split("—", 1)[-1], p.stdout + p.stderr)

# 25. A section contains its subsections (s138, tasks/touches-nesting.md): a section runs from its
# heading to the next of the same or a higher level, outside code fences, as split() reads it. The
# fence inside *Parent* holds a heading-like line that must not end the section. 25d guards the other
# way, a sibling, so it passes before the build too; case 15 guards a file that does not exist yet.
NOTES = ("# Notes\n\n## Parent\n\nText.\n\n```\n## Fake\n```\n\n### Child\n\nText.\n\n"
         "#### Grandchild\n\nText.\n\n## Other\n\nText.\n")
def nested(mine, theirs):
    d = project({"a.md": full("a", touches=mine), "c.md": full("c", state="claimed", touches=theirs)})
    open(os.path.join(d, "notes.md"), "w").write(NOTES)
    return ready(d)
p, L = nested("notes.md#parent", "notes.md#child")
case("25a a section clashes with a claimed task's subsection of it, past a fenced heading, naming the task",
     "not ready" in L.get("a", "") and "c (claimed)" in L.get("a", ""), p.stdout + p.stderr)
p, L = nested("notes.md#child", "notes.md#parent")
case("25b a subsection clashes with a claimed task's section around it",
     "not ready" in L.get("a", "") and "c (claimed)" in L.get("a", ""), p.stdout + p.stderr)
p, L = nested("notes.md#parent", "notes.md#grandchild")
case("25c a section clashes with a subsection two levels down",
     "not ready" in L.get("a", "") and "c (claimed)" in L.get("a", ""), p.stdout + p.stderr)
p, L = nested("notes.md#other", "notes.md#child")
case("25d a sibling section does not clash", L.get("a", "").strip() == "a: ready", p.stdout + p.stderr)

# 26. A folder in touches, an entry ending in /, covers every file under it (s146, tasks/record-entries.md
# step 3; D333's rule, for folders). 26c and 26d guard the other way, so they pass before the build too.
def folder(mine, theirs):
    return ready(project({"a.md": full("a", touches=mine), "c.md": full("c", state="claimed", touches=theirs)}))
p, L = folder("allostatik/decisions/", "allostatik/decisions/d001-x.md")
case("26a a folder clashes with a claimed task's file inside it, naming the task",
     "not ready" in L.get("a", "") and "c (claimed)" in L.get("a", ""), p.stdout + p.stderr)
p, L = folder("allostatik/decisions/d001-x.md#part", "allostatik/decisions/")
case("26b a section of a file inside a claimed task's folder clashes",
     "not ready" in L.get("a", "") and "c (claimed)" in L.get("a", ""), p.stdout + p.stderr)
p, L = folder("allostatik/decisions/", "allostatik/decisions-old.md")
case("26c a file whose name only begins like the folder does not clash", L.get("a", "").strip() == "a: ready", p.stdout + p.stderr)
p, L = folder("allostatik/log/", "allostatik/decisions/")
case("26d a sibling folder does not clash", L.get("a", "").strip() == "a: ready", p.stdout + p.stderr)

# 27. Open questions (s160): a line that starts with the marker, in an open task, is printed with the task's id.
# One in a done task is not, and neither is the marker anywhere but the start of a line.
q = ("\n## Where it stands\n\nQuestion for the user: keep the old name? Options: yes, no. Default: yes.\n"
     "Not a `Question for the user:` at the start.\n")
d = project({"a.md": task("a") + q, "z.md": task("z", "done") + q.replace("keep the old name", "a done one")})
p, plan = run(d)
case("27 an open task's question is printed with its id",
     "Open questions (1):\n- `a`: keep the old name? Options: yes, no. Default: yes." in p.stdout, p.stdout + p.stderr)
case("27 a done task's question and the marker mid-line are not", "a done one" not in p.stdout and p.stdout.count("`a`:") == 1, p.stdout)
case("27 a question line does not name a task file", "Open questions" in p.stdout and "tasks/a.md" not in p.stdout.split("Open questions")[1], p.stdout)
p, _ = run(d, "--check")
case("27 --check counts it", p.stdout.strip() == "tasks: OK, 1 open, 1 open question", p.stdout + p.stderr)

# ---- 0.4.0: what a reader of the whole release found. Each case below failed before its fix.

# 28. The script and the workflow are shown whole to whoever takes them, so neither cites a session,
# a decision or an observation of the project they were written in: no s<NN>, D<NNN> or #<NNN>.
WORKFLOW = os.path.join(os.path.dirname(HERE), "templates", "lanes", ".github", "workflows", "allostatik-guard.yml")
CITE = re.compile(r"\bs\d{2,3}\b|\bD\d{3}\b|#\d{3}\b")
for n, f in [("28a", SCRIPT), ("28b", WORKFLOW)]:
    cited = ["%d: %s" % (i, l.strip()) for i, l in enumerate(open(f, encoding="utf-8").read().split("\n"), 1) if CITE.search(l)]
    case("%s %s cites no session, decision or observation of the project it was written in" % (n, os.path.basename(f)),
         not cited, "%d lines:\n%s" % (len(cited), "\n".join(cited)))

# ---- The cases below need git, and a made-up project with lanes on. Nothing of the machine's own git
# settings is read from here on, and each project's commits carry a made-up name.
ROOT = os.path.dirname(HERE)
os.environ.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_MERGE_AUTOEDIT": "no",
                   "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"})

def git(d, *a):
    p = subprocess.run(["git"] + list(a), cwd=d, capture_output=True, text=True)
    if p.returncode != 0: raise RuntimeError("git %s: %s" % (" ".join(a), p.stdout + p.stderr))
    return p.stdout.strip()

def write(d, rel, text):
    os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
    with open(os.path.join(d, rel), "wb") as f: f.write(text if isinstance(text, bytes) else text.encode("utf-8"))

def commit(d, msg):
    git(d, "add", "-A"); git(d, "commit", "-qm", msg)

def tmp():
    d = tempfile.mkdtemp(); atexit.register(shutil.rmtree, d, True)
    return d

def refused(p, *words):
    """Exit 2, one line in the script's own words that holds each of WORDS, and no Python traceback."""
    return (p.returncode == 2 and p.stderr.startswith("tasks: REFUSING") and "Traceback" not in p.stderr
            and all(w in p.stderr for w in words))

def mode(d, *a, root=True):
    """Run the script on project D: with --root, or the project's own placed copy, found from where it sits."""
    cmd = [sys.executable, SCRIPT, "--root", d] if root else [sys.executable, os.path.join("allostatik", "scripts", "tasks.py")]
    return subprocess.run(cmd + list(a), cwd=d, capture_output=True, text=True)

# 29. A project kept in a folder inside its repository: every mode stops at once, as the lane steps do,
# before it reads or writes anything. Git's paths start at the repository's top, and the script's at the
# project, so every check it made there read the wrong files.
t = tmp(); git(t, "init", "-q", "-b", "main")
sub = os.path.join(t, "sub")
write(sub, "allostatik/tasks/x.md", full("x", touches="a.txt", checks=("grep -q done a.txt",), recorded=False)); write(sub, "a.txt", "start\n")
commit(t, "base"); git(t, "checkout", "-q", "-b", "task/x"); write(sub, "a.txt", "done\n"); commit(t, "work"); git(t, "checkout", "-q", "main")
before = snapshot(sub)
for a in [(), ("--check",), ("--ready",), ("--record", "x"), ("--claim", "x"), ("--start", "x"), ("--close", "x"), ("--verify", "x"), ("--done", "x")]:
    p = mode(sub, *a)
    case("29 a project in a folder inside its repository: %s is refused, naming the top folder, and nothing is written" % (" ".join(a) or "the list"),
         refused(p, "top folder", os.path.realpath(t)) and not p.stdout and snapshot(sub) == before, p.stdout + p.stderr)

# 30. A task file that is not as the rules write it is refused in the script's own words, in every mode,
# and no input ends in a Python traceback. The header's two `---` lines are `---` alone: the lane steps
# read them so, and a file one script reads and the other cannot is refused by this one.
ODD = [("30a a header closed by `--- `, with a space after it", task("a").replace("---\n\n## How", "--- \n\n## How"), ("a.md", "---")),
       ("30b a header opened by `--- `, with a space after it", task("a").replace("---\nid:", "--- \nid:"), ("a.md", "---")),
       ("30c a header closed by a tab and `---`", task("a").replace("---\n\n## How", "\t---\n\n## How"), ("a.md", "---")),
       ("30d a file that is not UTF-8 text", task("a").encode("utf-8").replace(b"Do a thing.", b"Do a th\xff\xfeng."), ("a.md", "UTF-8"))]
for name, text, words in ODD:
    d = project({}); write(d, "allostatik/tasks/a.md", text)
    for a in [(), ("--check",), ("--ready",), ("--ready", "a"), ("--record", "a")]:
        p, plan = run(d, *a)
        case("%s: %s is refused, naming the file" % (name, " ".join(a) or "the list"), refused(p, *words) and plan == PLAN, p.stdout + p.stderr)
d = project({}); os.makedirs(os.path.join(d, "allostatik", "tasks", "a.md"))
p, plan = run(d, "--check")
case("30e a folder named as a task file is refused, naming it", refused(p, "a.md"), p.stdout + p.stderr)
# An error the script did not foresee, here a task file it may not write, still ends in one line of its
# own and exit 2. (A user that may write any file cannot make the error, so the case is not run for one.)
if os.geteuid() != 0:
    d = project({"a.md": full("a", recorded=False)}); f = os.path.join(d, "allostatik", "tasks", "a.md"); os.chmod(f, 0o444)
    p = record(d, "a"); os.chmod(f, 0o644)
    case("30f an error the script did not foresee ends in one line of its own, exit 2, and no traceback",
         refused(p, "did not expect", "PermissionError"), p.stdout + p.stderr)

# 31. Lanes on. The list, --check and --ready in a sitting's own folder, with another lane pushed and
# not merged that holds three tasks claimed: one written as the rules say, one whose file name holds a
# space, and one whose header holds a line with no key. That last file is another lane's, and it stops
# no mode here: the script names the branch and the file in one line, and still reads the state.
def lanes_project(tasks):
    """A made-up project with lanes on: the boilerplate, the lane steps and this script placed beside
    its scripts, the two ignore lines, all pushed to a bare origin. Returns its main checkout."""
    t = tmp(); git(t, "init", "-q", "--bare", "-b", "main", "origin.git")
    p = os.path.join(t, "proj")
    shutil.copytree(os.path.join(ROOT, "templates", "project-boilerplate", "allostatik"), os.path.join(p, "allostatik"))
    shutil.copy(os.path.join(ROOT, "templates", "lanes", "allostatik", "scripts", "lanes.sh"), os.path.join(p, "allostatik", "scripts"))
    shutil.copy(os.path.join(ROOT, "templates", "lanes", "allostatik", "workflow-lanes.md"), os.path.join(p, "allostatik"))
    shutil.copy(SCRIPT, os.path.join(p, "allostatik", "scripts"))
    write(p, ".gitignore", ".claude/worktrees/\n.handoff-*.md\n")
    for name, text in tasks.items(): write(p, "allostatik/tasks/" + name, text)
    git(p, "init", "-q", "-b", "main"); commit(p, "a made-up project, lanes on")
    git(p, "remote", "add", "origin", os.path.join(t, "origin.git")); git(p, "push", "-q", "-u", "origin", "main")
    return p

def claim_lane(p, lane):
    """Lane LANE held by its first sitting, in the folder the claim makes, and pushed. Returns the folder."""
    s = subprocess.run(["sh", "allostatik/scripts/lanes.sh", "claim", lane, lane + "-1"], cwd=p, capture_output=True, text=True)
    if s.returncode != 0: raise RuntimeError("lanes.sh claim %s: %s" % (lane, s.stdout + s.stderr))
    f = os.path.join(p, ".claude", "worktrees", lane + "-1")
    git(f, "push", "-q", "-u", "origin", "lane/" + lane)
    return f

def held(text, lane): return text.replace("state: queued\n", "state: claimed\nparent: %s\n" % lane)

p = lanes_project({"a.md": full("a"), "b.md": full("b"), "my task.md": full("my task"), "other.md": full("other")})
A = claim_lane(p, "alpha"); B = claim_lane(p, "beta")
write(B, "allostatik/tasks/b.md", held(full("b"), "beta"))
write(B, "allostatik/tasks/my task.md", held(full("my task"), "beta"))
write(B, "allostatik/tasks/other.md", held(full("other"), "beta").replace("category: test\n", "category: test\na line with no key\n"))
commit(B, "beta claims three tasks"); git(B, "push", "-q", "origin", "lane/beta")
before = snapshot(os.path.join(A, "allostatik"))
NOTE = lambda p: [l for l in p.stderr.split("\n") if "origin/lane/beta" in l and "other.md" in l]

pl = mode(A, root=False)
case("31a lanes on, the list: exit 0, from the script's own place in a sitting's folder", pl.returncode == 0 and "4 open" in pl.stdout, pl.stdout + pl.stderr)
case("31a the list names the lane that holds a task", "- **claimed in lane beta** [`b`]" in pl.stdout, pl.stdout + pl.stderr)
case("31a a task file whose name holds a space is read on another lane", "- **claimed in lane beta** [`my task`]" in pl.stdout, pl.stdout + pl.stderr)
case("31a another lane's file that does not parse stops nothing: one line names the branch and the file",
     pl.returncode == 0 and len(NOTE(pl)) == 1 and "REFUSING" not in pl.stderr, pl.stdout + pl.stderr)
case("31a and its state is still read: the task reads held there", "- **claimed in lane beta** [`other`]" in pl.stdout, pl.stdout + pl.stderr)
pc = mode(A, "--check", root=False)
case("31b lanes on, --check: exit 0 and the counts, past another lane's file that does not parse",
     pc.returncode == 0 and pc.stdout.strip() == "tasks: OK, 4 open, 0 open questions", pc.stdout + pc.stderr)
pr = mode(A, "--ready", root=False); L = {l.split(":")[0]: l.strip() for l in pr.stdout.split("\n") if ":" in l}
case("31c lanes on, --ready: a task no lane holds is ready, and one a lane holds names the lane",
     pr.returncode == 0 and L.get("a") == "a: ready" and L.get("b") == "b: not ready — claimed in lane beta", pr.stdout + pr.stderr)
case("31c --ready reads the task whose file does not parse on that lane as held there, and says which file",
     L.get("other") == "other: not ready — claimed in lane beta" and len(NOTE(pr)) == 1, pr.stdout + pr.stderr)
po = mode(A, "--ready", "other", root=False)
case("31c asked by id, it is not ready, exit 1, never a refusal", po.returncode == 1 and "claimed in lane beta" in po.stdout, po.stdout + po.stderr)
case("31 the three modes write nothing", snapshot(os.path.join(A, "allostatik")) == before)

print("%d failed" % len(failures) if failures else "all passed")
sys.exit(1 if failures else 0)
