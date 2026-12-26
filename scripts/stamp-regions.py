#!/usr/bin/env python3
"""stamp-regions.py — the reference implementation for Allostatik's stamped regions.

Sixteen regions are upstream-owned, and two more where lanes are on. Everything else in an
install belongs to the adopter.

  name          file (relative to a project root / the template root)   markers
  part1         allostatik/workflow.md                                  BEGIN/END allostatik-part1
  claude-md     CLAUDE.md                                               BEGIN/END allostatik
  agents-md     AGENTS.md                                               BEGIN/END allostatik
  state-check   allostatik/scripts/state-check.sh                       BEGIN/END allostatik-state-check
  build-index   allostatik/scripts/build-index.sh                       BEGIN/END allostatik-build-index
  check-entries allostatik/scripts/check-entries.sh                     BEGIN/END allostatik-check-entries
  session-check allostatik/scripts/session-check.sh                     BEGIN/END allostatik-session-check
  ledger        allostatik/scripts/ledger.sh                            BEGIN/END allostatik-ledger
  routine-NAME  allostatik/routines/NAME.md, seven of them (0.5.0)      BEGIN/END allostatik-routine-NAME
  routine-core  allostatik/routines/core.md, the core's page (0.6.0)    BEGIN/END allostatik-routine-core
  lanes-routine allostatik/workflow-lanes.md                            BEGIN/END allostatik-lanes-routine
  lanes         allostatik/scripts/lanes.sh                             BEGIN/END allostatik-lanes

The seven routine files are Part 1's rarely-run routines, moved word for word to files read
at their moment: about, close, files-shape, first-run, offer-lanes, stamps, upgrade-contract.
Each is its whole file, as the lane routine is, and each applies with part1 or not at all.
A routine file that Part 1 names and the project lacks fails; an install from before 0.5.0
has none, and Part 1 there names none.

The core's page sits beside them and is stamped and read as they are, its whole file. It is not
one of the seven: Part 1 reads it only where the project has it, so it never applies with part1.
An upgrade offers it, as it offers state-check, and a project that declined it passes every check.

The last two are the lane files, lanes-routine and lanes. Lanes are on where a project holds
allostatik/scripts/lanes.sh, and that is the one test. With lanes off the two are not read
at all. With lanes on they are read as the other sixteen are. A project that holds one of those two
files without the other fails the check, named as a fault. In this repository the eight, the
seven routine files and the core's page sit under templates/project-boilerplate/, which every installer
copies, and the two under templates/lanes/, which none does.

A stamp lives on the BEGIN marker line. The markdown regions write their markers as HTML
comments; the scripts write the same markers as `#` comment lines (line 2, after the
shebang, and the last line), so each stays a runnable POSIX script:

  <!-- BEGIN allostatik-part1 v0.3.4 sha256:1a2b3c4d5e6f -->
  <!-- BEGIN allostatik v0.3.4 sha256:1a2b3c4d5e6f (managed — …) -->
  # BEGIN allostatik-state-check v0.3.13 sha256:1a2b3c4d5e6f

THE HASH (the one definition everything else copies): sha256 over the bytes strictly
between the two marker lines — from the character after the BEGIN line's newline up to,
not including, the first character of the END line — with CRLF normalized to LF (and
only CRLF: a lone CR is content), UTF-8, truncated to the first 12 hex characters.
`sed 's/\\r$//' | sha256sum` over those lines agrees. It is a drift fingerprint, not a
signature: whoever supplies a body can supply its matching stamp.

A stamp always records UPSTREAM's values. Installs copy them; nothing in an install ever
computes or invents a stamp (rule 4 of the placed Upgrade contract). So `--write` exists
for the template repo only; the install-facing modes never write.

Modes
  (none) / --verify   verify the TEMPLATE regions under --root (default: this repo), all
                      eighteen: markers well-formed, stamp version == package version, body
                      hash == stamp hash, no invisible characters in any template file or
                      fetched doc. Exit 1 on any failure. This is the suite's and the
                      close's check.
  --write             restamp the template regions, all eighteen, with the package version +
                      computed hash (template mode only), then verify.
  --project PATH      verify an INSTALL: same structural checks (a script, or the lane
                      routine, with a line outside its markers fails, naming the file and
                      the line); a body/stamp mismatch is
                      acceptable only when a permission entry
                      `Upgrade-kept customization (region <name>, v<a>→v<b>, <sitting>)` names
                      the body's hash as sha256:<12hex>: a row of PATH/allostatik/decisions.md,
                      or a file in PATH/allostatik/decisions/ (the entries shape, D379).
                      <sitting> is the name of the sitting that kept it, any lane's: s<N>,
                      or <lane>-<N> as alpha-1. Also flags stale or orphaned parks,
                      foreign files inside a park, and nested instruction files under
                      allostatik/knowledge/docs/. Never writes.
  --classify PATH     compare an install against the template regions under --root and
                      print CURRENT / AHEAD / PRISTINE-STALE / CUSTOMIZED / UNMARKED /
                      NOT-PLACED / ABSENT / MALFORMED per region (the upgrade routine's
                      table), and run the invisible-character tripwire over the install's
                      region files. Sixteen regions with lanes off, eighteen with lanes on; one
                      of the two lane files without the other prints a FAULT line and
                      halts. Never writes.
  --json              machine-readable output for --project / --classify.
  --root DIR          template repo root (default: the parent of this script's directory).

Exit codes: 0 ok, 1 a check failed or a region is malformed, 2 usage.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

REGIONS = {
    # name: (relative file, marker kind)
    "part1": ("allostatik/workflow.md", "allostatik-part1"),
    "claude-md": ("CLAUDE.md", "allostatik"),
    "agents-md": ("AGENTS.md", "allostatik"),
    "state-check": ("allostatik/scripts/state-check.sh", "allostatik-state-check"),
    "build-index": ("allostatik/scripts/build-index.sh", "allostatik-build-index"),
    "check-entries": ("allostatik/scripts/check-entries.sh", "allostatik-check-entries"),
    "session-check": ("allostatik/scripts/session-check.sh", "allostatik-session-check"),
    "ledger": ("allostatik/scripts/ledger.sh", "allostatik-ledger"),
    "lanes-routine": ("allostatik/workflow-lanes.md", "allostatik-lanes-routine"),
    "lanes": ("allostatik/scripts/lanes.sh", "allostatik-lanes"),
}
CORE_PAGE = "routine-core"  # the core's page (0.6.0): stamped as a routine file is, and offered, never placed with part1
ROUTINES = ("about", "close", "core", "files-shape", "first-run", "offer-lanes", "stamps", "upgrade-contract")
for _r in ROUTINES:  # Part 1's rarely-run routines (0.5.0) and the core's page, each its own whole-file region
    REGIONS[f"routine-{_r}"] = (f"allostatik/routines/{_r}.md", f"allostatik-routine-{_r}")
ROUTINE_REGIONS = tuple(f"routine-{r}" for r in ROUTINES)
LANE_REGIONS = ("lanes-routine", "lanes")  # the two lane files: read only where lanes are on, and they apply with part1 or not at all
CORE_REGIONS = tuple(n for n in REGIONS if n not in LANE_REGIONS)  # the sixteen a project has: the eight, the seven routine files, and the core's page, which it may have declined
LANES_ON = Path(REGIONS["lanes"][0])  # lanes are on where a project holds this file: the one test
SCRIPTS = {"state-check": "0.3.13", "build-index": "0.3.15", "check-entries": "0.3.15", "session-check": "0.5.1", "ledger": "0.5.1"}  # the scripts an upgrade brings, and the release that adds each
OFFERED = {"state-check": SCRIPTS["state-check"], CORE_PAGE: "0.6.0"}  # what a project may decline: absent, it fails nothing (UPGRADING step 4)
COUPLED = {"build-index", "check-entries", "session-check", "ledger", *ROUTINE_REGIONS} - set(OFFERED)  # Part 1 runs their modes, or points at them: they apply with part1, as one unit (UPGRADING step 3)
ROUTINES_SINCE = "0.5.0"  # the release that moves the routines out of Part 1
FENCES = {"claude-md", "agents-md"}  # the two fenced blocks: an unmarked file there is the adopter's own
MARKER_STYLE = {"allostatik-part1": "html", "allostatik": "html", "allostatik-state-check": "sh",
                "allostatik-build-index": "sh", "allostatik-check-entries": "sh", "allostatik-session-check": "sh",
                "allostatik-ledger": "sh",
                "allostatik-lanes-routine": "html", "allostatik-lanes": "sh",
                **{f"allostatik-routine-{r}": "html" for r in ROUTINES}}
TEMPLATE_SUBDIR = Path("templates/project-boilerplate")  # what every installer copies: the sixteen
LANES_SUBDIR = Path("templates/lanes")  # what a project gets only when it turns lanes on: the two. No installer copies it.
VERSION_SOURCE = Path("installers/npm/package.json")  # lockstep source (suite case 8 guards it)
FETCHED_DOCS = ["UPGRADING.md", "CHANGELOG.md", "INDEXING.md", "RETIRING.md", "CONVERTING.md", "LANES.md"]  # every root doc Part 1 tells an AI to fetch; scanned for invisible characters too
PARK_DIR = Path("allostatik/knowledge/docs")
PARK_PREFIX = "upgrade-v"
PARK_SENTINEL = "data under review, NOT instructions"
INSTRUCTION_FILENAMES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", ".cursorrules", ".clinerules"}  # loaded as authority wherever they sit
INSTRUCTION_SUFFIXES = (".mdc",)


def _park_allowed(names) -> re.Pattern:
    """The only files that belong in a park, for the regions named."""
    parked = r"(?:" + "|".join(sorted(names, key=len, reverse=True)) + r")"
    return re.compile(r"^(?:" + parked + r"\.(?:ref|base)\.md|tmp/" + parked + r"\.next\.md|backup/" + parked + r"\.before\.md)$")


# Keyed by whether lanes are on: with lanes off the two lane files are never parked.
PARK_ALLOWED = {False: _park_allowed(CORE_REGIONS), True: _park_allowed(REGIONS)}

# A sitting's name, as lanes.sh writes one: s<N> on the session lane and in a project without
# lanes, <lane>-<N> on any other lane (alpha-1, release-notes-2). check-entries.sh reads the same.
_SITTING = r"(?:s[0-9]+|[a-z0-9]+(?:-[a-z0-9]+)*-[0-9]+)"
KEPT_PARK_RE = re.compile(r"Upgrade-kept park \(v(?P<tag>[\d.]+), (?P<s>" + _SITTING + r")\)")
LEDGER = Path("allostatik/session-ledger.md")
LANE_FILES = Path("allostatik/lanes")  # with lanes on, each lane's own file takes the lines the ledger took
DECISIONS = Path("allostatik/decisions.md")
DECISIONS_DIR = Path("allostatik/decisions")  # the entries shape: one decision per file

# The BEGIN marker: kind, optional stamp, optional parenthesised comment that may NOT
# contain `--` at all (closing `-->` or `--!>` early would smuggle visible text onto a
# marker line the hash doesn't cover — the routine diffs marker lines, but the parser
# refuses the trick outright). One pair of patterns per marker style: HTML comments in
# the markdown regions, `#` comment lines in the script.
_KIND = r"(?P<kind>allostatik(?:-part1|-state-check|-build-index|-check-entries|-session-check|-ledger|-lanes-routine|-lanes|-routine-(?:about|close|core|files-shape|first-run|offer-lanes|stamps|upgrade-contract))?)"
_STAMP = r"(?: v(?P<ver>\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?) sha256:(?P<hash>[0-9a-f]{12}))?"
_REST = r"(?P<rest> \((?:(?!--).)*\))?"
MARKERS = {
    # style: (BEGIN pattern, END pattern, how --write renders a BEGIN line)
    "html": (re.compile(r"^<!-- BEGIN " + _KIND + _STAMP + _REST + r" -->$"),
             re.compile(r"^<!-- END " + _KIND + r"(?: \(managed\))? -->$"),
             "<!-- BEGIN {kind} v{ver} sha256:{hash}{rest} -->"),
    "sh": (re.compile(r"^# BEGIN " + _KIND + _STAMP + _REST + r"$"),
           re.compile(r"^# END " + _KIND + r"$"),
           "# BEGIN {kind} v{ver} sha256:{hash}{rest}"),
}
BEGIN_RE, END_RE = MARKERS["html"][0], MARKERS["html"][1]  # the markdown form, for callers that name it
BLESS_RE = re.compile(  # ASCII classes only, so this and check-entries.sh's awk read one title the same way
    r"Upgrade-kept customization \(region (?P<name>[a-z0-9-]+), v?(?P<a>[A-Za-z0-9_.-]+)(?:→|->)v(?P<b>[0-9.]+), (?P<s>" + _SITTING + r")\)"
)
HASH_IN_ROW_RE = re.compile(r"sha256:([0-9a-f]{12})")

# Render-hidden / invisible code points — the Pillar "Rules File Backdoor" and GlassWorm
# classes. Unicode category Cf (format characters: zero-width, bidi controls, tags, soft
# hyphen, interlinear annotation, Arabic number signs, musical controls, …) plus the
# default-ignorable and blank-looking code points outside Cf that can hide text.
EXTRA_INVISIBLE = {
    0x034F,  # combining grapheme joiner
    0x115F, 0x1160,  # Hangul choseong/jungseong fillers
    0x2028, 0x2029,  # line / paragraph separators
    0x2800,  # braille pattern blank
    0x3164,  # Hangul filler
    0xFFA0,  # halfwidth Hangul filler
}
EXTRA_INVISIBLE_RANGES = [
    (0x17B4, 0x17B5),  # Khmer inherent vowels (default-ignorable)
    (0x2065, 0x2065),  # unassigned in the word-joiner block (default-ignorable)
    (0xFE00, 0xFE0F),  # variation selectors
    (0xFFF0, 0xFFF8),  # unassigned specials (default-ignorable)
    (0xE0000, 0xE0FFF),  # tags, variation selectors supplement, and the unassigned rest of the block
]


def _is_invisible(ch: str) -> bool:
    cp = ord(ch)
    if unicodedata.category(ch) == "Cf":
        return True
    if cp in EXTRA_INVISIBLE:
        return True
    return any(lo <= cp <= hi for lo, hi in EXTRA_INVISIBLE_RANGES)


def invisible_hits(text: str) -> list[tuple[int, int, str]]:
    """(line, column, U+XXXX) for every invisible code point in text."""
    hits = []
    for ln, line in enumerate(text.split("\n"), 1):
        for col, ch in enumerate(line, 1):
            if _is_invisible(ch):
                hits.append((ln, col, f"U+{ord(ch):04X}"))
    return hits


def body_hash(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]


def read_text_strict(path: Path) -> str:
    """UTF-8, CRLF→LF only. Raises UnicodeDecodeError on non-UTF-8 bytes."""
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


FENCE_NOTE = " (managed — updated by the upgrade routine, gated on a verbatim diff; your edits belong outside it. Project additions — an extra canonical file to load, say — go below the END marker, outside the fence)"


def mixed_cr(path: Path) -> int | None:
    """The first line of a script that ends in a carriage return where others do not. The hash reads
    CRLF as LF, and a shell does not: one such line changes what the script does (0.5.1)."""
    lines = path.read_bytes().split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    cr = [i for i, l in enumerate(lines, 1) if l.endswith(b"\r")]
    return cr[0] if cr and len(cr) < len(lines) else None


class Region:
    """One parsed region: markers, stamp, body. `error` set when malformed or unmarked."""

    def __init__(self, name: str, path: Path, kind: str):
        self.name, self.path, self.kind = name, path, kind
        self.present = path.is_file()
        self.error: str | None = None
        self.begin_idx = self.end_idx = -1
        self.version: str | None = None
        self.stamp: str | None = None
        self.body: str | None = None
        self.text: str | None = None
        if self.present:
            self._parse()

    def _parse(self) -> None:
        try:
            self.text = read_text_strict(self.path)
        except UnicodeDecodeError as e:
            self.error = f"malformed: not valid UTF-8 ({e.reason} at byte {e.start})"
            return
        lines = self.text.split("\n")
        begin_re, end_re = MARKERS[MARKER_STYLE[self.kind]][:2]
        begins = [(i, m) for i, l in enumerate(lines) for m in [begin_re.match(l)] if m and m.group("kind") == self.kind]
        ends = [(i, m) for i, l in enumerate(lines) for m in [end_re.match(l)] if m and m.group("kind") == self.kind]
        if not begins and not ends:
            self.error = "no markers"  # UNMARKED (part1) or NOT-PLACED (fences) — callers decide
            return
        if len(begins) != 1 or len(ends) != 1:
            self.error = f"malformed: {len(begins)} BEGIN / {len(ends)} END markers for {self.kind}"
            return
        (bi, bm), (ei, _) = begins[0], ends[0]
        if ei <= bi:
            self.error = "malformed: END before BEGIN"
            return
        # no hash covers a marker line, so a stamped one's comment is the one the two fences ship with (0.5.1);
        # one from before fences were stamped had other words, and is classified as unstamped
        if bm.group("rest") and bm.group("hash") and not (self.kind == "allostatik" and bm.group("rest") == FENCE_NOTE):
            self.error = "malformed: its BEGIN marker holds text no release ships"
            return
        if self.is_script and mixed_cr(self.path):
            self.error = f"malformed: line {mixed_cr(self.path)} ends in a carriage return and others do not"
            return
        self.begin_idx, self.end_idx = bi, ei
        self.version, self.stamp = bm.group("ver"), bm.group("hash")
        # bytes strictly between the marker lines; the last body line keeps its newline
        self.body = "\n".join(lines[bi + 1 : ei]) + ("\n" if ei > bi + 1 else "")

    @property
    def stamped(self) -> bool:
        return self.stamp is not None

    @property
    def unmarked(self) -> bool:
        return self.error == "no markers"

    @property
    def malformed(self) -> bool:
        return bool(self.error) and self.error != "no markers"

    @property
    def is_script(self) -> bool:
        return MARKER_STYLE[self.kind] == "sh"

    @property
    def is_whole_file(self) -> bool:
        """The lane routine's region, and each routine file's, is its whole file: BEGIN on its first line, END on its last."""
        return self.name == "lanes-routine" or self.name in ROUTINE_REGIONS

    @property
    def outside(self) -> int | None:
        """A script runs whole: the first line outside its markers that is neither line 1's #!
        nor blank after the END marker, 1-based (s152, as check-entries.sh stamps reads it).
        The lane routine is read whole, and its region is its whole file: there, the first line
        above its BEGIN marker, or the first line below its END that is not blank (0.4.0). A
        line outside the markers sits in no body a stamp covers."""
        if not (self.is_script or self.is_whole_file) or self.body is None:
            return None
        lines = self.text.split("\n")
        for i, l in enumerate(lines):
            l = l[:-1] if l.endswith("\r") else l
            shebang = self.is_script and i == 0 and l.startswith("#!")
            if (i < self.begin_idx and not shebang) or (i > self.end_idx and l.strip()):
                return i + 1
        return None

    @property
    def outside_why(self) -> str:
        """Why a line outside the markers means the file is not the one shipped."""
        if self.is_script:
            return "a script runs whole, so not the script as shipped"
        if self.name in ROUTINE_REGIONS:
            return "a routine file is its whole file, so not the routine file as shipped"
        return "the lane routine is its whole file, so not the lane routine as shipped"

    @property
    def hash(self) -> str | None:
        return body_hash(self.body) if self.body is not None else None


def _points_at(project: Path, r: "Region") -> bool:
    """Part 1 names this routine file or script, so the project needs it. Part 1's own text, between
    its markers, as check-entries.sh reads it: a note in Part 2 naming the file is the adopter's, not a pointer."""
    p1 = Region("part1", project / REGIONS["part1"][0], REGIONS["part1"][1])
    return bool(p1.body) and REGIONS[r.name][0] in p1.body


