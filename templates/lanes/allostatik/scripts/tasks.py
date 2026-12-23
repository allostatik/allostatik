#!/usr/bin/env python3
"""tasks.py: the task list, the finish-line recorder and the guard's checks, over allostatik/tasks/.

Offered, never required. A project is handed this file when it turns lanes on, if it wants it. No
step of any routine needs it: each check it makes is written out, with its git command, in the lane
routine, allostatik/workflow-lanes.md (## A worker's steps, ## Merging a worker's work). This script
runs the same checks, and refuses what those steps forbid.

It needs Python 3.9 or newer, and git. --close and --verify make a trial merge, which needs git 2.38
or newer. It imports the standard library only and starts no worker. It runs the commands a task's
finish line names, in sh, and no other script of the project. It reads allostatik/scripts/lanes.sh
only to see that the file is there, which is the test that lanes are on.

Once placed, at allostatik/scripts/tasks.py, it is the project's own. It carries no stamp, and no
upgrade reads it or replaces it, so change it to fit the project. The names likeliest to change are
gathered under the imports. It finds the project from where it sits; a copy kept anywhere else is
told the project with --root.

The rules for a task file are allostatik/tasks/README.md. What this script asks of a task beyond
them is under "Ready" below.

Usage:  python3 allostatik/scripts/tasks.py [<mode>] [--root <project>]

  (no mode)        Print the task list: a count line, one line for each queued, claimed, review or
                   parked task, by state and then by id, and the open questions, which are the lines
                   of those tasks that start "Question for the user:". Printed, never saved. Writes
                   nothing.
  --check          Read every task file and print "tasks: OK, <n> open, <q> open questions". Writes
                   nothing.
  --ready [<id>]   Say whether a task is ready to hand to a worker, or why not; with no id, for every
                   listed task. Writes nothing. Exit 1 when the named task is not ready.
  --record <id>    Run each command under ## Done looks like once, from the project root, and write
                   its record line under it, in place of an earlier one. Each must fail: a command
                   that passes already is refused, since it checks nothing. --only <n> records the
                   nth command alone, for a finish line amended while its other commands pass.
  --claim <id>     Hand a ready task to a worker. Run on main, or on lane/<name> for the lane the
                   work returns into; with lanes on, on a lane's branch only. Asks for a clean tree
                   and no change to the task's touches since its as-of. Sets state: claimed, as-of to
                   the branch's head, and updated; on a lane it writes parent, on main it removes one.
  --start <id>     The worker's first check, on task/<id> or worktree-<id>: the tree is clean, the
                   task is claimed (or in review, sent back) and otherwise ready, the branch starts
                   from as-of, and nothing in touches changed on the parent's branch since. Prints
                   "<id>: start ok". Writes nothing.
  --close <id>     The worker's last step, on its branch: the report under ## Integration note has
                   its two top lines, Goal: and Split:, and its three parts, ### What changed,
                   ### What I did not do and ### My doubts, in that order, each with a line under it;
                   nothing outside touches and the task file changed; the finish line is as recorded;
                   a trial merge with the parent's branch is clean; and every command passes. Then it
                   writes a pass line under each command, the report's Verified: line between Goal:
                   and Split:, in place of one written by hand, state: review and updated.
  --verify <id>    The guard's three checks, made by the session that merges, before the merge. They
                   are made against the parent's branch: main, or lane/<name> for the parent the
                   worker's copy of the task names. One: the branch changed only its own task file
                   and the touches the parent's copy of the task names. Two: its finish line is the
                   parent's, line for line, as the lane routine's second check compares them: each
                   line that starts with a command under a heading that is "## Done looks like"
                   exactly. And each of the parent's checks carries its record line, unedited since:
                   a task claimed by hand needs that line too. Three: every command passes on a
                   trial merge, checked out in a temporary folder that is removed afterwards. It
                   asks for no state and no worker's pass: the run on the merge is the evidence.
                   It reads the task's branch as task/<id> or worktree-<id>, and
                   answers not verified when both exist. Where the worker ran in another copy of
                   the project, the branch is the remote's copy, origin/task/<id>, as last fetched.
                   Where this copy's branch and the remote's differ, it judges the one that holds
                   the other; where neither holds the other, it answers not verified, naming both
                   commits. Its first line says which branch and commit it judged. Writes nothing.
  --done <id>      After the merge, on the parent's branch: the tree is clean, the task's branch,
                   read as --verify reads it, is merged with its commits (a merge commit, never a
                   squash or a rebase), the finish line is as recorded, and every command passes.
                   Writes the merging session's pass line, state: done and updated. A task worked
                   with no branch is done the same way: on main, or with lanes on, on the lane that
                   worked it.

Ready. --ready, --claim and --start ask more of a task than the rules file asks, because a worker
has no one to ask. A project that asks less shortens the two lists under the imports. A task is ready
when all of this holds:
  - it is queued, and no pushed lane holds it as claimed, in review or done;
  - approved is set, as "<date> <name>", any name;
  - each of these keys has a value (VALUED): category, updated, as-of, blast-radius, needs, size,
    strategy. as-of is the commit the brief was last checked against, and --claim moves it to the
    branch's head; updated is "<date> <session>";
  - each of these sections has a line under it (SECTIONS): Start here, How we got here, Objective,
    What we might learn, Done looks like, Questions for the user, Constraints, Out of scope,
    Blast radius, Process, Read first;
  - ## Done looks like holds at least one command, each recorded failing and unedited since;
  - each item under ## Read first starts "needed:" or "helpful:";
  - each task it depends on is done;
  - it shares no touches entry with a task that is claimed or in review. Two entries are shared when
    they are the same, when one is a whole file or a folder that holds the other, or when one section
    holds the other. An entry "repo:<name>" names another repository, and is never compared.
What another lane holds is read from each pushed lane not yet merged, by the list, --ready, --claim
and --start, and by no other mode. A task file there that this script cannot read is that lane's to
mend, and stops nothing here: one line on stderr, "tasks: note — ...", names the branch and the file,
and its first line "state: claimed", "state: review" or "state: done" is read as its state, so that
no task a lane holds reads as free.

The lines it writes in a task file, each under its command, indented two spaces:
  - failed <YYYY-MM-DD>: exit <n> · sha256:<fingerprint>                        by --record
  - passed <YYYY-MM-DD> worker at <commit>: exit 0 · sha256:<fingerprint>       by --close
  - passed <YYYY-MM-DD> integrator at <commit>: exit 0 · sha256:<fingerprint>   by --done
The integrator is the session that merged. The fingerprint is the first 12 hex characters of SHA-256
over the command's text. A command runs in sh, from the project root, and cannot hold a backtick.
Exit 0 passes; 125 means it cannot run here; 126 and 127 mean the shell could not run it. In
updated, the session is the last OPENED or REOPENED line of allostatik/session-ledger.md, or on a
lane, the sitting on the last claimed or resumed line of the lane's file. The report's Verified:
line says how many commands passed, at which commit, and which files changed.

Exit codes. 0: done as asked. 1: an answer of not, "<id>: not <ready, claimable, started, closed,
verified or done> — <reasons>", with nothing written. 2: a refusal, one line on stderr that starts
"tasks: REFUSING —", with nothing written: a git that stopped before it could answer, said as
"un-runnable, not passed" with git's own words, and never read as no branch, no file or nothing
changed; no allostatik/ folder at the root; a task file that is not UTF-8 text, or has no header: a
block between a first line that is `---` alone and the next that is, with nothing beside either; a
header line with no key, or a key given twice; no id, title or state; an id that is not the file's
name; a state that is not one of the six; a depends-on that names no task; an id with no task file;
a project kept in a folder inside its repository, which every mode refuses before it reads a
file; a root that is no git repository, or a branch the mode does not run on; a command that exits
125, 126 or 127; no OPENED line and no claimed line to date an edit with; a git older than 2.38.
No input ends in a Python traceback. An error the script did not foresee is a refusal too, exit 2,
which names the error and the line it stopped at; a mode that writes may by then have written a part.
"""
import argparse, datetime, glob, hashlib, io, os, re, shutil, subprocess, sys

