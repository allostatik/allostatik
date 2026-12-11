#!/usr/bin/env python3
"""test_park_plan.py — check retire-plan.py's `[parked]` path on a synthetic plan (s116).

A tiny plan.md with a live section, a `[parked]` section (with a subsection and a
fenced block inside), a `[parked]` list item (s117), a struck item, a struck
bold-head paragraph (s117), a struck italic-head paragraph, an unmarked Status and
a struck one (s161). Expected after --apply: the parked
section and item are in plan-parked.md verbatim and gone from plan.md but for
their head lines and pointers; the struck item and paragraph went to log.md, the
paragraph leaving its bold head and a pointer; the live content is untouched;
the struck Status moved whole; the report prints the plan budget; a second run moves
nothing. Exit 0 PASS, 1 FAIL.
"""
import atexit, io, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "retire-plan.py")

PLAN = """# Plan

## Live section

Live text that must not move.

- **Live item** — stays.
- **~~Struck item~~** — goes to the log.
  Its continuation line.
- **Deferred item; its claim and trigger live in this line. Trigger: X.** [parked]
  Its body, read only when X fires.
  A second body line.

**~~Shipped in s1–s3~~:** history that belongs in the log.
Second line of the paragraph.
Third line, so the block is long enough to leave a stub.

**Live paragraph.** Unmarked, stays.

- **Live item naming a marker** — the hole `STEP-DONE` went through; stays.

*Status s9:* unmarked, stays.

*~~Status s8:~~* struck, so it retires whole.

*~~Old note~~:* an italic head, three lines.
Second italic line.
Third italic line.

## Deferred thing [parked]

Deferred text, read only when its trigger fires.

### A subsection inside it

```
code with ## inside a fence must ride along
```

Last line of the parked section.

## Another live section

Also stays.
"""
tmp = tempfile.mkdtemp(prefix="park-plan-")
# Removed however the run ends, a pass, a failed check or a crash: until 0.4.0 every run left
# its folder behind in the temp folder, one more each time the suite ran.
atexit.register(shutil.rmtree, tmp, ignore_errors=True)
plan, log, parked = (os.path.join(tmp, x) for x in ("plan.md", "log.md", "plan-parked.md"))
io.open(plan, "w", encoding="utf-8").write(PLAN)
io.open(log, "w", encoding="utf-8").write("# Log\n")
def run(*extra):
    return subprocess.check_output([sys.executable, SCRIPT, "--session", "9", "--date", "2026-09-09",
                                    "--plan", plan, "--log", log, "--parked", parked] + list(extra),
                                   text=True)
ok = True
def check(cond, msg):
    global ok
    if not cond: ok = False; print("FAIL:", msg)

dry = run()
check("6 block(s) would move" in dry and "(4 to log, 2 parked)" in dry, "dry run counts: " + dry.strip().splitlines()[-2])
figs = dry.strip().splitlines()[-1]
check(figs.startswith("plan.md: ") and "(budget 3000)" in figs, "one figure, the plan budget, and no Status cap (s161): " + figs)
run("--apply")
p, l, k = (io.open(x, encoding="utf-8").read() for x in (plan, log, parked))
section = PLAN[PLAN.index("## Deferred thing [parked]"):PLAN.index("## Another live section")].rstrip("\n")
body = section.split("\n", 1)[1].strip("\n")
check(body in k, "parked body is in plan-parked.md verbatim")
check("## Deferred thing [parked]" in k, "parked head line is in plan-parked.md")
check("Parked from `plan.md` at s9" in k, "provenance line present")
check("## Deferred thing [parked]" in p and "*Parked at s9 → `knowledge/docs/plan-parked.md`.*" in p, "stub in plan.md")
check("Deferred text" not in p and "code with ##" not in p, "parked body gone from plan.md")
check("Deferred text" not in l, "parked body did NOT go to log.md")
check("Live item naming a marker" in p and "STEP-DONE" not in l,
      "a head line that NAMES a close marker is not retired (s120: \\bDONE\\b matched inside STEP-DONE)")
check("Its continuation line." in l and "Retired from plan.md at s9" in l, "struck item went to log.md")
check("Live text that must not move." in p and "Also stays." in p and "*Status s9:* unmarked, stays." in p, "live content untouched")
check("- **Deferred item; its claim and trigger live in this line. Trigger: X.** [parked]\n  *Parked at s9 → `knowledge/docs/plan-parked.md`.*" in p, "parked item: head line + indented pointer stay")
check("Its body, read only when X fires." not in p and "Its body, read only when X fires.\n  A second body line." in k, "parked item body moved to plan-parked.md verbatim")
check("Its body, read only when X fires." not in l, "parked item body did NOT go to log.md")
check("**~~Shipped in s1–s3~~:**\n*Retired from plan.md at s9* in `log.md`." in p, "struck paragraph: bold head + pointer stay")
check("*~~Old note~~:*\n*Retired from plan.md at s9* in `log.md`." in p and "Second italic line.\nThird italic line." in l, "struck italic paragraph: its head + pointer stay, its body went to log.md (s161)")
check("Status s8" not in p and "*~~Status s8:~~* struck, so it retires whole." in l, "a struck Status line moves whole and leaves nothing (s161)")
check("Second line of the paragraph." not in p and "history that belongs in the log.\nSecond line of the paragraph.\nThird line" in l, "struck paragraph body went to log.md verbatim")
check("**Live paragraph.** Unmarked, stays." in p, "unmarked paragraph untouched")
second = run()
check("0 block(s) would move" in second, "second run moves nothing: " + second.strip().splitlines()[-1])
print("PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