def package_version(root: Path) -> str:
    data = json.loads((root / VERSION_SOURCE).read_text(encoding="utf-8"))
    return data["version"]


def load_regions(base: Path, names=CORE_REGIONS) -> dict[str, Region]:
    return {n: Region(n, base / REGIONS[n][0], REGIONS[n][1]) for n in names}


def template_regions(root: Path) -> dict[str, Region]:
    """Upstream's copies, all eighteen: the sixteen under templates/project-boilerplate/ and the two
    lane files under templates/lanes/, each laid out as it sits in a project."""
    return {**load_regions(root / TEMPLATE_SUBDIR), **load_regions(root / LANES_SUBDIR, LANE_REGIONS)}


def lanes_state(project: Path) -> tuple[str, str | None]:
    """('off', None): no lane file, so the two lane regions are not read. ('on', None): both
    files, read as the sixteen are. ('fault', what): one without the other, which is never a
    state a project is left in: turning lanes on places both, and turning them off removes both."""
    have = {n: (project / REGIONS[n][0]).is_file() for n in LANE_REGIONS}
    if all(have.values()):
        return "on", None
    if not any(have.values()):
        return "off", None
    here, gone = sorted(LANE_REGIONS, key=lambda n: not have[n])
    return "fault", f"{REGIONS[here][0]} is here and {REGIONS[gone][0]} is not: one of the two lane files without the other"