# ---- What a project is likeliest to change. ----
MAIN = "main"                           # the main branch, as allostatik/scripts/lanes.sh names it
QUESTION = "Question for the user:"     # starts an open question's line
# What --ready asks of a brief before a worker gets it: a line under each of these sections, and a
# value for each of these header keys. A project that asks less of a brief shortens the two lists.
SECTIONS = ["Start here", "How we got here", "Objective", "What we might learn", "Done looks like",
            "Questions for the user", "Constraints", "Out of scope", "Blast radius", "Process", "Read first"]
VALUED = ["category", "updated", "as-of", "blast-radius", "needs", "size", "strategy"]
# What --close asks of a worker's report, under ## Integration note: two lines on top, then three parts,
# as the lane routine's ## A worker's steps names them. Verified:, between the two lines, is --close's own.
TOP_LINES = ["Goal:", "Split:"]
NOTE_PARTS = ["What changed", "What I did not do", "My doubts"]

STATES = ["queued", "claimed", "review", "parked", "done", "released"]
LISTED = STATES[:4]
REQUIRED = ["id", "title", "state"]

ap = argparse.ArgumentParser(prog="tasks.py", description="Print the task list and open questions from allostatik/tasks/*.md; check, record and move tasks.")
mode = ap.add_mutually_exclusive_group()
mode.add_argument("--check", action="store_true", help="read every task file and print one line of counts; writes nothing")
mode.add_argument("--ready", nargs="?", const="", metavar="ID", help="ready or not, with reasons; writes nothing")
mode.add_argument("--record", metavar="ID", help="run the task's closing checks once and record them failing")
mode.add_argument("--claim", metavar="ID", help="on main or lane/<name>: mark a ready task claimed for a worker")
mode.add_argument("--start", metavar="ID", help="on task/<id>: the worker's start; writes nothing")
mode.add_argument("--close", metavar="ID", help="on task/<id>: the worker's close; records the pass")
mode.add_argument("--verify", metavar="ID", help="check task/<id> or worktree-<id> against its parent's branch and run the checks on the merge; writes nothing")
mode.add_argument("--done", metavar="ID", help="on the parent's branch after the merge, or on main for a task worked there: run the checks and record the task done")
ap.add_argument("--only", type=int, metavar="N", help="with --record: record only closing check N")
ap.add_argument("--root", help="the project root, the folder holding allostatik/; default: found from where this script sits")
args = ap.parse_args()
if args.only is not None and args.record is None: ap.error("--only goes with --record")

