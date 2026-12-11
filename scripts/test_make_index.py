#!/usr/bin/env python3
"""test_make_index.py — check scripts/make-index.py on small planted records.

The index is what a session loads instead of the record, so the failure that matters
is an entry missing from it while the check says all is well. These cases plant
records and say what must happen; case 9 breaks the script on purpose and expects
its completeness check to refuse.

Restored at 0.4.0 from the flagship's test of its own make-index.py (its history,
fb864bb^), which it kept until it converted to the entries shape and retired the
script (s149). This repository still ships the script, with INDEXING.md, for projects
in the files shape, and had shipped it untested since.

The script here is not the one that test was written for. It is the one 0.3.7
shipped, plus the two fixes of 0.3.15. The flagship's later rewrite (s131: every line
of the record gets an index line, status lines, a completeness check by line address)
never shipped. So each case below is the flagship's where this script does what the
case asks, keeps its number, and is reworded where this script does the plain half of
it. A case that asks what only the rewrite did is left out, and *What is left out*,
at the foot of this file, lists each with what this script does today. Case 19 is
new: what this script's own usage lines promise.

Run from the repo:  python3 scripts/test_make_index.py      (~2 s)
"""
import os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "make-index.py")
TMP = tempfile.mkdtemp(prefix="test-make-index-")   # every planted project sits under it; removed at the end
INDEX = "decisions-and-observations-index.md"

DECISIONS = """# Decisions

| Decision | What | Why |
|---|---|---|
| First row (s1) | one | because |
| Second row (s2) | two | because |
"""

OBS_HEAD = """# Observations

Header prose, never indexed.

"""

BASE = OBS_HEAD + """## Promoted

1. **Promoted one.** body of one.

## Candidates

2. **(Candidate) Two.** body of two.
    **[AMENDED s3 -- an indented line under an entry.]**
Firings, s4: **#2** -- fired again.

## Watch list

2, 3
A roster line, with no number of its own.
"""

failures = []
_n = [0]

def plant(obs, dec=None):
    """A project folder holding the two record files, and nothing else."""
    _n[0] += 1
    d = os.path.join(TMP, "p%03d" % _n[0])
    os.makedirs(os.path.join(d, "allostatik"))
    for name, text in (("decisions.md", DECISIONS if dec is None else dec), ("observations.md", obs)):
        with open(os.path.join(d, "allostatik", name), "w", encoding="utf-8", newline="") as f:
            f.write(text)
    return d

def call(script, d, args=()):
    # -W ignore: make-index.py's own docstring holds a backslash before a plus, which newer Pythons warn about on
    # every run; the warning is not what any case here reads.
    return subprocess.run([sys.executable, "-W", "ignore", script, "--root", d] + list(args),
                          capture_output=True, text=True)

def index_of(d):
    out = os.path.join(d, "allostatik", INDEX)
    return open(out, encoding="utf-8").read() if os.path.exists(out) else ""

def run(obs, script=SCRIPT, args=(), dec=None):
    d = plant(obs, dec)
    p = call(script, d, args)
    return p, index_of(d), d

def lineno(text, start):
    return next(i for i, l in enumerate(text.split("\n"), 1) if l.startswith(start))