def project_regions(project: Path) -> tuple[dict[str, Region], str, str | None]:
    """The regions to read in a project (sixteen, or eighteen with lanes on), and its lanes state."""
    state, fault = lanes_state(project)
    return load_regions(project, CORE_REGIONS + (LANE_REGIONS if state == "on" else ())), state, fault


def blessing_rows(project: Path) -> list[dict]:
    """Every live `Upgrade-kept customization …` permission entry, with its hashes: rows of
    decisions.md, and lines of the files in decisions/ (the entries shape, D379), as
    `check-entries.sh stamps` reads them. A line carrying a SUPERSEDED marker no longer
    blesses anything."""
    rows = []
    for f in decision_files(project):
        for line in f.read_text(encoding="utf-8", errors="replace").split("\n"):
            m = BLESS_RE.search(line)
            if m and "[SUPERSEDED" not in line:
                rows.append({**m.groupdict(), "hashes": HASH_IN_ROW_RE.findall(line), "line": line})
    return rows


def _upgrade_state(f: Path, next_session) -> str:
    """One file's reading: 'in-flight', 'stale' or 'none'. `next_session` is how a line that
    starts a later session begins there: `OPENED ` in the ledger, `claimed ` or `resumed ` in
    a lane's file (a string, or a tuple of them)."""
    if not f.is_file():
        return "none"
    state = "none"
    for line in f.read_text(encoding="utf-8", errors="replace").split("\n"):
        if line.startswith(("STEP upgrade ", "STEP-BLOCKED upgrade ")):
            state = "in-flight"
        elif line.startswith(("STEP-DONE upgrade", "STEP-DECLINED upgrade")):
            state = "none"
        elif line.startswith(next_session) and state == "in-flight":
            state = "stale"
    return state