def one_line(text):
    """TEXT as it is printed or written down, on one line. A file's name can hold a line break, and would
    write a line of its own, as a verdict or a line of the task file. Each control character, and each byte
    that is not UTF-8, is written escaped: a line break as `\\n`."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]", lambda m: m.group().encode("unicode_escape").decode("ascii"), text)

def refuse(msg):
    sys.stdout.flush()                   # what was printed before stays before, where the two are one log
    sys.stderr.write("tasks: REFUSING — %s\n" % one_line(msg)); sys.exit(2)

SELF = os.path.abspath(__file__)        # read now: Python takes the name away before it reports an error

def stopped(kind, err, trace):
    """The last resort: an error this script did not foresee still ends in one line of its own and
    exit 2, never in a Python traceback. What a mode had written by then stays written."""
    if issubclass(kind, KeyboardInterrupt): return sys.__excepthook__(kind, err, trace)
    at = 0
    while trace is not None:
        if os.path.abspath(trace.tb_frame.f_code.co_filename) == SELF: at = trace.tb_lineno
        trace = trace.tb_next
    sys.stdout.flush()
    sys.stderr.write("tasks: REFUSING — stopped at line %d of this script on an error it did not expect, %s: %s. "
                     "A mode that writes may have written a part: git status shows it\n" % (at, kind.__name__, one_line(str(err))))
    sys.stderr.flush(); os._exit(2)
sys.excepthook = stopped

# A file name or a line printed here can hold what the terminal's encoding cannot write. It is printed
# with that part escaped.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"): stream.reconfigure(errors="backslashreplace")

# The project root: the folder that holds allostatik/. The script sits at allostatik/scripts/tasks.py,
# so the root is three folders up from it. A copy kept anywhere else is told the root with --root.
HERE = os.path.dirname(SELF)
root = os.path.abspath(args.root) if args.root else os.path.dirname(os.path.dirname(HERE))
if not os.path.isdir(os.path.join(root, "allostatik")):
    refuse("no allostatik/ folder in %s: %s" % (root, "check --root" if args.root else
           "this script belongs at allostatik/scripts/tasks.py in a project; from anywhere else, pass --root <project>"))
TASKS = os.path.join(root, "allostatik", "tasks")

def run_git(*a, **env):
    """Run git in the project: (its exit code, what it printed, its own words on stderr). The code is
    None where git could not be started.
    A file name or a file's text that is not UTF-8 is kept as it is, and stops nothing. Git names a
    file as it is, never quoted, as lanes.sh reads it; where this script reads a list of names, it asks
    for them with -z, one name to each NUL, so that a name holding a space is still one name."""
    try: p = subprocess.run(["git", "--no-optional-locks", "-c", "core.quotePath=false", "-C", root] + list(a),
                            capture_output=True, encoding="utf-8", errors="surrogateescape", env=dict(os.environ, **env))
    except OSError as why: return None, "", str(why)
    return p.returncode, p.stdout, p.stderr

def no_answer(name, code, err):
    """Git stopped before it could answer. That is a refusal, never a no, an empty list or a clean tree."""
    refuse("un-runnable, not passed: git %s stopped before it could answer. Run the step again (%s: %s)"
           % (name, "it did not start" if code is None else "exit %d" % code, err.strip().split("\n")[0] or "it said nothing"))

def git(*a, answers=(0,)):
    """Ask git: (its exit code, what it printed). ANSWERS are the exits it answers this question with: 0,
    and 1 too where it says no with it. Any other exit is no answer at all, and is refused."""
    code, out, err = run_git(*a)
    if code not in answers: no_answer(a[0], code, err)
    return code, out

def names(out):
    """The names git printed with -z."""
    return [n for n in out.split("\0") if n]

def merge_tree(base, ours, theirs):
    """The trial merge: (the merged tree, the files that clash, or None where none does). It moves no
    branch. BASE is the commit the two share, None where they share none, which git will not merge."""
    code, out, err = run_git("merge-tree", "--write-tree", "--name-only", "-z", ours, theirs)
    if base is None: refuse("the trial merge could not run: git merge-tree exited %s" % code)
    if code not in (0, 1): no_answer("merge-tree", code, err)
    fields = out.split("\0")                     # the tree, each clashing file, an empty field, git's messages
    clash = []
    for n in fields[1:]:
        if not n: break
        clash.append(n)
    return fields[0], clash if code else None

# The project is its repository's top folder, as the lane steps ask (allostatik/scripts/lanes.sh). Git
# names every file from the repository's top, and a task's touches and this script's own paths start
# at the project. In a project kept in a folder inside its repository the two never meet, and each
# check would read the wrong files without a word. So every mode stops here, before any file is read.
# No git on this machine, and git's own word that it searched and found no repository, are answers too:
# the list, --check, --ready and --record go on without. A repository git will not read is not one: a lane
# there may hold a task that would read as free.
code, inside, err = run_git("rev-parse", "--show-prefix", LC_ALL="C")
IN_GIT = code == 0
if not IN_GIT and shutil.which("git") and "not a git repository (or any" not in err.lower(): no_answer("rev-parse", code, err)
if inside.strip("\n"):
    refuse("the project at %s sits in a folder inside its repository, %s. This script needs the project at "
           "its repository's top folder, as the lane steps do. Nothing read, nothing changed"
           % (root, git("rev-parse", "--show-toplevel")[1].strip("\n")))

def read(path):
    """A file of the project, as text. One that cannot be read as UTF-8 text is refused by name."""
    try:
        with io.open(path, encoding="utf-8") as f: return f.read()
    except (OSError, UnicodeDecodeError) as why:
        refuse("%s cannot be read as UTF-8 text: %s" % (os.path.relpath(path, root), why))

class Odd(Exception):
    """A task file that is not written as allostatik/tasks/README.md says. Its text names the file."""

def header_end(lines, name):
    """The line that closes the header. A header is the block between a first line that is `---` alone
    and the next line that is, as the lane steps read it (allostatik/scripts/lanes.sh). A `---` with a
    space or a tab beside it opens and closes nothing there, so here it is refused, by line."""
    for i, l in enumerate(lines):
        if l == "---":
            if i: return i
        elif l.strip() == "---":
            raise Odd("%s: line %d is %r, not `---` alone, so the header does not %s there: take out what is beside the `---`"
                      % (name, i + 1, l, "close" if i else "open"))
        elif not i: break
    raise Odd("%s has no header (a block between two `---` lines at the top)" % name)

def parse(name, text):
    """A task file's header, as {key: value}."""
    lines, h = text.split("\n"), {}
    for l in lines[1:header_end(lines, name)]:
        if not l.strip(): continue
        k, sep, v = l.partition(":")
        if not sep: raise Odd("%s: header line without a key: %r" % (name, l))
        k = k.strip()
        if k in h: raise Odd("%s: `%s` given twice" % (name, k))
        h[k] = v.strip()
    return h

def strict(reader, *a):
    """A task file the mode cannot go on without: one that is not as the rules write it is a refusal."""
    try: return reader(*a)
    except Odd as why: refuse(str(why))

def header(path, text=None, where=""):
    """The header of the task file at PATH, or of TEXT, its copy on the branch WHERE names."""
    return strict(parse, os.path.basename(path) + where, read(path) if text is None else text)

def commit_at(rev, typed=False):
    """The commit REV names now, in full, or None. A mode that judges a branch asks once and keeps the
    commit: a fetch can move the branch while the checks run, and the answer names only what was judged.
    TYPED is for a revision a person wrote, as as-of is: to a form such as HEAD@{999} git says no with
    128 and not a word."""
    if not rev: return None
    code, out, err = run_git("rev-parse", "--verify", "--quiet", rev + "^{commit}")
    if code not in (0, 1) and not (typed and code == 128 and not err): no_answer("rev-parse", code, err)
    return out.strip() if code == 0 else None

def is_commit(rev, typed=False): return commit_at(rev, typed) is not None

def holds(a, b):
    """Whether commit B is A, or one A was built on."""
    return git("merge-base", "--is-ancestor", b, a, answers=(0, 1))[0] == 0

def in_lanes():
    """{task id: (lane, state)} for each task a pushed lane, not yet merged into MAIN, holds as claimed,
    in review or done, read from the task file's header: a worker started inside a
    lane is claimed there, not on main, until the lane merges. That copy of the file is the other
    lane's to write. One this script cannot read stops no mode here: it is named in one line, with
    its branch, and read as held, in the state its first such line gives, so that no task a lane
    holds reads as free."""
    out = {}
    refs = [r for r in git("for-each-ref", "--format=%(refname)", "refs/remotes/origin/lane/")[1].split("\n") if r]
    main = "refs/remotes/origin/" + MAIN
    if not (refs and is_commit(main)): main = None     # no main as pushed, so no lane is merged into it
    for ref in refs:
        if main and holds(main, ref): continue
        found = git("grep", "--no-color", "-l", "-z", "-E", "^state: (claimed|review|done)$", ref, "--", "allostatik/tasks/", answers=(0, 1))[1]
        for f in names(found):
            path = f.split(":", 1)[1]
            if os.path.basename(path) == "README.md": continue
            text = git("show", "%s:%s" % (ref, path))[1]
            try: st = parse(path, text).get("state", "")
            except Odd as why:
                held = re.search(r"^state: (claimed|review|done)$", text, re.M)
                st = held.group(1) if held else ""
                sys.stderr.write("tasks: note — %s holds a task file this script cannot read (%s). It is that lane's "
                                 "to mend; its line `state: %s` is read as its state\n" % (ref[len("refs/remotes/"):], one_line(str(why)), st))
            if st in ("claimed", "review", "done"):
                out.setdefault(os.path.basename(path)[:-3], (ref[len("refs/remotes/origin/lane/"):], st))
    return out