def case(name, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", name, (" -- " + detail[-300:]) if not ok else ""))
    if not ok:
        failures.append(name)

src = open(SCRIPT, encoding="utf-8").read()

def broken(old, new):
    """make-index.py with one edit, which must apply: the check is shown to fail."""
    assert src.count(old) == 1, old
    _n[0] += 1
    path = os.path.join(TMP, "broken%03d" % _n[0], "make-index.py")
    os.makedirs(os.path.dirname(path))
    open(path, "w", encoding="utf-8").write(src.replace(old, new))
    return path

# 1. A clean record: every decision row and every numbered observation indexed, each with
#    its own first sentence, its line and its body's length; CURRENT after.
p, idx, d = run(BASE)
v = call(SCRIPT, d, ["--verify"])
case("1 clean record writes and verifies CURRENT",
     p.returncode == 0 and v.returncode == 0 and "CURRENT" in v.stdout, p.stderr + v.stdout)
case("1 a numbered observation is an entry, with its line and its body's length",
     "#1 · **Promoted one.** → observations.md:%d, body 3w" % lineno(BASE, "1.") in idx
     and "#2 · **(Candidate) Two.** → observations.md:%d, body 3w" % lineno(BASE, "2.") in idx, idx)
case("1 a decision row is an entry, numbered in file order, and the table's header row is not",
     "D001 · First row (s1) → decisions.md:%d, body 3w" % lineno(DECISIONS, "| First") in idx
     and "D002 · Second row (s2) → decisions.md:%d, body 3w" % lineno(DECISIONS, "| Second") in idx
     and len(re.findall(r"^D\d+ · ", idx, re.M)) == 2, idx)
case("1 a section with no numbered entry is reproduced, not left empty",
     "\n## Watch list\n" in idx and "\n2, 3\n" in idx and "A roster line, with no number of its own." in idx, idx)
case("1 the sections keep their order, and the header above the first is not indexed",
     idx.index("## Promoted") < idx.index("## Candidates") < idx.index("## Watch list")
     and "Header prose" not in idx, idx)

# 9. The completeness check catches a builder that drops entries. Break the script on
#    purpose and expect a refusal, not a short index: once for observations, once for decisions.
marker = 'm = (re.match(r"^(\\d+)\\.\\s+(\\*\\*.*?\\*\\*)(.*)$", l)'
drop_obs = broken(marker, 'm = (re.match(r"^(\\d+)\\.\\s+(NEVER\\*\\*.*?\\*\\*)(.*)$", l)')
p, idx, _ = run(BASE, script=drop_obs)
case("9 the check is shown to fail: a dropped observation refuses, and no index is written",
     p.returncode != 0 and "REFUSING to write a short index" in p.stderr and "observations 0/2" in p.stderr and idx == "",
     p.stderr)
m_dec = '        n += 1\n        f = l.rstrip("\\n").split(" | ")'
drop_dec = broken(m_dec, '        if "Second" in l:\n            continue\n' + m_dec)
p, idx, _ = run(BASE, script=drop_dec)
case("9 the check is shown to fail: a dropped decision refuses, and no index is written",
     p.returncode != 0 and "REFUSING to write a short index" in p.stderr and "decisions 1/2" in p.stderr and idx == "",
     p.stderr)

# 10. A template's commented example is scaffolding, not an entry, in either file.
obs = OBS_HEAD + "## Candidates\n\n<!-- Example:\n1. An example entry.\n-->\n1. **Real one.** body.\n"
p, idx, _ = run(obs)
case("10 a template's commented example is not an observation",
     p.returncode == 0 and idx.count("#1 · ") == 1 and "#1 · **Real one.**" in idx and "An example entry" not in idx,
     p.stderr + idx)
dec = DECISIONS + "<!-- Example row:\n| An example row | x | y |\n-->\n| Third row (s3) | three | because |\n"
p, idx, _ = run(BASE, dec=dec)
case("10 a commented example row is not a decision",
     p.returncode == 0 and "D003 · Third row (s3)" in idx and "An example row" not in idx, p.stderr + idx)

# 15. What marks a section is a `## ` line the record really holds.
obs = BASE + "<!--\n## Hidden\n-->\n3. **Three.** body.\n"
p, idx, _ = run(obs)
case("15 a commented-out heading opens no section",
     p.returncode == 0 and "## Hidden" not in idx and "#3 · **Three.**" in idx, p.stderr + idx)
p, idx, _ = run(BASE[len(OBS_HEAD):])
case("15 a record whose first line is a section indexes it",
     p.returncode == 0 and "#1 · **Promoted one.**" in idx and "#2 · " in idx, p.stderr + idx)

# 16. Reasonable records that must not refuse or grow entries.
p, idx, _ = run(BASE, dec=DECISIONS + "\nA closing note after the table.\n\n---\n")
case("16 prose and a rule after the decisions table are fine",
     p.returncode == 0 and "D002 · " in idx and len(re.findall(r"^D\d+ · ", idx, re.M)) == 2, p.stderr)
obs = BASE.replace("body of two.", "body of two:") + "   1. A sub-step.\n   5. Another.\n"   # each a full entry, but for its indent
p, idx, _ = run(obs)
case("16 an indented numbered list is not entries",
     p.returncode == 0 and "#5 · " not in idx and idx.count("#1 · ") == 1
     and len(re.findall(r"^#\d+ · ", idx, re.M)) == 2, p.stderr + idx)

# 18. #344's class (s140): the places the script matches text, held to the match it has.
#     Each input below is one a looser match reads differently.
p, idx, d = run(BASE)
os.remove(os.path.join(d, "allostatik", INDEX))
p = subprocess.run([sys.executable, "-W", "ignore", SCRIPT, "--roo", d], capture_output=True, text=True)
case("18 an abbreviated --roo is the root argparse says it is, not this repo",
     p.returncode == 0 and os.path.exists(os.path.join(d, "allostatik", INDEX)), p.stderr)

dec = ("# Decisions\n\n| Decision | What | Why |\n|---|---|---|\n"
       "| Inner words (s3) | unreversed, and obsoletes it | x |\n"
       "| Odd stamp (s4) | [AMENDED cs12 here] | x |\n"
       "| Long stamp (s5) | [AMENDED s1234] | x |\n"
       "| Retired (s6) | this rule was retired | x |\n"
       "| Stamped (s7) | [AMENDED s12] | x |\n"
       "| **[Draft]** name (s8) | plain | x |\n")
p, idx, _ = run(BASE, dec=dec)
case("18 flags: a revision word inside a longer word, and a stamp inside one, flag nothing",
     p.returncode == 0 and all(x in idx for x in (
         "D001 · Inner words (s3) → ", "D002 · Odd stamp (s4) **[AMENDED]** → ",
         "D003 · Long stamp (s5) **[AMENDED]** → ", "D004 · Retired (s6) **[?revised]** → ",
         "D005 · Stamped (s7) **[AMENDED s12]** → ", "D006 · **[Draft]** name (s8) → ")), p.stderr + idx)
case("18 the flagged count is of flags, not of `**[` in a title",
     "4 of these decision titles carry one." in idx, idx)

dec = ("# Decisions\n\nThe table starts at its `|---|` row.\n\n| A | B |\n|---|---|\n"
       "| Dashes --- inside (s3) | x |\n| Pipe |---| inside (s4) | x |\n"
       "| - dash-led (s5) | x |\n\nA closing note with a | pipe.\n")
p, idx, _ = run(BASE, dec=dec)
case("18 decisions: a separator, a pipe or a `---` met mid-line marks nothing",
     p.returncode == 0 and len(re.findall(r"^D\d+ · ", idx, re.M)) == 3 and all(x in idx for x in (
         "D001 · Dashes --- inside (s3) → ", "D002 · Pipe |---| inside (s4) → ",
         "D003 · - dash-led (s5) → ")), p.stderr + idx)

obs = BASE + "\n## Extra\n\na ## b and a ### c\nsee 4. here\nVersion 3. is a note\n3. **Three.** body.\n"
p, idx, _ = run(obs)
case("18 observations: a heading or a number met mid-line marks nothing",
     p.returncode == 0 and "\n## Extra\n" in idx and "a ## b" not in idx   # a section with an entry prints no prose, so the line shows only as a heading
     and [m for m in re.findall(r"^#(\d+) · ", idx, re.M)] == ["1", "2", "3"]
     and "#3 · **Three.** → observations.md:%d, body 1w" % lineno(obs, "3.") in idx, p.stderr + idx)

# 19. What the script's own usage lines promise (new at 0.4.0; the flagship's test had no
#     case for them). --verify writes nothing; a mistyped flag or a wrong root is usage,
#     exit 2, never a write and never "stale"; the record itself is never touched.
p, idx, d = run(BASE)
before = {n: open(os.path.join(d, "allostatik", n), "rb").read() for n in ("decisions.md", "observations.md")}
with open(os.path.join(d, "allostatik", "observations.md"), "a", encoding="utf-8") as f:
    f.write("3. **Three, written after the index.** body.\n")
v = call(SCRIPT, d, ["--verify"])
case("19 --verify on an index its record has outgrown says STALE, exits 1, and writes nothing",
     v.returncode == 1 and "STALE" in v.stdout and index_of(d) == idx and "#3 · " not in index_of(d), v.stdout + v.stderr)
p2 = call(SCRIPT, d)
v = call(SCRIPT, d, ["--verify"])
case("19 a rebuild takes the new entry, and verifies CURRENT again",
     p2.returncode == 0 and "#3 · **Three, written after the index.**" in index_of(d)
     and v.returncode == 0 and "CURRENT" in v.stdout, p2.stderr + v.stdout)
case("19 the record is not modified by a build",
     before["decisions.md"] == open(os.path.join(d, "allostatik", "decisions.md"), "rb").read()
     and open(os.path.join(d, "allostatik", "observations.md"), "rb").read().startswith(before["observations.md"]))
d = plant(BASE)
v = call(SCRIPT, d, ["--verify"])
case("19 --verify with no index yet says STALE, exits 1, and creates none",
     v.returncode == 1 and "STALE" in v.stdout and not os.path.exists(os.path.join(d, "allostatik", INDEX)), v.stdout + v.stderr)
v = call(SCRIPT, d, ["--verfy"])
case("19 a mistyped flag exits 2 and writes nothing",
     v.returncode == 2 and not os.path.exists(os.path.join(d, "allostatik", INDEX)), v.stdout + v.stderr)
empty = os.path.join(TMP, "no-project"); os.makedirs(empty)
v = call(SCRIPT, empty)
case("19 a root with no allostatik/ is usage, exit 2, not stale",
     v.returncode == 2 and "no allostatik/" in v.stderr, v.stdout + v.stderr)

shutil.rmtree(TMP, ignore_errors=True)
print("%d failed" % len(failures) if failures else "all passed")
sys.exit(1 if failures else 0)

# What is left out, and what this script does with each input today (each run at 0.4.0).
# The flagship's rewrite answered all of these; this script is the one before it.
#
#   2   an entry in a shape nothing parses still gets a line   -> it gets none, and the build passes
#   3   a gap in the numbers refuses                            -> it builds, the gap unsaid
#   4   the same number twice refuses                           -> it builds, both lines printed
#   5-8, 12, 17   status lines (archived, merged, revived, unused, promoted) -> it has no status
#       section: such a section is reproduced as prose, and nothing is archived or merged
#   10  a comment that never closes refuses                     -> every entry after it is left
#       out, on both sides of the count, and the build passes
#   10  a record with no section heading refuses                -> it indexes no observation, and passes
#   10  a byte-order mark does not hide the first section       -> it hides it: the entries under
#       the first heading are left out, and the build passes
#   10  a stray carriage return does not shift later addresses  -> it shifts them by one against
#       `sed -n Np`, which is the lookup the index tells its reader to use
#   10, 15  an entry indented, or in the second shape           -> it reads only `N. ` at a line's start
#   11  a `|:---|` separator, a row written `|Tight|x|`         -> it reads neither: no decision is indexed
#   13  a wrong number at a line refuses                        -> its check counts entries, and
#       does not read addresses back
#   14  a fresh install's own record indexes                    -> a fresh install is in the entries
#       shape since 0.3.15 and holds neither file
#   15  a decisions file with no table refuses                  -> it indexes no decision, and passes
#   15  an indented decision row is a row                       -> it is left out, and the build passes
#   15  an indented or fenced `<!--` opens no comment           -> it opens one, to the next `-->`
#   15  text after a comment's close refuses                    -> it is left out, and the build passes
#   16  a row after the table has ended refuses                 -> it is indexed as a decision
#   16  the thousandth decision is read back                    -> it REFUSES the whole index at
#       1,000 decisions: its count reads `D` and exactly three digits
#   16  fenced code in the header is no section and no entry    -> it is read as both
#   18  the lax-builder cases                                   -> they break the rewrite's own lines