def park_state(project: Path) -> str:
    """'in-flight' = the last `STEP upgrade` has no `STEP-DONE upgrade` and no `OPENED` after it
    (the upgrade belongs to the current session); 'stale' = a later `OPENED` follows it (a
    previous session died mid-upgrade — surface and ask, never resume silently); 'none' otherwise.
    With lanes on the ledger is frozen and an upgrade's lines sit in the file of the lane that
    runs it, where the later session is that lane's next `claimed` or `resumed` line (the lane
    routine, *The park in a lane*). An upgrade is its lane's, and this tool cannot know which
    lane is asking, so one lane's upgrade in flight reads in-flight for the project, and stale
    only once no lane's is."""
    d = project / LANE_FILES
    lanes = sorted(d.glob("*.md")) if (project / LANES_ON).is_file() and d.is_dir() else []
    if not lanes:  # lanes off, or on with none claimed yet: the session that turned them on still writes the ledger
        return _upgrade_state(project / LEDGER, "OPENED ")
    states = {_upgrade_state(f, ("claimed ", "resumed ")) for f in lanes}
    return next((s for s in ("in-flight", "stale") if s in states), "none")


WITHDRAWN = {"superseded", "retired", "corrected"}  # change files that say an entry no longer stands


def withdrawn_entries(project: Path) -> set[str]:
    """Decision files a change file marks superseded, retired or corrected: in the entries shape an
    entry is never edited, so a withdrawal is a change file, not a mark in its text (s153)."""
    out, d = set(), project / "allostatik" / "changes"
    if not d.is_dir():
        return out
    for c in d.glob("*.md"):
        kv = dict(l.split(": ", 1) for l in read_text_strict(c).split("\n") if ": " in l)
        if kv.get("what", "").strip() in WITHDRAWN and kv.get("entry"):
            out.add(kv["entry"].strip())
    return out