tasks = {}
for path in sorted(glob.glob(os.path.join(TASKS, "*.md"))):
    name = os.path.basename(path)
    if name == "README.md": continue
    h = header(path)
    for k in REQUIRED:
        if not h.get(k) or h[k] == "—": refuse("%s: no `%s`" % (name, k))
    if h["id"] != name[:-3]: refuse("%s: id `%s` is not the file name" % (name, h["id"]))
    if h["state"] not in STATES: refuse("%s: state `%s` is not one of %s" % (name, h["state"], ", ".join(STATES)))
    h["path"] = path
    tasks[h["id"]] = h
# What other lanes hold is asked by the list, --ready, --claim and --start, and read for no other mode.
ASKS = not args.check and all(m is None for m in (args.record, args.close, args.verify, args.done))
LANES = in_lanes() if ASKS and IN_GIT else {}

for t in tasks.values():
    deps = [d.strip() for d in t.get("depends-on", "—").split(",") if d.strip() not in ("", "—")]
    for d in deps:
        if d not in tasks: refuse("%s: depends-on `%s`, and there is no tasks/%s.md" % (t["id"], d, d))
    t["deps"] = deps

# ---- The ready check and the recorder. ----
CHECK = re.compile(r"^- `([^`]+)`")
RECORD = re.compile(r"^\s+- failed \d{4}-\d{2}-\d{2}: exit \d+ · sha256:([0-9a-f]{12})\s*$")
DONE = "## Done looks like"

def unset(v): return v is None or v.strip() in ("", "—")

def fingerprint(cmd): return hashlib.sha256(cmd.encode("utf-8")).hexdigest()[:12]

def body(path):
    """The file's lines, and the number of the first one after the header."""
    lines = read(path).split("\n")
    return lines, strict(header_end, lines, os.path.basename(path)) + 1

def sections(path, text=None):
    if text is None: lines, start = body(path)
    else: lines = text.split("\n"); start = strict(header_end, lines, os.path.basename(path)) + 1
    out, cur = {}, None
    for l in lines[start:]:
        if l.startswith("## "): cur = l[3:].strip(); out[cur] = []
        elif cur is not None: out[cur].append(l)
    return out

def finish_line(text):
    """The finish line as the lane routine's second hand check prints it, to compare two copies whole:
    each line that starts with a command, "- `", under each heading that is "## Done looks like" exactly."""
    out, inside = [], False
    for l in text.split("\n"):
        if l.startswith("## "): inside = l == DONE
        elif inside and l.startswith("- `"): out.append(l)
    return out

def checks(lines):
    """[(command, [record fingerprints])] from a Done looks like section's lines."""
    out = []
    for l in lines:
        m = CHECK.match(l)
        if m: out.append((m.group(1), [])); continue
        r = RECORD.match(l)
        if r and out: out[-1][1].append(r.group(1))
    return out

def entries(t): return [x.strip() for x in t.get("touches", "—").split(",") if not unset(x)]

def slug(heading): return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")

def split(text, wanted):
    """(the named section's lines, every other line), blank lines dropped. A section runs from
    its heading to the next heading of the same or a higher level, outside code fences."""
    inside, rest, level, fence = [], [], None, False
    for l in (text or "").split("\n"):
        if l.startswith("```"): fence = not fence
        m = None if fence else re.match(r"^(#{1,6}) (.*)$", l)
        if m:
            if level is not None and len(m.group(1)) <= level: level = None
            if level is None and slug(m.group(2)) == wanted: level = len(m.group(1))
        if l.strip(): (inside if level is not None else rest).append(l)
    return inside, rest

def overlap(a, b):
    """Same entry; or one is a whole file and the other that file or a section of it; or one
    section holds the other, read from the file by split()'s rule. A file not there yet
    holds no sections, so two of its sections do not clash."""
    (fa, _, sa), (fb, _, sb) = a.partition("#"), b.partition("#")
    if fa.endswith("/") or fb.endswith("/"):  # a folder covers every file under it
        return (fa.endswith("/") and fb.startswith(fa)) or (fb.endswith("/") and fa.startswith(fb))
    if a == b or (fa == fb and not (sa and sb)): return True
    if fa != fb: return False
    path = os.path.join(root, fa)
    text = read(path) if os.path.isfile(path) else None
    within = lambda x, y: bool(split("\n".join(split(text, x)[0]), y)[0])
    return within(sa, sb) or within(sb, sa)

def reasons(t, any_state=False):
    if t["state"] != "queued" and not any_state: return [t["state"]]
    r = []
    if t["state"] == "queued" and t["id"] in LANES: r.append("%s in lane %s" % (LANES[t["id"]][1], LANES[t["id"]][0]))
    secs = sections(t["path"])
    empty = [s for s in SECTIONS if not any(l.strip() for l in secs.get(s, []))]
    # Every brief section empty: one reason stands in for the rest, since writing the brief fixes them
    # all. *How we got here* counts neither way: a moved task already has it.
    if set(SECTIONS) - {"How we got here"} <= set(empty): r.append("no brief yet")
    else:
        if unset(t.get("approved")): r.append("not approved")
        novalue = [k for k in VALUED if unset(t.get(k))]
        if novalue: r.append("no value: " + ", ".join(novalue))
        if empty: r.append("empty: " + ", ".join(empty))
        cs = checks(secs.get(DONE[3:], []))
        if not cs: r.append("no closing checks")
        for i, (cmd, recs) in enumerate(cs, 1):
            if not recs: r.append("check %d not recorded failing" % i)
            elif recs[-1] != fingerprint(cmd): r.append("check %d edited since it was recorded" % i)
        # Each Read first item says why it is listed.
        unmarked = [l for l in secs.get("Read first", []) if l.startswith("- ") and not re.match(r"- (needed|helpful): ", l)]
        if unmarked:
            one = len(unmarked) == 1
            r.append("Read first: %d item%s say%s neither needed nor helpful" % (len(unmarked), "" if one else "s", "s" if one else ""))
    waits = ["%s (%s)" % (d, tasks[d]["state"]) for d in t["deps"] if tasks[d]["state"] != "done"]
    if waits: r.append("waits on " + ", ".join(waits))
    for o in sorted(tasks.values(), key=lambda o: o["id"]):
        ost = o["state"]
        if ost == "queued" and o["id"] in LANES and LANES[o["id"]][1] != "done": ost = "%s in lane %s" % (LANES[o["id"]][1], LANES[o["id"]][0])
        if o is t or not (ost in ("claimed", "review") or " in lane " in ost): continue
        shared = sorted({a for a in entries(t) for b in entries(o) if overlap(a, b)})
        if shared: r.append("shares %s with %s (%s)" % (", ".join(shared), o["id"], ost))
    return r

def verdict(t):
    r = reasons(t)
    return "%s: %s" % (t["id"], "ready" if not r else "not ready — " + "; ".join(r)), not r

if args.ready is not None:
    if args.ready:
        if args.ready not in tasks: refuse("no task `%s` (no tasks/%s.md)" % (args.ready, args.ready))
        text, ok = verdict(tasks[args.ready]); print(text); sys.exit(0 if ok else 1)
    for t in sorted((t for t in tasks.values() if t["state"] in LISTED), key=lambda t: (LISTED.index(t["state"]), t["id"])):
        print(verdict(t)[0])
    sys.exit(0)

if args.record is not None:
    tid = args.record
    if tid not in tasks: refuse("no task `%s` (no tasks/%s.md)" % (tid, tid))
    path = tasks[tid]["path"]
    lines, start = body(path)
    where, inside = [], False                     # line numbers of the check lines
    for i in range(start, len(lines)):
        if lines[i].startswith("## "): inside = lines[i].strip() == DONE
        elif inside and CHECK.match(lines[i]): where.append(i)
    if not where: refuse("%s: no closing checks under *Done looks like* to record" % tid)
    picked = list(enumerate(where, 1))
    if args.only is not None:
        if not 1 <= args.only <= len(where): refuse("%s: no check %d; it has %d" % (tid, args.only, len(where)))
        picked = [picked[args.only - 1]]
    results = []
    for n, i in picked:
        cmd = CHECK.match(lines[i]).group(1)
        code = subprocess.run(cmd, shell=True, cwd=root, capture_output=True).returncode
        if code == 0: refuse("%s: check %d passes already, so it checks nothing: `%s`" % (tid, n, cmd))
        if code == 125: refuse("%s: check %d cannot run here (exit 125): `%s`" % (tid, n, cmd))
        if code in (126, 127): refuse("%s: check %d could not run (exit %d), a broken check, not a failure: `%s`" % (tid, n, code, cmd))
        results.append((i, cmd, code))
    today = datetime.date.today().isoformat()
    for i, cmd, code in reversed(results):        # bottom up, so earlier line numbers hold
        j = i + 1
        while j < len(lines) and not lines[j].startswith(("- ", "## ")):
            if RECORD.match(lines[j]): del lines[j]
            else: j += 1
        lines.insert(i + 1, "  - failed %s: exit %d · sha256:%s" % (today, code, fingerprint(cmd)))
    io.open(path, "w", encoding="utf-8").write("\n".join(lines))
    print("tasks: recorded %d check%s failing in %s" % (len(results), "" if len(results) == 1 else "s", tid))
    sys.exit(0)


# ---- The worker's moves. ----
# A project with lanes (lanes.sh present, the one test of it): every session works in a lane, and none
# on main, so nothing is claimed or done there.
LANES_MODE = os.path.exists(os.path.join(root, "allostatik", "scripts", "lanes.sh"))
ON_MAIN = "in a project with lanes no session works on %s: run it on the lane/<name> branch of the sitting's lane, as lane/session" % MAIN
PASS = re.compile(r"^\s+- passed \d{4}-\d{2}-\d{2} (worker|integrator) at [0-9a-f]+: exit 0 · sha256:[0-9a-f]{12}\s*$")
LEDGER = os.path.join(root, "allostatik", "session-ledger.md")

def need(tid):
    if tid not in tasks: refuse("no task `%s` (no tasks/%s.md)" % (tid, tid))
    if not IN_GIT: refuse("%s is not a git repository" % root)
    return tasks[tid]

def branch(): return git("symbolic-ref", "--quiet", "--short", "HEAD", answers=(0, 1))[1].strip()   # "" on a detached HEAD

def dirty(): return git("status", "--porcelain", "--untracked-files=normal")[1].strip() != ""   # new files too, whatever the user's settings hide

def short(rev): return git("rev-parse", "--short", rev)[1].strip()

def task_branch(tid):
    """The task's branch: (the commit judged, the branch as said, what to say of it, reasons it cannot be).
    Its name is task/<id> (the worker's steps) or worktree-<id> (`claude -w`), read as refs/heads/ so
    that a tag of the same name never stands in. Where the worker ran in another copy of the project,
    it is the remote's copy, origin/task/<id>, as last fetched. Where this copy and the remote's both
    exist and differ, the one that holds the other is judged, and that is said; where neither holds the
    other, neither is judged. With no branch at all: (None, None, "", [])."""
    found = []
    for n in ("task/" + tid, "worktree-" + tid):
        h, o = commit_at("refs/heads/" + n), commit_at("refs/remotes/origin/" + n)
        if h or o: found.append((n, h, o))
    if not found: return None, None, "", []
    if len(found) == 2:
        return None, None, "", ["both %s and %s exist, and which one was reviewed is not this script's guess"
                                % (found[0][0], found[1][0])]
    n, h, o = found[0]
    if not o: return h, n, "%s at %s" % (n, short(h)), []
    if not h: return o, "origin/" + n, "origin/%s at %s; there is no %s here" % (n, short(o), n), []
    if h == o: return h, n, "%s at %s, the same commit as origin/%s" % (n, short(h), n), []
    if holds(o, h): return o, "origin/" + n, "origin/%s at %s, which holds %s here at %s" % (n, short(o), n, short(h)), []
    if holds(h, o): return h, n, "%s at %s, which holds origin/%s at %s, not pushed yet" % (n, short(h), n, short(o)), []
    return None, None, "", ["%s here at %s and origin/%s at %s have each moved on from the other, and which one "
                            "was reviewed is not this script's guess" % (n, short(h), n, short(o))]

def parent_name(t):
    """The lane the task's work returns into: its `parent:`, or main when it names none."""
    p = t.get("parent", "")
    return MAIN if unset(p) else p

def parent_branch(name): return MAIN if name == MAIN else "lane/" + name

def parent_ref(name):
    """The parent's branch as this clone has it: the local branch, else the remote's as last fetched."""
    b = parent_branch(name)
    for r in ("refs/heads/" + b, "refs/remotes/origin/" + b):
        if is_commit(r): return r
    return None

def file_at(rev, path):
    """The file at PATH in commit REV, or None where it holds none. Git ends with 128 for a file that is
    not there and for a git that stopped, so after one a second question tells the two apart."""
    at = "%s:%s" % (rev, path)
    code, out, err = run_git("show", at)
    if code == 0: return out
    if path.startswith(("./", "../")) and os.path.normpath(path).split("/")[0] == "..": return None   # above the repository
    if git("rev-parse", "--verify", "--quiet", at, answers=(0, 1))[0] == 1: return None
    sub = git("ls-tree", rev, "--", path)[1].split()
    if sub[:1] == ["160000"] and not is_commit(sub[2]): return None   # a submodule: a commit of another repository
    no_answer("show", code, err)