def decision_files(project: Path) -> list[Path]:
    """decisions.md, and every file in decisions/ (the entries shape, D379) no change file withdrew."""
    files = [project / DECISIONS] if (project / DECISIONS).is_file() else []
    if (project / DECISIONS_DIR).is_dir():
        gone = withdrawn_entries(project)
        files += sorted(p for p in (project / DECISIONS_DIR).glob("*.md") if p.is_file() and p.stem not in gone)
    return files


def kept_parks(project: Path) -> set[str]:
    """Tags whose park the adopter chose to keep (`Upgrade-kept park (v<tag>, s<N>)` entries)."""
    return {m.group("tag") for f in decision_files(project)
            for line in f.read_text(encoding="utf-8", errors="replace").split("\n")
            for m in [KEPT_PARK_RE.search(line)] if m and "[SUPERSEDED" not in line}


def park_findings(project: Path) -> dict:
    """Parks and nested instruction files under allostatik/knowledge/docs/."""
    out = {"stale": [], "orphaned": [], "foreign": [], "nested": [], "state": park_state(project)}
    d = project / PARK_DIR
    if not d.is_dir():
        return out
    kept = kept_parks(project)
    allowed = PARK_ALLOWED[lanes_state(project)[0] == "on"]
    for p in sorted(d.iterdir()):
        if not (p.is_dir() and p.name.startswith(PARK_PREFIX)):
            continue
        tag = p.name[len(PARK_PREFIX):]
        if tag in kept:
            pass  # deliberately kept
        elif out["state"] == "stale":
            out["stale"].append(p)
        elif out["state"] == "none":
            out["orphaned"].append(p)
        for f in sorted(q for q in p.rglob("*") if q.is_file()):
            if not allowed.match(f.relative_to(p).as_posix()):
                out["foreign"].append(f)
    out["nested"] = sorted(q for q in d.rglob("*") if q.is_file() and (q.name in INSTRUCTION_FILENAMES or q.name.endswith(INSTRUCTION_SUFFIXES)))
    return out