def moved(a, b, t):
    """The task's touches entries whose text differs between revisions a and b."""
    out = []
    for e in entries(t):
        if e.startswith("repo:"): continue
        path, _, sec = e.partition("#")
        above = os.path.normpath(path).split("/")[0] == ".."   # above the repository: no commit holds it, and file_at says so
        if path.endswith("/") and not above:                    # a folder: git's own name for all it holds, "" where it is not there
            x, y = (git("rev-parse", "--verify", "--quiet", "%s:%s" % (r, path), answers=(0, 1))[1] for r in (a, b))
        else: x, y = file_at(a, path), file_at(b, path)
        if (split(x, sec)[0] != split(y, sec)[0]) if sec else (x != y): out.append(e)
    return out

def session():
    found = re.findall(r"^(?:OPENED|REOPENED) (s\d+)\b", read(LEDGER), re.M) if os.path.exists(LEDGER) else []
    if not found: refuse("no OPENED line in allostatik/session-ledger.md to date the edit with")
    return found[-1]

def sitting(t=None):
    """The sitting an edit is dated with: on lane/<name>, or for a worker whose parent is a lane, that
    lane's sitting from its lane file; otherwise the session's, from the ledger's last OPENED line."""
    b = branch()
    lane = b[len("lane/"):] if b.startswith("lane/") else (parent_name(t) if t is not None and parent_name(t) != MAIN else None)
    lf = os.path.join(root, "allostatik", "lanes", "%s.md" % lane) if lane else None
    if lf and os.path.exists(lf):
        found = re.findall(r"^(?:claimed|resumed) (\S+)", read(lf), re.M)
        if found: return re.sub(r"\.\d+$", "", found[-1])
    return session()

def drop_header(path, key):
    lines = read(path).split("\n")
    end = strict(header_end, lines, os.path.basename(path))
    lines = [l for i, l in enumerate(lines) if not (0 < i < end and l.partition(":")[0].strip() == key)]
    io.open(path, "w", encoding="utf-8").write("\n".join(lines))

def set_header(path, **kv):
    lines = read(path).split("\n")
    end = strict(header_end, lines, os.path.basename(path))
    for k, v in kv.items():
        k = k.replace("_", "-")
        at = [i for i in range(1, end) if lines[i].partition(":")[0].strip() == k]
        if at: lines[at[0]] = "%s: %s" % (k, v)
        else: lines.insert(end, "%s: %s" % (k, v)); end += 1
    io.open(path, "w", encoding="utf-8").write("\n".join(lines))

# The Integration note's parts, NOTE_PARTS, in order. The check reads the
# headings and that each has a line under it; the words are the worker's.
def note_reasons(lines):
    found = []                                   # [heading, has a line under it], in file order
    for l in lines:
        m = re.match(r"### (.+?)\s*$", l)
        if m and m.group(1) in NOTE_PARTS: found.append([m.group(1), False])
        elif found and l.strip(): found[-1][1] = True
    names, r = [h for h, _ in found], []
    missing = [h for h in NOTE_PARTS if h not in names]
    if missing: r.append("Integration note: missing " + ", ".join("### " + h for h in missing))
    empty = [h for h, has in found if not has]
    if empty: r.append("Integration note: nothing under " + ", ".join("### " + h for h in empty))
    if not missing and names != NOTE_PARTS:
        r.append("Integration note: parts out of order, or one repeated; the order is " + ", ".join(NOTE_PARTS))
    return r

# Three lines on top of the note, before its first part. Goal: and
# Split: are the worker's; the check reads that they are there, on top, in order, never their words.
# Verified: is --close's own, written by write_verified once every check has passed.
def top_of(lines):
    """The note's lines before its first part's heading."""
    for i, l in enumerate(lines):
        m = re.match(r"### (.+?)\s*$", l)
        if m and m.group(1) in NOTE_PARTS: return lines[:i]
    return lines

def top_reasons(lines):
    top, r = top_of(lines), []
    found = [p for l in top for p in TOP_LINES if l.startswith(p)]
    missing = [p for p in TOP_LINES if p not in found]
    if missing:
        r.append("Integration note: no %s on top, before ### %s" % (" or ".join(missing), NOTE_PARTS[0]))
    elif found != TOP_LINES:
        r.append("Integration note: top lines out of order, or one repeated; the order is Goal:, then Split:")
    return r

def write_verified(path, n, sha, files):
    """The Verified: line, from --close's own run, right after Goal:, replacing any already on top. A
    file name that is not UTF-8 text is written escaped, since the task file is UTF-8."""
    lines, start = body(path)
    # The note's heading as sections() reads it: the last such heading, whatever space follows it.
    at = max(i for i in range(start, len(lines)) if lines[i].startswith("## ") and lines[i][3:].strip() == "Integration note") + 1
    end = at + len(top_of(lines[at:]))
    top = [l for l in lines[at:end] if not l.startswith("Verified:")]
    goal = next(i for i, l in enumerate(top) if l.startswith("Goal:"))
    shown = one_line(", ".join(files))
    top.insert(goal + 1, "Verified: %d check%s passed at %s; changed %s, all inside touches."
               % (n, "" if n == 1 else "s", sha, shown or "nothing else"))
    io.open(path, "w", encoding="utf-8").write("\n".join(lines[:at] + top + lines[end:]))

def report(tid, word, r):
    print("%s: not %s — %s" % (tid, word, one_line("; ".join(r)))); sys.exit(1)

def git_version():
    m = re.search(r"(\d+)\.(\d+)", git("--version")[1])
    return tuple(int(x) for x in m.groups()) if m else (0, 0)

TODAY = datetime.date.today().isoformat()

def merge_base(a, b):
    """The commit A and B share, or None where their histories share none."""
    code, out = git("merge-base", a, b, answers=(0, 1))
    return out.strip() if code == 0 else None

def edited_outside(t, rel, base, head):
    """(files changed between base and head, besides the task file; those the task's touches do not allow,
    with the section named). Nothing to compare with no BASE, and the trial merge then refuses."""
    if base is None: return [], []
    whole, parts = set(), {}
    for e in entries(t):
        if e.startswith("repo:"): continue
        path, _, sec = e.partition("#")
        if sec: parts.setdefault(path, []).append(sec)
        else: whole.add(path)
    changed = [f for f in names(git("diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none", base, head)[1]) if f != rel]
    out = []
    folders = [w for w in whole if w.endswith("/")]  # a folder covers every file under it
    for f in changed:
        if f in whole or any(f.startswith(w) for w in folders): continue
        if f in parts:
            x, y = file_at(base, f), file_at(head, f)
            for sec in parts[f]: x, y = "\n".join(split(x, sec)[1]), "\n".join(split(y, sec)[1])
            if x == y: continue
            f += " (outside %s)" % ", ".join("#" + s for s in parts[f])
        out.append(f)
    return changed, out