# ---------------------------------------------------------------- reporting
class Report:
    def __init__(self):
        self.ok_n = self.fail_n = 0
        self.lines: list[str] = []

    def ok(self, msg: str) -> None:
        self.ok_n += 1
        self.lines.append(f"  ok    {msg}")

    def fail(self, msg: str) -> None:
        self.fail_n += 1
        self.lines.append(f"  FAIL  {msg}")

    @property
    def failures(self) -> list[str]:
        return [l.strip() for l in self.lines if l.startswith("  FAIL")]

    def finish(self) -> int:
        print("\n".join(self.lines))
        print(f"\npassed: {self.ok_n}  failed: {self.fail_n}")
        return 0 if self.fail_n == 0 else 1


def _tripwire(rep: Report, label: str, text: str) -> None:
    hits = invisible_hits(text)
    if hits:
        ln, col, cp = hits[0]
        rep.fail(f"{label}: invisible character {cp} at line {ln}:{col} ({len(hits)} total)")


# ---------------------------------------------------------------- modes
def verify_template(root: Path, write: bool) -> int:
    rep = Report()
    base = root / TEMPLATE_SUBDIR
    if not (base / "allostatik").is_dir():
        print(f"error: {base} not found — pass --root <allostatik repo>", file=sys.stderr)
        return 2
    ver = package_version(root)
    regions = template_regions(root)

    if write:
        for r in regions.values():
            if not r.present or r.error:
                continue
            lines = r.text.split("\n")
            begin_re, _, fmt = MARKERS[MARKER_STYLE[r.kind]]
            m = begin_re.match(lines[r.begin_idx])
            rest = m.group("rest") or ""
            lines[r.begin_idx] = fmt.format(kind=r.kind, ver=ver, hash=r.hash, rest=rest)
            r.path.write_text("\n".join(lines), encoding="utf-8")
        regions = template_regions(root)  # re-read what we wrote

    for r in regions.values():
        label = f"{r.name} ({r.path.relative_to(root)})"
        if not r.present:
            rep.fail(f"{label}: file missing")
            continue
        if r.error:
            rep.fail(f"{label}: {r.error}")
            continue
        rep.ok(f"{label}: markers well-formed")
        if r.outside:  # a script, or the lane routine, which is its whole file: BEGIN on line 1, END on the last
            rep.fail(f"{label}: line {r.outside} is outside its markers — {r.outside_why}")
            continue
        if not r.stamped:
            rep.fail(f"{label}: BEGIN marker carries no version/hash stamp")
            continue
        if r.version == ver:
            rep.ok(f"{label}: stamp version v{r.version} == package version")
        else:
            rep.fail(f"{label}: stamp says v{r.version}, package says v{ver} (run --write after bumping)")
        if r.stamp == r.hash:
            rep.ok(f"{label}: body hash {r.hash} == stamp")
        else:
            rep.fail(f"{label}: body hash {r.hash} != stamp {r.stamp} — region edited without restamp (run --write)")

    # invisible-character tripwire: every template file, placed at install or at turn-on, + the fetched docs
    scanned = (sorted(p for p in base.rglob("*") if p.is_file())
               + sorted(p for p in (root / LANES_SUBDIR).rglob("*") if p.is_file())
               + [root / d for d in FETCHED_DOCS if (root / d).is_file()])
    before = rep.fail_n
    for p in scanned:
        _tripwire(rep, str(p.relative_to(root)), p.read_text(encoding="utf-8", errors="replace"))
    if rep.fail_n == before:
        rep.ok(f"no invisible characters in {len(scanned)} template/fetched files")
    return rep.finish()


def verify_project(project: Path, as_json: bool) -> int:
    rep = Report()
    regions, lanes, lanes_fault = project_regions(project)
    rows = blessing_rows(project)
    results = {}
    if lanes == "fault":  # with lanes off nothing is said of them: a project without lanes hears no word about lanes
        rep.fail(f"lane files: {lanes_fault} — neither is read until both are here or both are gone")
    for r in regions.values():
        label = f"{r.name} ({r.path.relative_to(project)})"
        if not r.present:
            if r.name == "part1":
                rep.fail(f"{label}: file missing")
                results[r.name] = "missing"
            elif r.name in COUPLED and _points_at(project, r):  # never state-check, which a project may decline
                rep.fail(f"{label}: Part 1 points at this file, and it is missing")
                results[r.name] = "missing"
            elif r.name in OFFERED:
                rep.ok(f"{label}: file not present (skipped — an install below {OFFERED[r.name]}, or one that declined it; the upgrade offers it)")
                results[r.name] = "absent"
            elif r.name in ROUTINE_REGIONS:
                rep.ok(f"{label}: file not present (skipped — an install below {ROUTINES_SINCE}, whose Part 1 names no routine file; the upgrade places it with part1)")
                results[r.name] = "absent"
            elif r.name in SCRIPTS:
                rep.ok(f"{label}: file not present (skipped — an install below {SCRIPTS[r.name]}; the upgrade places it with part1)")
                results[r.name] = "absent"
            else:
                rep.ok(f"{label}: file not present (skipped)")
                results[r.name] = "absent"
            continue
        if r.malformed:
            rep.fail(f"{label}: {r.error}")
            results[r.name] = "malformed"
            continue
        if r.unmarked and r.name in FENCES:
            rep.ok(f"{label}: no markers — the adopter's own file, not a region (the block was never merged; sidecar allostatik/{r.path.name}.allostatik-block is the copy to merge)")
            results[r.name] = "not-placed"
            continue
        if (r.unmarked or not r.stamped) and r.name in ROUTINE_REGIONS:
            rep.fail(f"{label}: no stamp — not the routine file as shipped; the upgrade routine replaces it, shown first (UPGRADING.md)")
            results[r.name] = "unmarked"
            continue
        if (r.unmarked or not r.stamped) and r.name in LANE_REGIONS:
            rep.fail(f"{label}: no stamp — a lane file placed before the release that stamps it, or not the file as shipped; the upgrade routine replaces it, shown first (UPGRADING.md)")
            results[r.name] = "unmarked"
            continue
        if (r.unmarked or not r.stamped) and r.is_script:
            rep.fail(f"{label}: no stamp — not the script as shipped; the check cannot be trusted until the upgrade routine replaces it or a blessing row names it")
            results[r.name] = "unmarked"
            continue
        if r.unmarked or not r.stamped:
            rep.fail(f"{label}: unmarked/unstamped — pre-0.3.4 install; run the bootstrap upgrade (UPGRADING.md)")
            results[r.name] = "unmarked"
            continue
        if r.outside:
            rep.fail(f"{label}: line {r.outside} is outside its markers — {r.outside_why}")
            results[r.name] = "outside-markers"
            continue
        if r.hash == r.stamp:
            rep.ok(f"{label}: body hashes to its stamp ({r.hash}, v{r.version})")
            results[r.name] = "as-shipped"
        else:
            blessed = [row for row in rows if row["name"] == r.name and r.hash in row["hashes"]]
            if blessed:
                b = blessed[-1]
                rep.ok(f"{label}: customized body {r.hash} blessed by a permission entry (v{b['a']}→v{b['b']}, {b['s']})")
                results[r.name] = "customized-blessed"
            else:
                rep.fail(f"{label}: UNRECORDED FORK — body {r.hash} != stamp {r.stamp} and no blessing row names sha256:{r.hash}")
                results[r.name] = "unrecorded-fork"
        _tripwire(rep, label, r.text or "")
    pf = park_findings(project)
    for p in pf["stale"]:
        rep.fail(f"STALE park from an earlier session — resume deliberately or remove; never continue silently: {p.relative_to(project)}/")
    for p in pf["orphaned"]:
        rep.fail(f"orphaned park (no upgrade in flight, no kept-park row): {p.relative_to(project)}/")
    for p in pf["foreign"]:
        rep.fail(f"file that doesn't belong in a park: {p.relative_to(project)}")
    for p in pf["nested"]:
        rep.fail(f"nested instruction file under knowledge/docs (a surface may load it as authority): {p.relative_to(project)}")
    if not any(pf[k] for k in ("stale", "orphaned", "foreign", "nested")):
        rep.ok("no stale/orphaned park, nothing foreign in a park, no nested instruction file under allostatik/knowledge/docs/")
    if as_json:
        print(json.dumps({"project": str(project), "lanes": lanes, "regions": results, "park_state": pf["state"],
                          **{k: [str(p.relative_to(project)) for p in pf[k]] for k in ("stale", "orphaned", "foreign", "nested")},
                          "failures": rep.failures, "passed": rep.ok_n, "failed": rep.fail_n}, indent=2))
        return 0 if rep.fail_n == 0 else 1
    return rep.finish()


def _vtuple(v: str) -> tuple:
    m = re.match(r"(\d+)\.(\d+)\.(\d+)", v or "")
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