def write_passes(path, who, sha):
    """A pass line under each closing check, after its record and earlier pass lines."""
    lines, start = body(path)
    where, inside = [], False
    for i in range(start, len(lines)):
        if lines[i].startswith("## "): inside = lines[i].strip() == DONE
        elif inside and CHECK.match(lines[i]): where.append(i)
    for i in reversed(where):
        cmd = CHECK.match(lines[i]).group(1)
        j = i + 1
        while j < len(lines) and (RECORD.match(lines[j]) or PASS.match(lines[j])): j += 1
        lines.insert(j, "  - passed %s %s at %s: exit 0 · sha256:%s" % (TODAY, who, sha, fingerprint(cmd)))
    io.open(path, "w", encoding="utf-8").write("\n".join(lines))

def run_checks(tid, cs, cwd, where=""):
    """Run each check in cwd; refuse on 125, 126 or 127; return the fails."""
    fails = []
    for n, (cmd, _) in enumerate(cs, 1):
        code = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True).returncode
        if code == 125: return None, "%s: check %d cannot run here (exit 125): `%s`" % (tid, n, cmd)
        if code in (126, 127): return None, "%s: check %d could not run (exit %d), a broken check: `%s`" % (tid, n, code, cmd)
        if code: fails.append("check %d fails%s (exit %d)" % (n, where, code))
    return fails, None

if args.claim is not None:
    tid = args.claim; t = need(tid)
    on = branch()
    if LANES_MODE and not on.startswith("lane/"):
        refuse("--claim runs on the lane/<name> branch of the lane the worker's work returns into; %s; this is %s" % (ON_MAIN, on or "a detached HEAD"))
    if on != MAIN and not on.startswith("lane/"):
        refuse("--claim runs on %s, or on the lane/<name> branch of the lane the worker's work returns into; this is %s" % (MAIN, on or "a detached HEAD"))
    extra = {"parent": on[len("lane/"):]} if on.startswith("lane/") else {}
    sess = sitting()
    r = reasons(t)
    if dirty(): r.append("uncommitted changes")
    if not is_commit(t.get("as-of"), typed=True): r.append("as-of %s is not a commit here" % t.get("as-of"))
    else:
        m = moved(t["as-of"], "HEAD", t)
        if m: r.append("changed since as-of %s: %s" % (t["as-of"], ", ".join(m)))
    if r: report(tid, "claimable", r)
    head = short("HEAD")
    set_header(t["path"], state="claimed", as_of=head, updated="%s %s" % (TODAY, sess), **extra)
    if not extra and "parent" in t: drop_header(t["path"], "parent")   # claimed on main: main's
    print("%s: claimed at %s on %s. Commit this, then start the worker's branch task/%s from it." % (tid, head, on, tid))
    sys.exit(0)

def worker_reasons(t, tid):
    r = []
    if branch() not in ("task/" + tid, "worktree-" + tid):
        r.append("on %s, not task/%s or worktree-%s" % (branch() or "a detached HEAD", tid, tid))
    if dirty(): r.append("uncommitted changes")
    if t["state"] not in ("claimed", "review"): r.append("state is %s, not claimed" % t["state"])
    return r

if args.start is not None:
    tid = args.start; t = need(tid)
    pn = parent_name(t); pref = parent_ref(pn)
    if pref is None: refuse("no %s branch here to check against" % parent_branch(pn))
    r = worker_reasons(t, tid) + reasons(t, any_state=True)
    asof = t.get("as-of")
    if not is_commit(asof, typed=True): r.append("as-of %s is not a commit here" % asof)
    else:
        if not holds("HEAD", asof): r.append("the branch does not start from as-of %s" % asof)
        m = moved(asof, pref, t)
        if m: r.append("changed on %s since as-of %s: %s" % (parent_branch(pn), asof, ", ".join(m)))
    if r: report(tid, "started", r)
    print("%s: start ok" % tid); sys.exit(0)

if args.close is not None:
    tid = args.close; t = need(tid)
    if git_version() < (2, 38): refuse("the trial merge needs git 2.38 or newer; this is git %d.%d" % git_version())
    pn = parent_name(t); pref = parent_ref(pn); pb = parent_branch(pn)
    if pref is None: refuse("no %s branch here to merge against" % pb)
    secs = sections(t["path"])
    r = worker_reasons(t, tid)
    if not any(l.strip() for l in secs.get("Integration note", [])): r.append("empty: Integration note")
    else: r += top_reasons(secs.get("Integration note", [])) + note_reasons(secs.get("Integration note", []))
    if r: report(tid, "closed", r)
    base = merge_base(pref, "HEAD")
    changed, outside = edited_outside(t, os.path.relpath(t["path"], root), base, "HEAD")
    if outside: r.append("edited outside touches: " + ", ".join(outside))
    cs = checks(secs.get(DONE[3:], []))
    if not cs: r.append("no closing checks")
    for i, (cmd, recs) in enumerate(cs, 1):
        if not recs: r.append("check %d not recorded failing" % i)
        elif recs[-1] != fingerprint(cmd): r.append("check %d edited since it was recorded" % i)
    clash = merge_tree(base, pref, "HEAD")[1]
    if clash is not None: r.append("conflicts with %s in: %s" % (pb, ", ".join(clash) or "(unnamed)"))
    if r: report(tid, "closed", r)
    sha = short("HEAD")
    fails, broken = run_checks(tid, cs, root)
    if broken: refuse(broken)
    if fails: report(tid, "closed", fails)
    sess = sitting(t)
    write_passes(t["path"], "worker", sha)
    write_verified(t["path"], len(cs), sha, changed)
    set_header(t["path"], state="review", updated="%s %s" % (TODAY, sess))
    print("%s: review — %d check%s passed at %s. Commit the task file." % (tid, len(cs), "" if len(cs) == 1 else "s", sha))
    sys.exit(0)