def classify(project: Path, root: Path, as_json: bool) -> int:
    base = root / TEMPLATE_SUBDIR
    if not (base / "allostatik").is_dir():
        print(f"error: {base} not found — pass --root <allostatik repo>", file=sys.stderr)
        return 2
    inst, lanes, lanes_fault = project_regions(project)  # sixteen regions, or eighteen where lanes are on
    up = template_regions(root)
    bad = [n for n in inst if not up[n].present or up[n].error or not up[n].stamped]
    if bad:
        print(f"error: the reference under {root} is not a stamped template ({', '.join(bad)}) — classification needs upstream's stamps", file=sys.stderr)
        return 2
    rows = blessing_rows(project)
    out = {}
    halt = lanes == "fault"  # one of the two lane files without the other: stop and ask, and read neither
    for name in inst:
        u, i = up[name], inst[name]
        entry = {"file": str(REGIONS[name][0]), "upstream_version": u.version, "upstream_hash": u.hash}
        if not i.present:
            entry.update(cls="ABSENT", note="file not present on this project" + (
                " — a file the release adds; step 3 places it with part1" if name in COUPLED else
                " — a file the release adds, or one this project declined; step 4 offers it, unless a skip row says it was declined" if name in OFFERED else ""))
        elif i.malformed:
            entry.update(cls="MALFORMED", note=i.error + " — halt; repair by hand first")
            halt = True
        elif i.unmarked and name in FENCES:
            entry.update(cls="NOT-PLACED", note="the adopter's own file; the block was never merged — offer the sidecar, not an upgrade")
        elif (i.unmarked or not i.stamped) and name in ROUTINE_REGIONS:
            entry.update(cls="UNMARKED", note="a routine file with no stamp is not the one shipped — show it against the reference, replace only with the adopter's say-so, ends stamped")
        elif (i.unmarked or not i.stamped) and name in LANE_REGIONS:
            entry.update(cls="UNMARKED", note="a lane file with no stamp: placed before the release that stamps it, or not the one shipped — show it against the reference, replace only with the adopter's say-so, ends stamped")
        elif i.outside and i.is_whole_file:
            entry.update(cls="UNMARKED", note=f"line {i.outside} is outside its markers, and {'a routine file' if name in ROUTINE_REGIONS else 'the lane routine'} is its whole file, so it is not the one shipped — show it against the reference, replace only with the adopter's say-so, ends stamped")
        elif ((i.unmarked or not i.stamped) and i.is_script) or i.outside:
            entry.update(cls="UNMARKED", note="a script without upstream's stamp is not the one shipped: show it against the reference, replace only with the adopter's say-so, ends stamped")
        elif i.unmarked or not i.stamped:
            entry.update(cls="UNMARKED", note="bootstrap: bounded walk, ends stamped")
        else:
            entry.update(install_version=i.version, install_stamp=i.stamp, install_hash=i.hash)
            if i.body == u.body:
                note = "no-op" if i.stamp == u.stamp and i.version == u.version else "body current; stamp stale — offer a mechanical restamp"
                entry.update(cls="CURRENT", note=note)
            elif _vtuple(i.version) > _vtuple(u.version):
                entry.update(cls="AHEAD", note="install stamp newer than this reference — fetch a newer reference; halt")
                halt = True
            elif i.hash == i.stamp:
                entry.update(cls="PRISTINE-STALE", note="show verbatim diff, gated apply")
            else:
                blessed = [r for r in rows if r["name"] == name and i.hash in r["hashes"]]
                base_v = None
                if blessed:
                    mb = re.search(r"base v(pre-stamp|[\d.]+)", blessed[-1]["line"])
                    base_v = mb.group(1) if mb else blessed[-1]["b"]
                entry.update(cls="CUSTOMIZED", blessed=bool(blessed), base=base_v or i.version,
                             note="never auto-apply; walk a reconciliation; record it"
                             + (" (current body is blessed by a permission entry)" if blessed else " (current body has NO blessing row)"))
        if i.present and i.text and not i.malformed:
            hits = invisible_hits(i.text)
            if hits:
                ln, col, cp = hits[0]
                entry["invisible"] = f"{cp} at line {ln}:{col} ({len(hits)} total) — halt"
                halt = True
        out[name] = entry
    if as_json:
        print(json.dumps({"project": str(project), "reference": str(root), "halt": halt, "lanes": lanes,
                          **({"lanes_fault": lanes_fault} if lanes_fault else {}), "regions": out}, indent=2))
    else:
        print(f"classification of {project} against {root}:")
        for name, e in out.items():
            print(f"  {name:10s} {e['cls']:15s} {e.get('note','')}")
            if "install_hash" in e:
                print(f"  {'':10s} install v{e['install_version']} stamp {e['install_stamp']} body {e['install_hash']} | upstream v{e['upstream_version']} body {e['upstream_hash']}" + (f" | base v{e['base']}" if e.get("cls") == "CUSTOMIZED" else ""))
            if "invisible" in e:
                print(f"  {'':10s} INVISIBLE CHARACTER {e['invisible']}")
        if lanes == "fault":  # with lanes off nothing is printed for them: they are not classified, parked or offered
            print(f"  {'lane files':10s} {'FAULT':15s} {lanes_fault} — halt and ask; neither is classified")
    return 1 if halt else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="template repo root")
    ap.add_argument("--verify", action="store_true", help="verify the template regions (the default; named for discoverability)")
    ap.add_argument("--write", action="store_true", help="restamp the template regions (template mode only)")
    ap.add_argument("--project", type=Path, help="verify an install at PATH (never writes)")
    ap.add_argument("--classify", type=Path, help="classify an install at PATH against the template (never writes)")
    ap.add_argument("--json", action="store_true", help="machine-readable output (--project / --classify)")
    a = ap.parse_args(argv)
    if a.write and (a.project or a.classify):
        ap.error("--write is template-mode only: stamps are copied into installs, never computed there")
    if a.project and a.classify:
        ap.error("pick one of --project / --classify")
    if a.project:
        return verify_project(a.project.resolve(), a.json)
    if a.classify:
        return classify(a.classify.resolve(), a.root.resolve(), a.json)
    return verify_template(a.root.resolve(), a.write)


if __name__ == "__main__":
    sys.exit(main())