# ---- The merging session's moves. ----
if args.verify is not None:
    tid = args.verify; t = need(tid)
    if git_version() < (2, 38): refuse("the trial merge needs git 2.38 or newer; this is git %d.%d" % git_version())
    bref, br, said, why = task_branch(tid)
    if why: report(tid, "verified", why)
    if bref is None: report(tid, "verified", ["no branch task/%s or worktree-%s, here or on origin" % (tid, tid)])
    print("%s: judging %s" % (tid, said))
    rel = os.path.relpath(t["path"], root)
    btext = file_at(bref, rel)
    if btext is None: report(tid, "verified", ["%s is missing on %s" % (rel, br)])
    pb = parent_branch(parent_name(header(rel, btext)))   # the worker's copy says where its work returns
    if branch().startswith("lane/") and branch() != pb:
        report(tid, "verified", ["on %s, but %s's work returns into %s: verify there" % (branch(), tid, pb)])
    mref = commit_at("refs/heads/" + pb)         # the branch, never a tag of the same name
    if mref is None: refuse("no %s branch here to merge into" % pb)
    mtext = file_at(mref, rel)
    if mtext is None: report(tid, "verified", ["%s is missing on %s" % (rel, pb)])
    mh = header(rel, mtext)
    mc = checks(sections(rel, mtext).get(DONE[3:], []))
    r = []
    # No state and no worker's pass is required: the checks run on the merge below are the evidence, and a
    # worker's own pass is the worker vouching for itself.
    if not mc: r.append("no closing checks on %s" % pb)
    elif finish_line(btext) != finish_line(mtext): r.append("the finish line on %s differs from %s's" % (br, pb))
    else:
        for i, (c, recs) in enumerate(mc, 1):
            if not recs: r.append("check %d not recorded failing on %s" % (i, pb))
            elif recs[-1] != fingerprint(c): r.append("check %d edited on %s since it was recorded" % (i, pb))
    base = merge_base(mref, bref)
    out = edited_outside(dict(mh), rel, base, bref)[1]
    if out: r.append("edited outside %s's touches: " % pb + ", ".join(out))
    tree, clash = merge_tree(base, mref, bref)
    if clash is not None: r.append("conflicts with %s in: %s" % (pb, ", ".join(clash) or "(unnamed)"))
    if r: report(tid, "verified", r)
    judged = (br, short(bref), pb, short(mref))   # asked here, so a git that stops does so before the checks run
    import tempfile
    code, commit, _ = run_git("commit-tree", tree, "-p", mref, "-p", bref, "-m", "verify %s" % br)
    if code != 0: refuse("could not build the merge to run the checks on (git commit-tree exited %s)" % code)
    tmp = tempfile.mkdtemp(prefix="tasks-verify-")
    wt = os.path.join(tmp, "merge")
    try:
        if run_git("worktree", "add", "--detach", "--quiet", wt, commit.strip())[0] != 0:
            refuse("could not check out the merge in a temporary worktree")
        fails, broken = run_checks(tid, mc, wt, " on the merge")
    finally:
        # Remove the one folder this run made, and never prune: a prune drops every folder git cannot
        # reach from here, and another session's own folder reads exactly so.
        run_git("worktree", "remove", "--force", wt)
        real = os.path.realpath(wt)
        code, listed, _ = run_git("worktree", "list", "--porcelain", "-z")
        kept = any(l.startswith("worktree ") and os.path.realpath(l[9:]) == real for l in listed.split("\0"))
        if code != 0: kept = os.path.isdir(wt)   # no list to read: the folder still on disk says it was not removed
        if kept:
            # Kept on disk, so the command named below still has a folder to remove.
            sys.stderr.write("tasks: could not remove the temporary folder %s; it is still in git's list. "
                             "Remove it with: git worktree remove --force %s\n" % (wt, wt))
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    if broken: refuse(broken)
    if fails: report(tid, "verified", fails)
    print("%s: verified — %d check%s passed on the merge of %s (%s) into %s (%s)"
          % ((tid, len(mc), "" if len(mc) == 1 else "s") + judged))
    sys.exit(0)

if args.done is not None:
    tid = args.done; t = need(tid)
    pb = parent_branch(parent_name(t))
    if LANES_MODE and pb == MAIN:   # worked in a lane's own sitting: done there
        if not branch().startswith("lane/"): refuse("--done for a task with no parent lane: %s; this is %s" % (ON_MAIN, branch() or "a detached HEAD"))
        pb = branch()
    if branch() != pb: refuse("--done runs on %s, after the merge; this is %s" % (pb, branch() or "a detached HEAD"))
    bref, br, said, why = task_branch(tid)
    r = list(why)
    if dirty(): r.append("uncommitted changes")
    if bref:
        if not holds("HEAD", bref):
            r.append("%s (%s) is not merged into %s with a merge commit (a squash or rebase merge drops its commits)"
                     % (br, short(bref), pb))
    elif not why and re.search(r"^  - passed \S+ worker at ", read(t["path"]), re.M):
        r.append("a worker passed %s, but neither task/%s nor worktree-%s is here or on origin, so its merge cannot be shown"
                 % (tid, tid, tid))
    # No branch and no worker's pass: the task was worked in the regular sessions, on main or, in a
    # project with lanes, in a lane, as every task reaching past this repository is, so there
    # is no merge to show.
    if t["state"] == "done": r.append("already done")
    cs = checks(sections(t["path"]).get(DONE[3:], []))
    if not cs: r.append("no closing checks")
    for i, (cmd, recs) in enumerate(cs, 1):
        if not recs or recs[-1] != fingerprint(cmd): r.append("check %d edited since it was recorded" % i)
    if r: report(tid, "done", r)
    sha = short("HEAD")
    fails, broken = run_checks(tid, cs, root)
    if broken: refuse(broken)
    if fails: report(tid, "done", fails)
    sess = sitting(t)
    write_passes(t["path"], "integrator", sha)
    set_header(t["path"], state="done", updated="%s %s" % (TODAY, sess))
    print("%s: done — %d check%s passed at %s. Commit the task file." % (tid, len(cs), "" if len(cs) == 1 else "s", sha))
    sys.exit(0)

def line(t):
    st = t["state"]
    if st == "queued" and t["id"] in LANES: st = "%s in lane %s" % (LANES[t["id"]][1], LANES[t["id"]][0])
    s = "- **%s** [`%s`](tasks/%s.md) — %s" % (st, t["id"], t["id"], t["title"])
    if t["deps"]: s += " After %s." % ", ".join("`%s`" % d for d in t["deps"])
    if t.get("trigger", "—") not in ("", "—"): s += " *Trigger: %s.*" % t["trigger"].rstrip(".")
    return s

listed = sorted((t for t in tasks.values() if t["state"] in LISTED), key=lambda t: (LISTED.index(t["state"]), t["id"]))
counts = ", ".join("%d %s" % (sum(1 for t in listed if t["state"] == s), "in review" if s == "review" else s)
                   for s in LISTED)
gone = len(tasks) - len(listed)

# Printed, never saved: a saved list is a file two closing sessions both rewrite.
def questions(t):
    """An open task's open questions: its lines that start with the marker, in file order."""
    lines, start = body(t["path"])
    return [l[len(QUESTION):].strip() for l in lines[start:] if l.startswith(QUESTION)]

asked = [(t["id"], q) for t in listed for q in questions(t)]
if args.check:
    print("tasks: OK, %d open, %d open question%s" % (len(listed), len(asked), "" if len(asked) == 1 else "s"))
    sys.exit(0)
print("*%d open: %s. %d done or released, not listed.*\n" % (len(listed), counts, gone))
for t in listed: print(line(t))
print("\nOpen questions: none." if not asked else "\nOpen questions (%d):" % len(asked))
for tid, q in asked: print("- `%s`: %s" % (tid, q))
