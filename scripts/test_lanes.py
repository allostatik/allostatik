#!/usr/bin/env python3
"""test_lanes.py: what lanes.sh does, step by step, and what the clean start reads of lanes (0.4.0).

lanes.sh is the one script behind lanes: several sessions work one project at once, each in a
lane, a branch lane/NAME with a file allostatik/lanes/NAME.md that only that lane writes. A
project takes the script when it turns lanes on, and from then on every claim, end, release and
end check is its word. These cases hold what each step does and what it refuses, on the copies
that ship: templates/lanes/allostatik/scripts/lanes.sh, and three of the five scripts every project has,
check-entries.sh, state-check.sh and build-index.sh under
templates/project-boilerplate/allostatik/scripts/.

Each case builds a made-up project. A bare repository plays the remote, and each session is a
clone of its own. The user merging a lane's pull request is played by one more clone, `owner`,
which merges the lane's branch into main with --no-ff and pushes. No case waits for another
session to close: a case that had to would be the failure lanes are there to prevent.

What the cases hold, by group:
  the aim             a lane claims and works while another is held; lanes close in any order,
                      each check lists what the others brought and never its own; main ends
                      with every entry once; a child starts from a held lane's pushed work and
                      merges back while its parent is still held
  the end check       refuses a lane behind its parent; one that changed an entry already
                      written, or wrote an old record file, the ledger, another lane's file or
                      an entry named for no sitting of its own; uncommitted work; a rebase or
                      a merge in progress. A pass says its view is the last fetch
  the steps           claim refuses a held lane, a sitting number used or below the next, the
                      holder's own name where its folder is not, a name that reads as a
                      sitting, and a switch that would carry or strand work; next, resume,
                      reopen and release; end refuses a sitting with no log entry and a lane
                      its end check refuses; a squash or rebase merge is repaired by the next
                      claim or reopen
  folders             run in a main checkout, a step makes or uses the sitting's own folder
                      and leaves that checkout on main; a new lane tracks no branch until its
                      own first push
  list                lanes in flight, held or waiting on a merge, an owed line, a question
  the plan.md guard   git's own merge decides: a dropped change is refused however it was
                      dropped, a clean merge passes, and where both sides changed one
                      paragraph the guard asks the user, whose yes is a Plan-approved line
  where it cannot run no sha256 tool, a git without merge-tree --write-tree, a project kept
                      in a folder inside its repository
  a copy that cannot  one made by --single-branch or --depth 1, one that names its branches one
  see every lane      by one, or one whose lanes, or origin's branches, have their history cut
                      short: every step stops, changes nothing, and names the command that mends
                      it; the guard's copy, a copy with no origin, and one whose only cut-short
                      commit neither origin's branches nor a lane reach, once mended, run as before
  workers             a task claimed under a lane blocks the lane's end until it is merged
                      and done; list shows the worker until then
  the clean start     state-check.sh reads a held lane's folder and unpushed branch as work
                      in flight, and an unclaimed or ended one as dirt

Needs git 2.38 or newer, as the end check does (git merge-tree --write-tree); on an older git
it exits 125, which says it could not run here. Python 3.9 or newer, standard library only.

Run: python3 scripts/test_lanes.py
With no argument every case runs in a process of its own, as many at once as the machine has
processors (LANES_JOBS=<n> sets another number; 1 runs them one after another), and one report
is printed at the end. With arguments it is unittest's own runner:
python3 scripts/test_lanes.py HeldLane -v
SH=dash runs the shipped scripts under another shell, as scripts/test-lane-steps.sh does.
"""
import os, re, shutil, stat, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANES_SH = os.path.join(ROOT, "templates", "lanes", "allostatik", "scripts", "lanes.sh")
BOILERPLATE_SCRIPTS = os.path.join(ROOT, "templates", "project-boilerplate", "allostatik", "scripts")
SH = os.environ.get("SH", "sh")
ENV = dict(os.environ,
           GIT_AUTHOR_NAME="lanes-test", GIT_AUTHOR_EMAIL="lanes-test@example.com",
           GIT_COMMITTER_NAME="lanes-test", GIT_COMMITTER_EMAIL="lanes-test@example.com",
           GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
# The made-up projects read no git setting but their own: not the user's (commit signing, an
# editor, hooks), and none handed down by a git command this suite may have been started from.
for _k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT"):
    ENV.pop(_k, None)
PLAN = "allostatik/plan.md"


def run(cwd, args, env=None):
    p = subprocess.run(args, cwd=cwd, env=env or ENV, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


def git(cwd, *args):
    code, out = run(cwd, ["git"] + list(args))
    if code:
        raise AssertionError("git %s failed in %s:\n%s" % (" ".join(args), cwd, out))
    return out


def write(repo, rel, text):
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


class Lanes(unittest.TestCase):
    """A project whose record is one file per entry, with lanes on, pushed to a bare origin; and
    the owner's clone, which plays the user."""

    def setUp(self):
        # The real path: git names a folder by it, and the cases look for folders in what a step prints.
        self.t = os.path.realpath(tempfile.mkdtemp(prefix="test_lanes_"))
        self.origin = os.path.join(self.t, "origin.git")
        git(self.t, "init", "-q", "--bare", "-b", "main", self.origin)
        seed = os.path.join(self.t, "seed")
        git(self.t, "init", "-q", "-b", "main", seed)
        for sub in ("decisions", "observations", "changes", "log", "lanes"):
            write(seed, "allostatik/%s/README.md" % sub, "The %s folder's rules.\n" % sub)
        write(seed, "allostatik/plan.md", "# Plan\n")
        write(seed, ".gitignore", ".claude/worktrees/\n")    # the line a project adds when it turns lanes on
        write(seed, "allostatik/decisions/s1-first.md", "| First | A decision written before any lane. |\n")
        os.makedirs(os.path.join(seed, "allostatik", "scripts"))
        shutil.copy(LANES_SH, os.path.join(seed, "allostatik", "scripts", "lanes.sh"))
        for name in ("check-entries.sh", "state-check.sh", "build-index.sh"):
            shutil.copy(os.path.join(BOILERPLATE_SCRIPTS, name), os.path.join(seed, "allostatik", "scripts", name))
        git(seed, "add", "-A")
        git(seed, "commit", "-q", "-m", "seed")
        git(seed, "remote", "add", "origin", self.origin)
        git(seed, "push", "-q", "origin", "main")
        self.owner = self.clone("owner", own_folder=False)

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    # --- sessions -----------------------------------------------------------

    def clone(self, name, own_folder=True):
        """A session, in a folder of its own, as every session in a project with lanes works: a
        linked worktree on main, beside its clone's main checkout, which is parked on a detached
        HEAD so that main is free. With own_folder=False it is a main checkout, as the owner's is."""
        d = os.path.join(self.t, name)
        if not own_folder:
            git(self.t, "clone", "-q", self.origin, d)
            return d
        home = d + ".home"
        git(self.t, "clone", "-q", self.origin, home)
        git(home, "checkout", "-q", "--detach")
        git(home, "worktree", "add", "-q", d, "main")
        return d

    def lanes(self, cwd, *args):
        """Run lanes.sh as a session would, after the fetch its open runs."""
        self.assertTrue(os.path.exists(os.path.join(cwd, "allostatik/scripts/lanes.sh")),
                        "allostatik/scripts/lanes.sh is missing")
        git(cwd, "fetch", "-q", "origin")
        return run(cwd, [SH, "allostatik/scripts/lanes.sh"] + list(args))

    def state(self, cwd):
        """The clean start, as every open runs it."""
        return run(cwd, [SH, "allostatik/scripts/state-check.sh"])

    def ok(self, result):
        code, out = result
        self.assertEqual(code, 0, out)
        return out

    def refused(self, result, *names):
        code, out = result
        self.assertNotEqual(code, 0, "expected a refusal:\n" + out)
        for n in names:
            self.assertIn(n, out)
        return out

    def entry(self, cwd, sitting, slug):
        rel = "allostatik/decisions/%s-%s.md" % (sitting, slug)
        write(cwd, rel, "| %s | Written by %s. |\n" % (slug, sitting))
        git(cwd, "add", rel)
        git(cwd, "commit", "-q", "-m", rel)
        return rel

    def commit_file(self, cwd, rel, text):
        write(cwd, rel, text)
        git(cwd, "add", rel)
        git(cwd, "commit", "-q", "-m", rel)

    def push(self, cwd, lane):
        git(cwd, "push", "-q", "-u", "origin", "lane/" + lane)

    def pull_parent(self, cwd, branch="main"):
        git(cwd, "fetch", "-q", "origin")
        git(cwd, "merge", "-q", "--no-edit", "origin/" + branch)

    def merge_pr(self, lane):
        """The user merges the lane's pull request into main, with a merge commit."""
        c = self.owner
        git(c, "fetch", "-q", "origin")
        git(c, "checkout", "-q", "main")
        git(c, "merge", "-q", "--ff-only", "origin/main")
        git(c, "merge", "-q", "--no-ff", "-m", "Merge lane/" + lane, "origin/lane/" + lane)
        git(c, "push", "-q", "origin", "main")

    def squash_pr(self, lane, how="squash"):
        """The user merges it by squash, or by rebase: main gets the lane's work without its commits."""
        c = self.owner
        git(c, "fetch", "-q", "origin")
        git(c, "checkout", "-q", "main")
        git(c, "merge", "-q", "--ff-only", "origin/main")
        if how == "squash":
            git(c, "merge", "-q", "--squash", "origin/lane/" + lane)
            git(c, "commit", "-q", "-m", "lane/%s, squashed" % lane)
        else:                       # each commit replayed onto main under a new id, as a host's rebase merge does
            env = dict(ENV, GIT_COMMITTER_NAME="the-host")
            for args in (["checkout", "-q", "-B", "replay", "origin/lane/" + lane],
                         ["rebase", "-q", "--no-ff", "origin/main"]):
                code, out = run(c, ["git"] + args, env=env)
                self.assertEqual(code, 0, out)
            git(c, "checkout", "-q", "main")
            git(c, "merge", "-q", "--ff-only", "replay")
            git(c, "branch", "-q", "-D", "replay")
        self.assertNotEqual(run(c, ["git", "merge-base", "--is-ancestor", "origin/lane/" + lane, "HEAD"])[0], 0,
                            "the lane's commits reached main: this is no squash or rebase merge")
        git(c, "push", "-q", "origin", "main")

    def approve(self, cwd, out, words="yes"):
        """The user's yes to each clash a refusal names, recorded as the refusal says to."""
        keys = sorted(set(re.findall(r"Plan-approved: ([0-9a-f]{12})", out)))
        self.assertTrue(keys, "the refusal names nothing to approve:\n" + out)
        args = ["commit", "-q", "--allow-empty", "-m", "plan.md: the user approves"]
        for k in keys:
            args += ["-m", 'Plan-approved: %s Owner: "%s"' % (k, words)]
        git(cwd, *args)

    def opened(self, cwd):
        """The everyday session's open: it claims the session lane, as every lane claims itself."""
        self.ok(self.lanes(cwd, "claim", "session", "s9"))
        self.push(cwd, "session")
        return cwd

    def end(self, cwd, lane, sitting):
        """A sitting ends as its close does: its log entry is committed first, since end refuses
        a sitting without one."""
        rel = "allostatik/log/%s-outcomes.md" % sitting
        if not os.path.exists(os.path.join(cwd, rel)):
            self.commit_file(cwd, rel, "Session %s outcomes: what happened.\n" % sitting)
        return self.lanes(cwd, "end", lane, sitting)

    def claimed(self, name, lane, sitting):
        d = self.clone(name)
        self.ok(self.lanes(d, "claim", lane, sitting))
        self.push(d, lane)
        return d

    def folder(self, sitting):
        """The folder a step run in the owner's main checkout makes for a sitting."""
        return os.path.join(self.owner, ".claude", "worktrees", sitting)

    def lane_file(self, cwd, lane):
        with open(os.path.join(cwd, "allostatik", "lanes", lane + ".md")) as f:
            return f.read()


# --- the aim: no session waits on another's close ----------------------------------------------------

class NothingWaits(Lanes):
    def test_b_works_while_a_is_held(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "mid-work")                 # A is mid-work and has not closed
        b = self.claimed("b", "beta", "beta-1")              # B claims anyway: nothing asked it to wait
        self.entry(b, "beta-1", "own-work")
        out = self.ok(self.lanes(b, "list"))
        self.assertIn("alpha", out)
        self.assertIn("alpha-1", out)                        # B can see who holds alpha


class ThreeLanes(Lanes):
    def three_lanes(self):
        s = {}
        for n in ("alpha", "beta", "gamma"):                 # opened in this order
            s[n] = self.claimed(n, n, n + "-1")
        for n in ("alpha", "beta", "gamma"):
            self.entry(s[n], n + "-1", "lesson")
        checks = {}
        for n in ("gamma", "alpha", "beta"):                 # closed in another order
            self.pull_parent(s[n])                           # the lane close's order: pull, check, end, push
            checks[n] = self.ok(self.lanes(s[n], "check", n))
            self.ok(self.end(s[n], n, n + "-1"))             # end runs the check itself, and refuses
            self.push(s[n], n)                               # a lane behind its parent
            self.merge_pr(n)                                 # the others are still open meanwhile
        return checks


class ClosesInAnyOrder(ThreeLanes):
    def test_each_check_lists_what_the_others_brought(self):
        checks = self.three_lanes()
        self.assertNotIn("-1-lesson", checks["gamma"])       # first to close: nothing arrived
        self.assertIn("gamma-1-lesson", checks["alpha"])
        self.assertNotIn("alpha-1-lesson", checks["alpha"])  # never its own
        self.assertIn("gamma-1-lesson", checks["beta"])
        self.assertIn("alpha-1-lesson", checks["beta"])
        self.assertNotIn("beta-1-lesson", checks["beta"])


class EveryEntryOnce(ThreeLanes):
    def test_main_holds_each_entry_once(self):
        self.three_lanes()
        git(self.owner, "fetch", "-q", "origin")
        files = git(self.owner, "ls-tree", "-r", "--name-only", "origin/main",
                    "--", "allostatik/decisions").split()
        entries = sorted(os.path.basename(f) for f in files if not f.endswith("README.md"))
        self.assertEqual(entries, ["alpha-1-lesson.md", "beta-1-lesson.md",
                                   "gamma-1-lesson.md", "s1-first.md"])
        for n in ("alpha", "beta", "gamma"):                 # every lane's file says its sitting ended
            text = git(self.owner, "show", "origin/main:allostatik/lanes/%s.md" % n)
            self.assertRegex(text, r"(?m)^ended %s-1\b" % n)


class ChildOfAHeldLane(Lanes):
    def test_child_merges_while_parent_is_held(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "pushed-work")
        self.push(a, "alpha")
        d = self.clone("d")
        self.refused(self.lanes(d, "claim", "alpha", "alpha-2"), "alpha-1")
        self.ok(self.lanes(d, "child", "alpha", "alpha-docs", "alpha-docs-1"))
        self.assertTrue(os.path.exists(os.path.join(d, "allostatik/decisions/alpha-1-pushed-work.md")),
                        "a child starts from its parent's pushed work")
        lane_file = open(os.path.join(d, "allostatik/lanes/alpha-docs.md")).read()
        self.assertRegex(lane_file, r"(?m)^parent: alpha$")
        self.entry(d, "alpha-docs-1", "child-note")
        self.ok(self.end(d, "alpha-docs", "alpha-docs-1"))
        self.ok(self.lanes(d, "merge", "alpha-docs"))        # alpha is still held: no ended line
        git(d, "push", "-q", "origin", "lane/alpha")
        files = git(d, "ls-tree", "-r", "--name-only", "origin/lane/alpha")
        self.assertIn("allostatik/decisions/alpha-docs-1-child-note.md", files)
        git(a, "fetch", "-q", "origin")                      # the parent's session picks the child up
        git(a, "merge", "-q", "--no-edit", "origin/lane/alpha")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.pull_parent(a)
        out = self.ok(self.lanes(a, "check", "alpha"))
        self.assertIn("alpha-docs-1-child-note", out)        # it arrived from the child


# --- what the end check refuses ----------------------------------------------------------------------

class ChangedAnEntry(Lanes):
    def test_refused(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, "allostatik/decisions/s1-first.md", "| First | Rewritten. |\n")
        self.refused(self.lanes(a, "check", "alpha"), "s1-first.md")


class WroteTheLedger(Lanes):
    def test_refused(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, "allostatik/session-ledger.md", "OPENED s2 2026-12-03\n")
        self.refused(self.lanes(a, "check", "alpha"), "session-ledger.md")


class BehindItsParent(Lanes):
    def test_refused_until_it_pulls(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "work")
        self.entry(self.owner, "s2", "standing-lane-work")   # main moves on
        git(self.owner, "push", "-q", "origin", "main")
        self.refused(self.lanes(a, "check", "alpha"), "main")
        self.pull_parent(a)
        self.ok(self.lanes(a, "check", "alpha"))


class WroteOutsideItsOwnFiles(Lanes):
    def test_refused(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, "allostatik/lanes/beta.md", "name: beta\nparent: main\nclaimed beta-1\n")
        self.refused(self.lanes(a, "check", "alpha"), "lanes/beta.md")


class AnOldRecordFile(Lanes):
    def test_refused(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, "allostatik/decisions.md", "| A row | Appended to the old file. |\n")
        self.refused(self.lanes(a, "check", "alpha"), "both shapes", "allostatik/decisions.md")


class CheckAndListSayWhatTheySee(Lanes):
    def test_check_refuses_uncommitted_work(self):
        a = self.claimed("a", "alpha", "alpha-1")
        write(a, "allostatik/session-ledger.md", "OPENED s9\n")
        self.refused(self.lanes(a, "check", "alpha"), "uncommitted")

    def test_check_names_a_rebase_in_progress(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, PLAN, "# Plan\n\nthe lane's line\n")
        self.commit_file(self.owner, PLAN, "# Plan\n\nmain's line\n")
        git(self.owner, "push", "-q", "origin", "main")
        git(a, "fetch", "-q", "origin")
        run(a, ["git", "rebase", "origin/main"])
        self.refused(self.lanes(a, "check", "alpha"), "rebase")

    def test_check_says_last_fetch_and_lists_lanes_in_flight(self):
        a = self.claimed("a", "alpha", "alpha-1")
        out = self.ok(self.lanes(a, "check", "alpha"))
        self.assertIn("last fetch", out)
        self.assertIn("lanes in flight", out)

    def test_non_ascii_entry_of_another_sitting_refused(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "gamma-1", "café")
        self.refused(self.lanes(a, "check", "alpha"), "gamma-1")

    def test_lane_cannot_adopt_another_lanes_file(self):
        self.commit_file(self.owner, "allostatik/lanes/gamma.md", "name: gamma\nparent: main\n\nended gamma-1 2026-12-01 10:00\n")
        git(self.owner, "push", "-q", "origin", "main")
        b = self.claimed("b", "beta", "beta-1")
        self.commit_file(b, "allostatik/lanes/gamma.md", "name: gamma\nparent: beta\n\nended gamma-1 2026-12-01 10:00\n")
        self.refused(self.lanes(b, "check", "beta"), "gamma.md")

    def test_names_refused(self):
        c = self.owner
        for n in ("s12a", "0x", "d0c", "session"):
            self.refused(self.lanes(c, "claim", n, n + "-1"))

    def test_indented_question_listed(self):
        a = self.claimed("a", "alpha", "alpha-1")
        with open(os.path.join(a, "allostatik/lanes/alpha.md"), "a") as f:
            f.write("- Question for the user: keep both? Default: yes.\n")
        git(a, "commit", "-qam", "question")
        self.push(a, "alpha")
        self.assertIn("Question for the user: keep both?", self.ok(self.lanes(self.clone("c"), "list")))

    def test_end_does_not_send_the_session_to_check_after(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.assertNotIn("then lanes.sh check", self.ok(self.end(a, "alpha", "alpha-1")))

    def test_a_pushed_bad_merge_is_repaired_by_restoring_the_change(self):
        L = GuardCannotBeWalkedAround
        self.commit_file(self.owner, PLAN, L.H + L.BASE)
        git(self.owner, "push", "-q", "origin", "main")
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.claimed("b", "beta", "beta-1")
        self.commit_file(a, PLAN, L.H + L.A)
        self.push(a, "alpha")
        self.merge_pr("alpha")
        self.commit_file(b, PLAN, L.H + L.B)
        git(b, "fetch", "-q", "origin")
        run(b, ["git", "merge", "--no-edit", "origin/main"])
        write(b, PLAN, L.H + L.B); git(b, "add", "-A"); git(b, "commit", "-q", "--no-edit")
        self.push(b, "beta")                                      # the bad merge reached the remote
        self.refused(self.lanes(b, "check", "beta"), "Unit B")
        self.commit_file(b, PLAN, L.H + "Lanes: in Unit B. Then: security.\n")   # both changes, restored
        self.approve(b, self.refused(self.lanes(b, "check", "beta"), "the user"))   # one paragraph, both sides
        self.ok(self.lanes(b, "check", "beta"))


class ClaimCarriesItsCommit(Lanes):
    """The claimed line ends with the parent's commit the sitting began from, and the check reads it."""

    def test_the_claimed_line_names_the_parents_commit(self):
        s = self.clone("s")
        git(s, "fetch", "-q", "origin")
        at = git(s, "rev-parse", "--short", "origin/main").strip()
        self.ok(self.lanes(s, "claim", "session", "s9"))
        line = [l for l in open(os.path.join(s, "allostatik/lanes/session.md")) if l.startswith("claimed s9 ")][0]
        self.assertEqual(line.split()[4], at)

    def test_a_sitting_cannot_rewrite_an_earlier_sittings_unmerged_entry(self):
        s = self.opened(self.clone("s"))
        self.entry(s, "s9", "x")
        self.ok(self.end(s, "session", "s9"))
        self.push(s, "session")
        t = self.clone("t")
        self.ok(self.lanes(t, "claim", "session", "s10"))
        self.commit_file(t, "allostatik/decisions/s9-x.md", "| x | Rewritten by s10. |\n")
        self.refused(self.lanes(t, "check", "session"), "s9-x.md")

    def test_an_unpushed_claim_that_rebases_away_a_lanes_change_is_refused(self):
        self.commit_file(self.owner, PLAN, "# Plan\n\nLanes: in flight. Load: parked.\n")
        git(self.owner, "push", "-q", "origin", "main")
        s = self.clone("s")
        self.ok(self.lanes(s, "claim", "session", "s9"))                     # not pushed
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, PLAN, "# Plan\n\nLanes: in Unit B. Load: parked.\n")
        self.push(a, "alpha")
        self.merge_pr("alpha")
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight. Load: queued.\n")
        git(s, "fetch", "-q", "origin")
        git(s, "rebase", "-q", "-X", "theirs", "origin/main")
        self.refused(self.lanes(s, "check", "session"), "Unit B")


# --- claim, next, resume, reopen, end, release -------------------------------------------------------

class HeldLane(Lanes):
    def test_claim_refused(self):
        self.claimed("a", "alpha", "alpha-1")
        b = self.clone("b")
        self.refused(self.lanes(b, "claim", "alpha", "alpha-2"), "alpha-1")


class ASwitchLeavesNothingBehind(Lanes):
    def test_uncommitted_refused(self):
        b = self.clone("b")
        write(b, PLAN, "# Plan\n\nNot committed.\n")
        self.refused(self.lanes(b, "claim", "alpha", "alpha-1"), PLAN)
        self.assertEqual(git(b, "branch", "--show-current").strip(), "main")

    def test_unpushed_refused(self):
        b = self.clone("b")
        write(b, PLAN, "# Plan\n\nCommitted, never pushed.\n")
        git(b, "add", PLAN)
        git(b, "commit", "-q", "-m", "work never pushed")
        self.refused(self.lanes(b, "claim", "alpha", "alpha-1"), "work never pushed")
        self.assertEqual(git(b, "branch", "--show-current").strip(), "main")

    def test_child_refused(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.push(a, "alpha")
        d = self.clone("d")
        write(d, PLAN, "# Plan\n\nNot committed.\n")
        self.refused(self.lanes(d, "child", "alpha", "alpha-docs", "alpha-docs-1"), PLAN)
        self.assertEqual(git(d, "branch", "--show-current").strip(), "main")

    def test_release_refused(self):
        self.claimed("a", "alpha", "alpha-1")
        b = self.clone("b")
        write(b, PLAN, "# Plan\n\nCommitted, never pushed.\n")
        git(b, "add", PLAN)
        git(b, "commit", "-q", "-m", "work never pushed")
        self.refused(self.lanes(b, "release", "alpha", "owner", "session died"), "work never pushed")
        self.assertEqual(git(b, "branch", "--show-current").strip(), "main")

    def test_merge_refused(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.push(a, "alpha")
        d = self.clone("d")
        self.ok(self.lanes(d, "child", "alpha", "alpha-docs", "alpha-docs-1"))
        self.entry(d, "alpha-docs-1", "child-note")
        self.ok(self.end(d, "alpha-docs", "alpha-docs-1"))
        write(d, "scratch.txt", "not committed\n")
        self.refused(self.lanes(d, "merge", "alpha-docs"), "scratch.txt")
        self.assertEqual(git(d, "branch", "--show-current").strip(), "lane/alpha-docs")


class NoLaneNamedLikeAnEntry(Lanes):
    def test_claim_refused(self):
        b = self.clone("b")
        for name in ("s200", "d12", "200", "s12-docs", "alpha-1-docs"):
            self.refused(self.lanes(b, "claim", name, name + "-1"), "reads as a sitting or an entry's handle")
        self.refused(self.lanes(b, "claim", "main", "main-1"), "main")
        self.assertEqual(git(b, "branch", "--show-current").strip(), "main")

    def test_child_refused(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.push(a, "alpha")
        d = self.clone("d")
        self.refused(self.lanes(d, "child", "alpha", "s7", "s7-1"), "reads as a sitting or an entry's handle")


class Release(Lanes):
    def test_release_frees_a_held_lane(self):
        self.claimed("a", "alpha", "alpha-1")                # this session then dies
        b = self.clone("b")
        self.ok(self.lanes(b, "release", "alpha", "owner", "session died"))
        self.ok(self.lanes(b, "claim", "alpha", "alpha-2"))
        text = open(os.path.join(b, "allostatik/lanes/alpha.md")).read()
        self.assertIn("released alpha-1 by owner: session died", text)
        self.assertRegex(text, r"(?m)^claimed alpha-2\b")


class ClaimsReadOneWay(Lanes):
    def test_lane_merged_before_its_end_can_be_released_and_claimed(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "early")
        self.push(a, "alpha")
        self.merge_pr("alpha")                                   # merged while alpha-1 still holds it
        b = self.clone("b")
        self.ok(self.lanes(b, "release", "alpha", "owner", "died"))
        git(b, "push", "-q", "origin", "lane/alpha")
        git(b, "checkout", "-q", "main")
        self.ok(self.lanes(b, "claim", "alpha", "alpha-2"))

    def test_release_in_a_worktree_names_worktree_remove(self):
        c = self.owner
        wt = os.path.join(self.t, "wt")
        git(c, "worktree", "add", "-q", "--detach", wt, "origin/main")
        self.ok(self.lanes(wt, "claim", "alpha", "alpha-1"))
        self.push(wt, "alpha")
        self.refused(self.lanes(c, "release", "alpha", "owner", "died"), "git worktree remove")

    def test_resume_continues_a_held_sitting(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "first")
        self.push(a, "alpha")
        b = self.clone("b")
        self.assertIn("resume", self.lanes(b, "claim", "alpha", "alpha-1")[1])
        git(b, "checkout", "-q", "main")
        self.ok(self.lanes(b, "resume", "alpha", "alpha-1.1"))
        with open(os.path.join(b, "allostatik/lanes/alpha.md")) as f:
            self.assertTrue(f.read().rstrip().splitlines()[-1].startswith("resumed alpha-1.1 "))
        self.refused(self.lanes(b, "resume", "alpha", "alpha-1.1"), "alpha-1.2")
        self.entry(b, "alpha-1", "second")
        self.ok(self.end(b, "alpha", "alpha-1"))
        self.pull_parent(b)
        self.ok(self.lanes(b, "check", "alpha"))

    def test_resume_refused_for_another_sitting_or_a_free_lane(self):
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.clone("b")
        self.refused(self.lanes(b, "resume", "alpha", "alpha-2.1"), "alpha-1")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.push(a, "alpha")
        self.refused(self.lanes(b, "resume", "alpha", "alpha-1.1"), "not held")

    def test_a_sitting_number_is_never_used_twice(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.refused(self.lanes(a, "claim", "alpha", "alpha-1"), "alpha-2")


class SittingNumbersGoUp(Lanes):
    def test_claim_refuses_a_number_below_the_next(self):
        self.commit_file(self.owner, "allostatik/session-ledger.md", "OPENED s42 2026-12-04 abc1234\nCLOSED s42\n")
        git(self.owner, "push", "-q", "origin", "main")
        s = self.clone("s")
        self.refused(self.lanes(s, "claim", "session", "s42"), "s43")
        self.refused(self.lanes(s, "claim", "session", "s5"), "s43")
        self.ok(self.lanes(s, "claim", "session", "s43"))


class TheSessionLane(Lanes):
    def test_the_session_lane_is_a_lane_with_s_sittings(self):
        s = self.clone("s")
        self.ok(self.lanes(s, "claim", "session", "s9"))
        self.assertEqual(git(s, "symbolic-ref", "--short", "HEAD").strip(), "lane/session")
        text = open(os.path.join(s, "allostatik/lanes/session.md")).read()
        self.assertRegex(text, r"(?m)^parent: main$")
        self.assertRegex(text, r"(?m)^claimed s9 ")
        c = self.clone("c")
        self.refused(self.lanes(c, "claim", "session", "session-1"))      # its sittings are s<N>
        self.refused(self.lanes(c, "claim", "alpha", "s9"))               # and only its sittings are
        self.ok(self.lanes(c, "claim", "alpha", "alpha-1"))
        self.push(c, "alpha")
        d = self.clone("d")
        self.refused(self.lanes(d, "child", "alpha", "session", "s5"), "session lane")

    def test_check_session_is_its_lane_check_and_is_refused_on_main(self):
        s = self.opened(self.clone("s"))
        self.entry(s, "s9", "own")
        out = self.ok(self.lanes(s, "check", "session"))
        self.assertIn("check session: passed", out)
        # On main it is refused, naming the lane's branch: no session works on main, so nothing is checked there.
        self.refused(self.lanes(self.owner, "check", "session"), "lane/session")

    def test_no_lane_writes_the_ledger_the_session_lane_included(self):
        s = self.opened(self.clone("s"))
        self.commit_file(s, "allostatik/session-ledger.md", "OPENED s9 2026-12-04\n")
        self.refused(self.lanes(s, "check", "session"), "session-ledger.md")

    def test_a_second_session_finds_it_held_and_is_told_both_ways_out(self):
        self.opened(self.clone("s"))
        t = self.clone("t")
        self.refused(self.lanes(t, "claim", "session", "s10"), "s9", "child", "of its own")

    def test_claim_in_a_main_checkout_makes_the_sessions_own_folder(self):
        c = self.owner
        before = git(c, "rev-parse", "HEAD")
        out = self.ok(self.lanes(c, "claim", "session", "s9"))
        wt = os.path.join(c, ".claude", "worktrees", "s9")
        self.assertIn(wt, out)
        self.assertEqual(git(wt, "symbolic-ref", "--short", "HEAD").strip(), "lane/session")
        self.assertRegex(open(os.path.join(wt, "allostatik/lanes/session.md")).read(), r"(?m)^claimed s9 ")
        self.assertEqual(git(c, "symbolic-ref", "--short", "HEAD").strip(), "main")   # the main checkout stays
        self.assertEqual(git(c, "rev-parse", "HEAD"), before)
        self.assertEqual(git(c, "status", "--porcelain"), "")
        self.push(wt, "session")
        code, state = self.state(c)
        self.assertEqual(code, 0, state)                                  # the folder is a lane in flight
        self.ok(self.end(wt, "session", "s9"))
        self.ok(self.lanes(wt, "claim", "alpha", "alpha-1"))             # in a folder of its own: in place
        self.assertEqual(git(wt, "symbolic-ref", "--short", "HEAD").strip(), "lane/alpha")
        self.assertFalse(os.path.exists(os.path.join(c, ".claude", "worktrees", "alpha-1")))

    def test_claim_refuses_where_the_folder_would_not_be_ignored(self):
        git(self.owner, "rm", "-q", ".gitignore"); git(self.owner, "commit", "-qm", "no ignore")
        self.refused(self.lanes(self.owner, "claim", "session", "s9"), ".gitignore")
        self.assertEqual(git(self.owner, "symbolic-ref", "--short", "HEAD").strip(), "main")
        self.assertFalse(os.path.exists(os.path.join(self.owner, ".claude", "worktrees", "s9")))

    def test_next_prints_the_next_sitting(self):
        self.commit_file(self.owner, "allostatik/session-ledger.md", "OPENED s41 2026-12-03 abc1234\nCLOSED s41\n")
        git(self.owner, "push", "-q", "origin", "main")
        s = self.clone("s")
        self.assertEqual(self.ok(self.lanes(s, "next", "session")).strip(), "s42")   # past the frozen ledger
        self.ok(self.lanes(s, "claim", "session", "s42"))
        self.ok(self.end(s, "session", "s42"))
        self.push(s, "session")
        t = self.clone("t")
        self.assertEqual(self.ok(self.lanes(t, "next", "session")).strip(), "s43")
        self.assertEqual(self.ok(self.lanes(t, "next", "alpha")).strip(), "alpha-1")
        self.ok(self.lanes(t, "claim", "session", "s43"))
        self.push(t, "session")
        self.refused(self.lanes(self.clone("u"), "next", "session"), "held by s43")

    def test_next_counts_an_opened_line_with_no_close(self):
        self.commit_file(self.owner, "allostatik/session-ledger.md", "CLOSED s41\nOPENED s42 2026-12-04 abc1234\n")
        git(self.owner, "push", "-q", "origin", "main")
        self.assertEqual(self.ok(self.lanes(self.clone("s"), "next", "session")).strip(), "s43")

    def test_reopen_holds_an_ended_sitting_again(self):
        s = self.opened(self.clone("s"))
        self.ok(self.end(s, "session", "s9"))
        self.refused(self.lanes(s, "claim", "session", "s9"), "s10")      # a sitting number is used once
        self.ok(self.lanes(s, "reopen", "session", "s9"))
        text = open(os.path.join(s, "allostatik/lanes/session.md")).read()
        self.assertRegex(text, r"(?m)^claimed s9 .* reopened$")
        self.push(s, "session")
        self.refused(self.lanes(self.clone("t"), "claim", "session", "s10"), "s9")   # held again
        self.ok(self.end(s, "session", "s9"))
        self.refused(self.lanes(s, "reopen", "session", "s8"), "s9")      # only the sitting that ended last

    def test_reopen_in_a_main_checkout_after_the_folder_was_removed(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "session", "s9"))
        wt = os.path.join(c, ".claude", "worktrees", "s9")
        self.ok(self.end(wt, "session", "s9"))
        self.push(wt, "session")
        git(c, "worktree", "remove", wt)                                  # the close's last step
        self.ok(self.lanes(c, "reopen", "session", "s9"))                 # the commonest reopen: after the handoff
        self.assertEqual(git(c, "symbolic-ref", "--short", "HEAD").strip(), "main")
        self.assertRegex(open(os.path.join(wt, "allostatik/lanes/session.md")).read(), r"(?m)^claimed s9 .* reopened$")


class MoreOfTheSteps(Lanes):
    def branch(self, cwd):
        return run(cwd, ["git", "symbolic-ref", "-q", "--short", "HEAD"])[1].strip()

    def test_a_claim_under_the_holders_own_name_from_another_clone_is_refused(self):
        self.claimed("a", "alpha", "alpha-1")
        b = self.clone("b")
        before = self.branch(b)
        self.refused(self.lanes(b, "claim", "alpha", "alpha-1"), "alpha-1", "resume")
        self.assertEqual(self.branch(b), before, "the refused claim moved the session's branch")

    def test_the_same_from_another_main_checkout_makes_no_folder(self):
        self.claimed("a", "alpha", "alpha-1")
        self.refused(self.lanes(self.owner, "claim", "alpha", "alpha-1"), "alpha-1", "resume")
        self.assertFalse(os.path.exists(self.folder("alpha-1")), "the refused claim made a folder")

    def test_in_the_holders_own_main_checkout_the_claim_is_refused_and_says_both(self):
        self.ok(self.lanes(self.owner, "claim", "alpha", "alpha-1"))
        out = self.refused(self.lanes(self.owner, "claim", "alpha", "alpha-1"), "work there", "another session")
        self.assertEqual(self.lane_file(self.folder("alpha-1"), "alpha").count("claimed alpha-1 "), 1)

    def test_resume_from_the_main_checkout_writes_in_the_sittings_folder(self):
        self.ok(self.lanes(self.owner, "claim", "alpha", "alpha-1"))
        wt = self.folder("alpha-1")
        self.push(wt, "alpha")
        out = self.ok(self.lanes(self.owner, "resume", "alpha", "alpha-1.1"))
        self.assertIn(os.path.join(".claude", "worktrees", "alpha-1"), out)
        self.assertIn("resumed alpha-1.1 ", self.lane_file(wt, "alpha"))
        self.assertEqual(self.branch(self.owner), "main", "the main checkout left main")

    def test_claim_and_resume_name_no_worktree_tool(self):
        out = self.ok(self.lanes(self.owner, "claim", "alpha", "alpha-1"))
        self.push(self.folder("alpha-1"), "alpha")
        out += self.lanes(self.owner, "resume", "alpha", "alpha-1.1")[1]
        out += self.lanes(self.owner, "claim", "alpha", "alpha-1")[1]
        for word in ("EnterWorktree", "worktree tool", "move in", "move there"):
            self.assertNotIn(word, out)
        self.assertIn("by path", out)

    def test_list_says_an_ended_unmerged_lane_waits_on_its_merge(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "done")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.assertNotIn("OWED", self.lane_file(a, "alpha"))      # end writes no owed line
        self.push(a, "alpha")
        self.claimed("c", "beta", "beta-1")
        out = self.ok(self.lanes(self.clone("b"), "list"))
        line = {l.split(":")[0]: l for l in out.splitlines() if l[:1].isalpha()}
        self.assertIn("waits on its merge", line["alpha"])
        self.assertNotIn("waits on its merge", line["beta"])
        self.merge_pr("alpha")
        self.assertNotIn("alpha:", self.ok(self.lanes(self.clone("d"), "list")))

    def test_the_next_claim_names_the_ended_sittings_folder_to_remove(self):
        self.ok(self.lanes(self.owner, "claim", "alpha", "alpha-1"))
        wt = self.folder("alpha-1")
        self.entry(wt, "alpha-1", "done")
        self.ok(self.end(wt, "alpha", "alpha-1"))
        self.push(wt, "alpha")
        self.merge_pr("alpha")
        self.assertEqual(self.ok(self.lanes(self.owner, "next", "alpha")).strip(), "alpha-2")
        out = self.refused(self.lanes(self.owner, "claim", "alpha", "alpha-2"),
                           "git worktree remove", os.path.join(".claude", "worktrees", "alpha-1"))
        self.assertNotIn("fatal:", out)
        self.assertFalse(os.path.exists(self.folder("alpha-2")))

    def test_check_names_a_changed_entry_under_one_written_once_line(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, "allostatik/decisions/s1-first.md", "| First | Rewritten. |\n")
        out = self.refused(self.lanes(a, "check", "alpha"), "s1-first.md")
        heads = [l for l in out.splitlines() if l.startswith("written once:")]
        self.assertEqual(len(heads), 1, out)

    def test_check_passes_a_word_taken_out_of_an_entry_and_names_the_entry(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, "allostatik/decisions/s1-first.md", "| First | A [removed] written before any lane. |\n")
        self.refused(self.lanes(a, "check", "alpha"), "changed: allostatik/decisions/s1-first.md")
        self.redacted(a, "alpha-1", "allostatik/decisions/s1-first.md")
        self.assertIn("taken out of: allostatik/decisions/s1-first.md", self.ok(self.lanes(a, "check", "alpha")))

    def test_a_password_in_a_title_comes_out_on_the_users_yes_and_the_lane_ends(self):
        # Every session reads a title, so the check asks before one changes. A lane whose check never passed could not
        # end, and the project that took the password out would be the one stopped.
        first = "allostatik/decisions/s1-first.md"
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.claimed("b", "beta", "beta-1")
        self.commit_file(a, first, "| [removed] | A decision written before any lane. |\n")
        self.redacted(a, "alpha-1", first)
        out = self.refused(self.end(a, "alpha", "alpha-1"), "changed: " + first, 'The line would read: "s1-first · [removed]"')
        line = re.search(r'approved: ([0-9a-f]{12}) <name>: "<their words>"', out)
        self.assertTrue(line, out)
        self.redacted(a, "alpha-1", first, line.group(0))        # the line as it was shown is no one's yes
        self.refused(self.lanes(a, "check", "alpha"), "changed: " + first)
        self.redacted(a, "alpha-1", first, 'approved: %s Owner: "yes, take it out"' % line.group(1))
        out = self.ok(self.lanes(a, "check", "alpha"))
        self.assertIn('approved by Owner: "yes, take it out"', out)   # what is put down as theirs is shown to them
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.push(a, "alpha")
        self.merge_pr("alpha")
        code, index = run(self.owner, [SH, "allostatik/scripts/build-index.sh"])
        self.assertIn("s1-first · [removed]\n", index)
        self.pull_parent(b)                                      # a lane that was open meanwhile takes it in, and ends too
        self.ok(self.end(b, "beta", "beta-1"))
        self.push(b, "beta")
        self.merge_pr("beta")
        c = self.claimed("c", "alpha", "alpha-2")                # the yes was to that line: the next change to it asks again
        self.commit_file(c, first, "| [removed] | A [removed] written before any lane. |\n")
        self.refused(self.lanes(c, "check", "alpha"), "changed: " + first)

    def redacted(self, cwd, sitting, entry, more=""):
        """A change file that says a word came out of ENTRY, named by its path."""
        self.commit_file(cwd, "allostatik/changes/%s-redacted.md" % sitting,
                         "entry: %s\nwhat: redacted\ndate: 2026-12-06\nsitting: %s\ndetail: a password\n%s\n" % (entry, sitting, more))


class EndListAndASquashMerge(Lanes):
    def test_list_shows_an_owed_merge_until_the_next_claim(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.ok(self.end(a, "alpha", "alpha-1"))
        with open(os.path.join(a, "allostatik/lanes/alpha.md"), "a") as f:
            f.write("MERGE-OWED alpha-1 2026-12-06 18:00\n")
        git(a, "commit", "-q", "-am", "alpha-1 owes a merge"); self.push(a, "alpha")
        self.assertIn("MERGE-OWED alpha-1", self.ok(self.lanes(self.clone("b"), "list")))
        self.claimed("c", "alpha", "alpha-2")
        self.assertNotIn("MERGE-OWED", self.ok(self.lanes(self.clone("d"), "list")))

    # With the ledger frozen, a sitting's log entry is what shows that its close happened.
    def test_end_refuses_a_sitting_with_no_log_entry_committed(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "work")
        self.refused(self.lanes(a, "end", "alpha", "alpha-1"), "allostatik/log/alpha-1-outcomes.md")
        write(a, "allostatik/log/alpha-1-outcomes.md", "Session alpha-1 outcomes: what happened.\n")
        self.refused(self.lanes(a, "end", "alpha", "alpha-1"), "commit")   # written, not committed
        git(a, "add", "-A"); git(a, "commit", "-q", "-m", "alpha-1's log entry")
        self.ok(self.lanes(a, "end", "alpha", "alpha-1"))
        self.assertRegex(open(os.path.join(a, "allostatik/lanes/alpha.md")).read(), r"(?m)^ended alpha-1 ")

    # A squash or rebase merge of a lane's pull request is caught inside the project, so nothing
    # rests on a setting at the remote. Unrepaired, the next claim writes its line on the old
    # branch, and the close's pull of main then clashes on the lane's own file.

    def ended_and_pushed(self, lane, sitting):
        a = self.claimed("a", lane, sitting)
        self.entry(a, sitting, "work")
        self.ok(self.end(a, lane, sitting)); self.push(a, lane)
        return a

    def holds_main(self, cwd):
        return run(cwd, ["git", "merge-base", "--is-ancestor", "origin/main", "HEAD"])[0] == 0

    def test_a_squash_merged_lane_is_repaired_by_its_next_claim(self):
        self.ended_and_pushed("session", "s9")
        self.squash_pr("session")
        out = self.ok(self.lanes(self.clone("l"), "list"))
        self.assertIn("squash", out)                                      # named, not shown as work in flight
        self.assertNotIn("allostatik/decisions/s9-work.md", out)
        c = self.owner                                                    # the open's claim, in the main checkout
        out = self.ok(self.lanes(c, "claim", "session", "s10"))
        self.assertIn("squash", out)
        wt = os.path.join(c, ".claude", "worktrees", "s10")
        self.assertTrue(self.holds_main(wt), "main is not in the lane after the claim")
        self.assertEqual(git(c, "status", "--porcelain"), "")
        self.push(wt, "session")                                          # an ordinary push, no force
        self.entry(wt, "s10", "more")
        self.pull_parent(wt)                                              # the pull that clashed before
        self.assertIn("check session: passed", self.ok(self.lanes(wt, "check", "session")))
        shown = sorted(git(wt, "diff", "--name-only", "origin/main...HEAD").split())
        self.assertEqual(shown, ["allostatik/decisions/s10-more.md", "allostatik/lanes/session.md"])
        self.ok(self.end(wt, "session", "s10")); self.push(wt, "session")
        self.merge_pr("session")                                          # a merge commit, and the lane is whole
        self.assertNotIn("session", self.ok(self.lanes(self.clone("m"), "list")))
        self.assertNotIn("squash", self.ok(self.lanes(self.clone("e"), "claim", "session", "s11")))

    def test_a_rebase_merged_lane_is_repaired_the_same_way(self):
        self.ended_and_pushed("alpha", "alpha-1")
        self.squash_pr("alpha", how="rebase")
        b = self.clone("b")
        self.assertIn("rebase", self.ok(self.lanes(b, "claim", "alpha", "alpha-2")))
        self.assertTrue(self.holds_main(b), "main is not in the lane after the claim")
        self.push(b, "alpha")
        self.entry(b, "alpha-2", "more"); self.pull_parent(b)
        self.assertIn("check alpha: passed", self.ok(self.lanes(b, "check", "alpha")))

    def test_a_repair_that_clashes_is_brought_to_the_user_and_the_claim_waits(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, PLAN, "# Plan\n\nA line by alpha-1.\n")
        self.ok(self.end(a, "alpha", "alpha-1")); self.push(a, "alpha")
        self.squash_pr("alpha")
        c = self.owner                                                    # main moves on over the same line
        self.commit_file(c, PLAN, "# Plan\n\nThe line as main has it now.\n"); git(c, "push", "-q", "origin", "main")
        b = self.clone("b")
        self.refused(self.lanes(b, "claim", "alpha", "alpha-2"), "squash", PLAN, "the user")
        lane_file = os.path.join(b, "allostatik/lanes/alpha.md")
        self.assertNotRegex(open(lane_file).read(), r"(?m)^claimed alpha-2 ")
        self.refused(self.lanes(b, "claim", "alpha", "alpha-2"), "not finished")   # still unsettled
        write(b, PLAN, "# Plan\n\nThe line as main has it now.\n")       # the user settles it
        git(b, "add", PLAN); git(b, "commit", "-q", "--no-edit")
        self.assertNotIn("squash", self.ok(self.lanes(b, "claim", "alpha", "alpha-2")))
        self.assertRegex(open(lane_file).read(), r"(?m)^claimed alpha-2 ")

    def test_an_unmerged_lane_is_not_taken_for_a_squashed_one(self):
        self.ended_and_pushed("alpha", "alpha-1")
        out = self.ok(self.lanes(self.clone("l"), "list"))
        self.assertNotIn("squash", out)
        self.assertIn("allostatik/decisions/alpha-1-work.md", out)
        b = self.clone("b")
        self.assertNotIn("squash", self.ok(self.lanes(b, "claim", "alpha", "alpha-2")))
        self.assertFalse(self.holds_main(b) and git(b, "rev-list", "--merges", "origin/main..HEAD").strip(),
                         "the claim merged main into a lane that needed no repair")

    def test_a_reopen_after_a_squash_merge_is_repaired_too(self):
        a = self.ended_and_pushed("alpha", "alpha-1")
        self.squash_pr("alpha")
        self.assertIn("squash", self.ok(self.lanes(a, "reopen", "alpha", "alpha-1")))
        self.entry(a, "alpha-1", "after"); self.pull_parent(a)
        self.assertIn("check alpha: passed", self.ok(self.lanes(a, "check", "alpha")))


class ReopenWhereTheFolderIs(Lanes):
    def test_reopen_in_the_main_checkout_writes_in_the_living_folder(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "session", "s9"))
        wt = os.path.join(c, ".claude", "worktrees", "s9")
        self.ok(self.end(wt, "session", "s9"))
        self.push(wt, "session")
        out = self.ok(self.lanes(c, "reopen", "session", "s9"))      # the folder is still in place
        self.assertTrue(wt in out or os.path.realpath(wt) in out,
                        "reopen does not name the folder it wrote in, %s:\n%s" % (wt, out))
        self.assertEqual(git(c, "symbolic-ref", "--short", "HEAD").strip(), "main")
        self.assertEqual(git(c, "status", "--porcelain").strip(), "")
        self.assertRegex(open(os.path.join(wt, "allostatik/lanes/session.md")).read(), r"(?m)^claimed s9 .* reopened$")
        self.assertEqual(git(c, "worktree", "list").count("\n"), 2)     # the main checkout and the one folder


class WhatAStepRefusesOnItsOwn(Lanes):
    """Refusals a step makes before it writes anything, apart from the end check's."""

    def test_end_refuses_a_sitting_that_no_longer_holds_the_lane(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.push(a, "alpha")
        self.ok(self.lanes(a, "claim", "alpha", "alpha-2"))              # the next sitting, in the same folder
        self.refused(self.lanes(a, "end", "alpha", "alpha-1"), "alpha-1 does not hold alpha")
        self.assertRegex(self.lane_file(a, "alpha").rstrip().splitlines()[-1], r"^claimed alpha-2 ")   # still held

    def test_release_refuses_a_lane_no_one_holds(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.push(a, "alpha")
        b = self.clone("b")
        self.refused(self.lanes(b, "release", "alpha", "owner", "tidying up"), "alpha is not held")
        self.assertEqual(git(b, "branch", "--show-current").strip(), "main")
        self.assertNotIn("released", git(b, "show", "origin/lane/alpha:allostatik/lanes/alpha.md"))

    def child_of_alpha(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "pushed-work")
        self.push(a, "alpha")
        d = self.clone("d")
        self.ok(self.lanes(d, "child", "alpha", "alpha-docs", "alpha-docs-1"))
        self.entry(d, "alpha-docs-1", "child-note")
        return d

    def no_merge_made(self, d):
        self.assertEqual(git(d, "branch", "--show-current").strip(), "lane/alpha-docs")
        self.assertNotEqual(run(d, ["git", "rev-parse", "-q", "--verify", "refs/heads/lane/alpha"])[0], 0,
                            "the refused merge made the parent's branch here")

    def test_merge_refuses_a_child_that_has_not_ended(self):
        d = self.child_of_alpha()
        self.refused(self.lanes(d, "merge", "alpha-docs"), "alpha-docs is not finished", "end it first")
        self.no_merge_made(d)

    def test_merge_refuses_a_child_whose_end_check_refuses(self):
        d = self.child_of_alpha()
        self.ok(self.end(d, "alpha-docs", "alpha-docs-1"))               # it passed its check when it ended
        self.commit_file(d, "allostatik/decisions/s1-first.md", "| First | Rewritten after the end. |\n")
        self.refused(self.lanes(d, "merge", "alpha-docs"), "s1-first.md", "did not pass its end check")
        self.no_merge_made(d)

    def test_merge_refuses_a_lane_that_is_no_child(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "work")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.refused(self.lanes(a, "merge", "alpha"), "alpha is not a child lane", "pull request")

    def test_child_refuses_a_name_already_taken(self):
        self.claimed("a", "alpha", "alpha-1")
        self.claimed("b", "beta", "beta-1")                             # in flight: its branch is pushed
        g = self.claimed("g", "gamma", "gamma-1")
        self.ok(self.end(g, "gamma", "gamma-1"))
        self.push(g, "gamma")
        self.merge_pr("gamma")                                           # merged: its file is on main
        d = self.clone("d")
        self.refused(self.lanes(d, "child", "alpha", "beta", "beta-2"), "the name beta is taken")
        self.refused(self.lanes(d, "child", "alpha", "gamma", "gamma-2"), "the name gamma is taken")
        self.assertEqual(git(d, "branch", "--show-current").strip(), "main")


# --- a session's own folder --------------------------------------------------------------------------

class FoldersOnEveryStep(Lanes):
    """No step moves a main checkout's branch: run in one, each makes or uses a folder there."""

    def on_main(self, c):
        self.assertEqual(git(c, "symbolic-ref", "--short", "HEAD").strip(), "main")
        self.assertEqual(git(c, "status", "--porcelain"), "")

    def test_child_in_a_main_checkout_makes_the_childs_folder(self):
        self.claimed("a", "alpha", "alpha-1")
        c = self.owner
        out = self.ok(self.lanes(c, "child", "alpha", "alpha-docs", "alpha-docs-1"))
        self.on_main(c)
        self.assertIn(self.folder("alpha-docs-1"), out)
        self.assertEqual(git(self.folder("alpha-docs-1"), "symbolic-ref", "--short", "HEAD").strip(), "lane/alpha-docs")

    def test_resume_names_a_living_folder_and_makes_one_where_none_is(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "session", "s9"))
        self.push(self.folder("s9"), "session")
        # From the main checkout, resume writes in the sitting's living folder and names it.
        self.assertIn(self.folder("s9"), self.ok(self.lanes(c, "resume", "session", "s9.1")))
        self.on_main(c)
        self.ok(self.lanes(self.folder("s9"), "resume", "session", "s9.2"))   # inside it, it resumes
        git(c, "worktree", "remove", "--force", self.folder("s9"))
        self.ok(self.lanes(c, "resume", "session", "s9.3"))                  # the folder gone: made again
        self.on_main(c)
        self.assertRegex(open(os.path.join(self.folder("s9"), "allostatik/lanes/session.md")).read(), r"(?m)^resumed s9\.3 ")

    def test_release_in_a_main_checkout_leaves_it_on_main(self):
        self.claimed("a", "alpha", "alpha-1")
        c = self.owner
        self.ok(self.lanes(c, "release", "alpha", "owner", "died"))
        self.on_main(c)
        self.assertEqual(git(c, "worktree", "list").count("\n"), 1)            # its short-lived folder is gone
        git(c, "push", "-q", "origin", "lane/alpha")
        self.assertRegex(git(c, "show", "origin/lane/alpha:allostatik/lanes/alpha.md"), r"(?m)^released alpha-1 by owner: died$")

    def test_merge_into_a_parent_held_in_another_folder_names_it(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "session", "s9"))
        self.push(self.folder("s9"), "session")
        self.ok(self.lanes(c, "child", "session", "docs", "docs-1"))
        kid = self.folder("docs-1")
        self.entry(kid, "docs-1", "note")
        self.ok(self.end(kid, "docs", "docs-1"))
        out = self.refused(self.lanes(kid, "merge", "docs"), self.folder("s9"), "git merge --no-ff lane/docs")
        self.assertEqual(git(kid, "symbolic-ref", "--short", "HEAD").strip(), "lane/docs")

    def test_a_stale_local_branch_is_brought_up_to_the_pushed_one(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "session", "s9"))
        self.ok(self.end(self.folder("s9"), "session", "s9"))
        self.push(self.folder("s9"), "session")
        git(c, "worktree", "remove", self.folder("s9"))
        x = self.clone("x")                                                   # s10 from another surface
        self.ok(self.lanes(x, "claim", "session", "s10"))
        self.ok(self.end(x, "session", "s10"))
        self.push(x, "session")
        self.ok(self.lanes(c, "claim", "session", "s11"))
        self.assertRegex(open(os.path.join(self.folder("s11"), "allostatik/lanes/session.md")).read(), r"(?m)^ended s10 ")


class ANewLaneTracksNothing(Lanes):
    """A branch made from origin/main tracks main unless git is told otherwise, and a child made
    from its parent's branch tracks that. A lane's work reaches another branch only through a pull
    request or lanes.sh merge, so a new lane tracks nothing until its own first push, and a bare
    `git push` from it can reach no other branch."""

    def tracks(self, folder):
        cur = git(folder, "symbolic-ref", "--short", "HEAD").strip()
        return run(folder, ["git", "config", "--get", "branch.%s.merge" % cur])[1].strip()

    def bare_push_cannot_reach(self, folder, branch):
        """Git is told to push a branch to its upstream, as some adopters set it; the lane has one
        commit of its own, its claim. A bare push is refused or does nothing: it never moves `branch`."""
        before = git(self.owner, "ls-remote", "origin", "refs/heads/" + branch)
        git(folder, "config", "push.default", "upstream")
        run(folder, ["git", "push", "-q"])
        self.assertEqual(git(self.owner, "ls-remote", "origin", "refs/heads/" + branch), before,
                         "a bare git push from a new lane moved %s on the remote" % branch)
        self.assertEqual(self.tracks(folder), "", "a new lane tracks another branch before its first push")

    def test_a_lane_claimed_in_a_main_checkout_tracks_nothing_until_its_push(self):
        self.ok(self.lanes(self.owner, "claim", "session", "s9"))
        self.bare_push_cannot_reach(os.path.join(self.owner, ".claude", "worktrees", "s9"), "main")

    def test_a_lane_claimed_in_a_sessions_own_folder_tracks_nothing_until_its_push(self):
        s = self.clone("s")
        self.ok(self.lanes(s, "claim", "alpha", "alpha-1"))
        self.bare_push_cannot_reach(s, "main")

    def test_a_child_made_in_a_main_checkout_does_not_track_its_parent(self):
        self.claimed("a", "alpha", "alpha-1")
        self.ok(self.lanes(self.owner, "child", "alpha", "alpha-docs", "alpha-docs-1"))
        self.bare_push_cannot_reach(os.path.join(self.owner, ".claude", "worktrees", "alpha-docs-1"), "lane/alpha")

    def test_a_child_made_in_a_sessions_own_folder_does_not_track_its_parent(self):
        self.claimed("a", "alpha", "alpha-1")
        d = self.clone("d")
        self.ok(self.lanes(d, "child", "alpha", "alpha-docs", "alpha-docs-1"))
        self.bare_push_cannot_reach(d, "lane/alpha")

    def test_a_lane_picked_up_from_its_pushed_branch_tracks_that_branch(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.push(a, "alpha")
        b = self.clone("b")
        self.ok(self.lanes(b, "claim", "alpha", "alpha-2"))
        self.assertEqual(self.tracks(b), "refs/heads/lane/alpha")
        self.push(b, "alpha")
        self.ok(self.lanes(self.owner, "resume", "alpha", "alpha-2.1"))
        self.assertEqual(self.tracks(os.path.join(self.owner, ".claude", "worktrees", "alpha-2")),
                         "refs/heads/lane/alpha")


# --- list --------------------------------------------------------------------------------------------

class ListInFlight(Lanes):
    def test_pushed_unmerged_listed_merged_left_out(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "in-flight")
        self.push(a, "alpha")
        b = self.claimed("b", "beta", "beta-1")
        self.entry(b, "beta-1", "done")
        self.ok(self.end(b, "beta", "beta-1"))
        self.push(b, "beta")
        self.merge_pr("beta")
        out = self.ok(self.lanes(self.clone("c"), "list"))
        alpha = [l for l in out.splitlines() if "alpha" in l]
        self.assertTrue(alpha, out)
        self.assertIn("held", out)
        self.assertIn("allostatik/decisions/alpha-1-in-flight.md", out)
        self.assertNotIn("beta", out)


# --- the plan.md guard -------------------------------------------------------------------------------

class TwoLanesOneParagraph(Lanes):
    """plan.md is written a paragraph to a line, so two lanes changing one paragraph clash."""
    A_LINE = "Lanes: the milestone, now in Unit B. Next: security.\n"
    B_LINE = "Lanes: the milestone in flight. Next: security, then views.\n"
    BOTH = "Lanes: the milestone, now in Unit B. Next: security, then views.\n"

    def setUp(self):
        super().setUp()
        self.commit_file(self.owner, PLAN, "# Plan\n\nLanes: the milestone in flight. Next: security.\n")
        git(self.owner, "push", "-q", "origin", "main")

    def clash(self):
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.claimed("b", "beta", "beta-1")
        self.commit_file(a, PLAN, "# Plan\n\n" + self.A_LINE)
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.pull_parent(a)
        self.ok(self.lanes(a, "check", "alpha"))             # a lane writes plan.md itself
        self.push(a, "alpha")
        self.merge_pr("alpha")
        self.commit_file(b, PLAN, "# Plan\n\n" + self.B_LINE)
        git(b, "fetch", "-q", "origin")                       # B pulls while held: end comes after the check
        code, out = run(b, ["git", "merge", "--no-edit", "origin/main"])
        self.assertNotEqual(code, 0, "git did not stop at the clash:\n" + out)
        out = self.refused(self.lanes(b, "check", "beta"), "merge")
        self.assertNotIn("behind its parent", out)           # mid-merge, the check names the merge
        return b

    def settle(self, b, text):
        if text is None:
            git(b, "checkout", "--ours", PLAN)
        else:
            write(b, PLAN, text)
        git(b, "add", PLAN)
        git(b, "commit", "-q", "--no-edit")

    def test_keeping_its_own_side_is_refused(self):
        b = self.clash()
        self.settle(b, None)                                 # git is satisfied; A's change is gone
        self.refused(self.lanes(b, "check", "beta"), "plan.md", "now in Unit B")

    def test_keeping_both_asks_the_user_then_passes_and_lists_the_change(self):
        b = self.clash()
        self.settle(b, "# Plan\n\n" + self.BOTH)
        self.approve(b, self.refused(self.lanes(b, "check", "beta"), "the user"))   # one paragraph, both sides
        out = self.ok(self.lanes(b, "check", "beta"))
        self.assertIn("plan.md", out)
        self.assertIn("now in Unit B", out)


class PlanGuardJudgesEachMerge(Lanes):
    """Lane A changes plan.md and merges; lane B changed it too, pulls, and settles."""
    H = "# Plan\n\n"

    def play(self, base, a_text, b_text, settle, how=("merge", "--no-edit")):
        self.commit_file(self.owner, PLAN, self.H + base)
        git(self.owner, "push", "-q", "origin", "main")
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.claimed("b", "beta", "beta-1")
        self.commit_file(a, PLAN, self.H + a_text)
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.pull_parent(a)
        self.push(a, "alpha")
        self.merge_pr("alpha")
        if b_text is not None:
            self.commit_file(b, PLAN, self.H + b_text)
        git(b, "fetch", "-q", "origin")                       # B pulls while held: end comes after the check
        run(b, ["git"] + list(how) + ["origin/main"])
        settle(b)
        return self.lanes(b, "check", "beta")

    def to(self, text):
        def settle(b):
            write(b, PLAN, self.H + text)
            git(b, "add", "-A")
            git(b, "commit", "-q", "-m", "settle plan.md")
        return settle

    def test_adjacent_words_both_kept_ask_the_user(self):
        self.refused(self.play("Lanes: in flight. Next: security.\n", "Lanes: in Unit B. Next: security.\n",
                          "Lanes: in flight. Then: security.\n", self.to("Lanes: in Unit B. Then: security.\n")), "the user")

    def test_dropped_line_whose_words_are_elsewhere_refused(self):
        self.refused(self.play("Lanes: in flight.\n\nLoad: Done.\n",       # the clash drops A's "Done."
                               "Lanes: in flight. Done.\n\nLoad: Done.\n",   # which Load's line also holds
                               "Lanes: in flight!\n\nLoad: Done.\n",
                               self.to("Lanes: in flight!\n\nLoad: Done.\n")), "plan.md")

    def test_hand_edit_that_drops_the_change_refused(self):
        self.refused(self.play("Lanes: in flight. Next: security.\n", "Lanes: in Unit B. Next: security.\n",
                               "Lanes: in flight. Then: security.\n", self.to("Lanes: moving. Then: security.\n")),
                     "plan.md")

    def test_keeping_theirs_asks_the_user(self):
        self.refused(self.play("Lanes: in flight. Next: security.\n", "Lanes: in Unit B. Next: security.\n",
                          "Lanes: in flight. Then: security.\n", self.to("Lanes: in Unit B. Next: security.\n")), "the user")

    def test_ours_strategy_refused(self):
        self.refused(self.play("Lanes: in flight.\n", "Lanes: in Unit B.\n", None, lambda b: None,
                               how=("merge", "-q", "-s", "ours", "--no-edit")), "plan.md")

    def test_clean_plan_reset_after_another_clash_refused(self):
        def settle(b):
            git(b, "checkout", "HEAD", "--", ".")
            git(b, "commit", "-q", "--no-edit")
        def play():
            self.commit_file(self.owner, "allostatik/other.md", "one\n")
            git(self.owner, "push", "-q", "origin", "main")
            return self.play("Lanes: in flight.\n\nLoad: parked.\n", "Lanes: in Unit B.\n\nLoad: parked.\n",
                             None, settle)
        a_other = "allostatik/other.md"
        orig = self.claimed
        def claimed(name, lane, sitting):
            d = orig(name, lane, sitting)
            self.commit_file(d, a_other, "%s\n" % lane)       # both lanes change other.md: it clashes
            return d
        self.claimed = claimed
        self.refused(play(), "plan.md")

    def test_later_edit_of_what_arrived_asks_the_user(self):
        def settle(b):
            write(b, PLAN, self.H + "Lanes: Unit B done.\n\nLoad: queued.\n")
            git(b, "commit", "-q", "-am", "the lane's own edit, after the pull")
        b = os.path.join(self.t, "b")
        out = self.refused(self.play("Lanes: in flight.\n\nLoad: parked.\n", "Lanes: in Unit B.\n\nLoad: parked.\n",
                                     "Lanes: in flight.\n\nLoad: queued.\n", settle), "the user")
        self.approve(b, out)
        self.ok(self.lanes(b, "check", "beta"))

    def test_second_pull_keeping_its_own_side_refused(self):
        self.ok(self.play("Lanes: in flight.\n\nLoad: parked.\n", "Lanes: in Unit B.\n\nLoad: parked.\n",
                          "Lanes: in flight.\n\nLoad: queued.\n", lambda b: None))   # first pull: no clash
        a, b = os.path.join(self.t, "a"), os.path.join(self.t, "b")
        self.ok(self.lanes(a, "claim", "alpha", "alpha-2"))
        self.commit_file(a, PLAN, self.H + "Lanes: in Unit C.\n\nLoad: parked.\n")
        self.ok(self.end(a, "alpha", "alpha-2"))
        self.pull_parent(a)
        self.push(a, "alpha")
        self.merge_pr("alpha")
        self.commit_file(b, PLAN, self.H + "Lanes: in Unit B, nearly.\n\nLoad: queued.\n")
        git(b, "fetch", "-q", "origin")
        code, out = run(b, ["git", "merge", "--no-edit", "origin/main"])
        self.assertNotEqual(code, 0, "git did not stop at the clash:\n" + out)
        git(b, "checkout", "--ours", PLAN)                    # second pull: keeps only its own side
        git(b, "add", PLAN)
        git(b, "commit", "-q", "--no-edit")
        self.refused(self.lanes(b, "check", "beta"), "plan.md")


class GuardCannotBeWalkedAround(Lanes):
    """Lane alpha changes plan.md and merges; beta changed it too and drops alpha's change."""
    BASE = "Lanes: in flight. Next: security.\n"
    A = "Lanes: in Unit B. Next: security.\n"
    B = "Lanes: in flight. Then: security.\n"
    H = "# Plan\n\n"

    def clash(self):
        self.commit_file(self.owner, PLAN, self.H + self.BASE)
        git(self.owner, "push", "-q", "origin", "main")
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.claimed("b", "beta", "beta-1")
        self.commit_file(a, PLAN, self.H + self.A)
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.pull_parent(a)
        self.push(a, "alpha")
        self.merge_pr("alpha")
        self.commit_file(b, PLAN, self.H + self.B)
        self.push(b, "beta")                                  # B is still held: end comes after the check
        git(b, "fetch", "-q", "origin")
        return b

    def drop(self, b, msg="settle"):
        write(b, PLAN, self.H + self.B)
        git(b, "add", "-A")
        git(b, "commit", "-q", "-m", msg)

    def test_external_diff_tool_refused(self):
        b = self.clash()
        run(b, ["git", "merge", "--no-edit", "origin/main"])
        self.drop(b)
        write(self.t, "extdiff.sh", "#!/bin/sh\necho an external diff\n")
        os.chmod(os.path.join(self.t, "extdiff.sh"), 0o755)
        git(b, "config", "diff.external", os.path.join(self.t, "extdiff.sh"))
        self.refused(self.lanes(b, "check", "beta"), "plan.md", "Unit B")

    def test_octopus_merge_refused(self):
        b = self.clash()
        c = self.owner
        git(c, "checkout", "-q", "-b", "side", "origin/main~1")
        self.commit_file(c, "allostatik/side.md", "side\n")
        git(c, "push", "-q", "origin", "side")
        git(c, "checkout", "-q", "main")
        git(b, "fetch", "-q", "origin")
        run(b, ["git", "merge", "--no-commit", "origin/side", "origin/main"])
        self.drop(b, "octopus")
        self.refused(self.lanes(b, "check", "beta"), "octopus")

    def test_merge_made_the_other_way_refused(self):
        b = self.clash()
        git(b, "checkout", "-q", "--detach", "origin/main")
        run(b, ["git", "merge", "--no-edit", "lane/beta"])
        self.drop(b)
        git(b, "checkout", "-q", "-B", "lane/beta")
        self.refused(self.lanes(b, "check", "beta"), "plan.md", "Unit B")

    def test_drop_through_a_side_branch_refused(self):
        b = self.clash()
        git(b, "checkout", "-q", "-b", "tmp")
        run(b, ["git", "merge", "--no-edit", "origin/main"])
        self.drop(b)
        git(b, "checkout", "-q", "lane/beta")
        git(b, "merge", "-q", "--no-ff", "--no-edit", "tmp")
        self.refused(self.lanes(b, "check", "beta"), "plan.md", "Unit B")

    def test_rebase_of_pushed_work_refused(self):
        b = self.clash()
        run(b, ["git", "rebase", "origin/main"])
        write(b, PLAN, self.H + self.B)
        git(b, "add", "-A")
        run(b, ["git", "-c", "core.editor=true", "rebase", "--continue"])
        self.refused(self.lanes(b, "check", "beta"), "origin/lane/beta")


class SessionLaneGuard(Lanes):
    """Lane alpha changes a plan.md line and is merged; the session lane changed the same line.
    The session lane is a lane like any other, so its end check runs the guard too."""

    def setUp(self):
        super().setUp()
        self.commit_file(self.owner, PLAN, "# Plan\n\nLanes: in flight. Load: parked.\n")
        git(self.owner, "push", "-q", "origin", "main")
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, PLAN, "# Plan\n\nLanes: in Unit B. Load: parked.\n")
        self.push(a, "alpha")
        self.s = self.opened(self.clone("s"))                  # the session lane, on lane/session
        self.commit_file(self.s, PLAN, "# Plan\n\nLanes: in flight. Load: queued.\n")
        self.merge_pr("alpha")

    def pull_settling(self, text):
        s = self.s
        git(s, "fetch", "-q", "origin")
        run(s, ["git", "merge", "--no-edit", "origin/main"])  # clashes on plan.md
        write(s, PLAN, text)
        git(s, "add", "-A"); git(s, "commit", "-q", "--no-edit")

    def test_a_merge_on_the_session_lane_that_drops_a_lanes_change_is_refused(self):
        self.pull_settling("# Plan\n\nLanes: in flight. Load: queued.\n")   # the session's side only
        self.refused(self.lanes(self.s, "check", "session"), "Unit B")

    def test_both_sides_kept_asks_the_user_then_passes_and_lists_what_arrived(self):
        self.pull_settling("# Plan\n\nLanes: in Unit B. Load: queued.\n")
        self.approve(self.s, self.refused(self.lanes(self.s, "check", "session"), "the user"))
        out = self.ok(self.lanes(self.s, "check", "session"))
        self.assertIn("arrived", out)
        self.assertIn("Unit B", out)

    def test_the_session_lane_behind_main_is_refused(self):
        self.refused(self.lanes(self.s, "check", "session"), "behind its parent main")

    def test_a_session_whose_pull_is_clean_passes(self):
        # s9 picked up in another clone is resume's case: a claim under the holder's own name is
        # refused there.
        c = self.clone("c")
        self.ok(self.lanes(c, "resume", "session", "s9.1"))
        self.push(c, "session")
        self.commit_file(c, "allostatik/decisions/s9-own.md", "| Own | The session's own entry. |\n")
        self.pull_parent(c)                                    # a lane pulls main before its check
        self.ok(self.lanes(c, "check", "session"))


class GuardOnGitsMerge(Lanes):
    """The guard is git's own merge. What git merges cleanly passes; a change dropped at a pull, at
    a second pull, by a later edit or by a rebase is refused; and where both sides changed one
    paragraph, or the lane undid what arrived, the guard asks the user."""

    def plan(self, text):
        self.commit_file(self.owner, PLAN, "# Plan\n\n" + text)
        git(self.owner, "push", "-q", "origin", "main")

    def lane_merges(self, lane, text):
        """Lane `lane` changes plan.md, and its pull request is merged."""
        a = self.claimed("l-" + lane, lane, lane + "-1")
        self.commit_file(a, PLAN, "# Plan\n\n" + text)
        self.push(a, lane)
        self.merge_pr(lane)

    def pull(self, s, settle=None):
        git(s, "fetch", "-q", "origin")
        run(s, ["git", "merge", "--no-edit", "origin/main"])
        if settle is not None:
            write(s, PLAN, "# Plan\n\n" + settle)
            git(s, "add", PLAN); git(s, "commit", "-q", "--no-edit")

    def test_a_childs_change_dropped_through_the_lanes_own_copy_is_refused(self):
        self.plan("Lanes: in flight.\n\nLoad budget: parked.\n")
        a = self.claimed("a", "gamma", "gamma-1")
        b = self.clone("b")
        self.ok(self.lanes(b, "child", "gamma", "gamma-kid", "gamma-kid-1"))
        self.commit_file(b, PLAN, "# Plan\n\nLanes: in flight.\n\nLoad budget: queued, says kid.\n")
        self.ok(self.end(b, "gamma-kid", "gamma-kid-1"))
        self.ok(self.lanes(b, "merge", "gamma-kid"))
        self.push(b, "gamma")
        self.commit_file(a, PLAN, "# Plan\n\nLanes: in flight.\n\nLoad budget: dropped, says gamma.\n")
        self.refused(self.lanes(a, "check", "gamma"), "origin/lane/gamma")
        run(a, ["git", "merge", "--no-edit", "origin/lane/gamma"])
        git(a, "checkout", "--ours", PLAN); git(a, "add", PLAN); git(a, "commit", "-q", "--no-edit")
        self.refused(self.lanes(a, "check", "gamma"), "says kid")

    def test_a_second_pull_that_drops_what_the_first_brought_is_refused(self):
        self.plan("Lanes: in flight.\n\nViews: later.\n")
        s = self.opened(self.clone("s"))
        self.lane_merges("alpha", "Lanes: in Unit B.\n\nViews: later.\n")
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight.\n\nViews: soon.\n")
        self.pull(s)                                                        # clean: alpha's line arrives
        self.lane_merges("beta", "Lanes: in Unit B.\n\nViews: next, after security.\n")
        self.pull(s, "Lanes: in flight.\n\nViews: next, after security.\n")   # alpha's line goes
        self.refused(self.lanes(s, "check", "session"), "Unit B")

    def later_edit(self):
        self.plan("Lanes: in flight.\n\nViews: later.\n")
        s = self.opened(self.clone("s"))
        self.lane_merges("alpha", "Lanes: in Unit B.\n\nViews: later.\n")
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight.\n\nViews: soon.\n")
        self.pull(s)
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight.\n\nViews: soon.\n")   # undoes what arrived
        return s

    def test_a_later_edit_undoing_what_arrived_asks_the_user_then_passes(self):
        s = self.later_edit()
        self.approve(s, self.refused(self.lanes(s, "check", "session"), "Unit B", "the user"))
        self.ok(self.lanes(s, "check", "session"))

    def test_a_merge_git_makes_cleanly_passes(self):
        self.plan("Next:\n- lanes.\n- load.\n- security.\n")
        s = self.opened(self.clone("s"))
        self.lane_merges("alpha", "Next:\n- lanes.\n- load.\n")                  # drops a bullet
        self.commit_file(s, PLAN, "# Plan\n\nNext:\n- lanes, then security.\n- lanes.\n- load.\n- security.\n")
        self.pull(s)
        self.ok(self.lanes(s, "check", "session"))

    def test_a_rebase_keeping_its_own_side_is_refused(self):
        self.plan("Lanes: in flight. Load: parked.\n")
        s = self.opened(self.clone("s"))
        self.lane_merges("alpha", "Lanes: in Unit B. Load: parked.\n")
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight. Load: queued.\n")
        git(s, "fetch", "-q", "origin")
        git(s, "rebase", "-q", "-X", "theirs", "origin/main")              # the replayed own commit wins
        # The session lane's claim is pushed, so the check for a rewritten branch refuses it.
        self.refused(self.lanes(s, "check", "session"), "rebased")

    def test_a_lane_merged_straight_into_main_keeping_its_own_side_is_refused(self):
        self.plan("Lanes: in flight. Load: parked.\n")
        s = self.opened(self.clone("s"))
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, PLAN, "# Plan\n\nLanes: in Unit B. Load: parked.\n")
        self.push(a, "alpha")
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight. Load: queued.\n")
        git(s, "fetch", "-q", "origin")
        git(s, "merge", "-q", "--no-ff", "-X", "ours", "--no-edit", "origin/lane/alpha")
        self.refused(self.lanes(s, "check", "session"), "Unit B")

    def test_an_approval_covers_only_the_text_approved(self):
        s = self.later_edit()
        self.approve(s, self.refused(self.lanes(s, "check", "session"), "the user"))
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight, still.\n\nViews: soon.\n")
        self.refused(self.lanes(s, "check", "session"), "Unit B")

    def test_an_approval_names_the_users_words(self):
        s = self.later_edit()
        out = self.refused(self.lanes(s, "check", "session"), "the user")
        keys = sorted(set(re.findall(r"Plan-approved: ([0-9a-f]{12})", out)))
        git(s, "commit", "-q", "--allow-empty", "-m", "no words", *sum([["-m", "Plan-approved: " + k] for k in keys], []))
        self.refused(self.lanes(s, "check", "session"), "Unit B")

    def test_a_copied_yes_is_refused_and_a_real_yes_beside_it_is_read(self):
        """The refusal shows the line to record, with <name> and <their words> where the approver's
        name and words go. Copied as it stands, or with only one of the two filled in, it is no yes:
        a name or words still in angle brackets are no one's. The
        check goes on refusing, and reads a real yes recorded beside those lines."""
        s = self.later_edit()
        out = self.refused(self.lanes(s, "check", "session"), "the user")
        copied = sorted(set(re.findall(r'Plan-approved: [0-9a-f]{12} <name>: "<their words>"', out)))
        self.assertTrue(copied, "the refusal does not show the line to record:\n" + out)
        # It says where the words go as well as the name, so a line with only the name filled in
        # is not refused again without a reason.
        self.assertIn("their words in place of <their words>", out)
        keys = [line.split()[1] for line in copied]

        def record(subject, lines):
            git(s, "commit", "-q", "--allow-empty", "-m", subject, *sum([["-m", l] for l in lines], []))

        record("the refusal's own line, copied whole", copied)
        self.refused(self.lanes(s, "check", "session"), "Unit B")
        record("a name, and the words still in brackets", ['Plan-approved: %s Ada: "<their words>"' % k for k in keys])
        self.refused(self.lanes(s, "check", "session"), "Unit B")
        record("words, and the name still in brackets", ['Plan-approved: %s <name>: "yes, undo it"' % k for k in keys])
        self.refused(self.lanes(s, "check", "session"), "Unit B")
        record("a real yes", ['Plan-approved: %s Ada: "yes, undo it"' % k for k in keys])
        self.ok(self.lanes(s, "check", "session"))


class Clash(Lanes):
    """Two lanes change one paragraph of plan.md; the second keeps both, which the guard asks about."""
    A_LINE = "Lanes: the milestone, now in Unit B. Next: security.\n"
    B_LINE = "Lanes: the milestone in flight. Next: security, then views.\n"
    BOTH = "Lanes: the milestone, now in Unit B. Next: security, then views.\n"

    def setUp(self):
        super().setUp()
        self.commit_file(self.owner, PLAN, "# Plan\n\nLanes: the milestone in flight. Next: security.\n")
        git(self.owner, "push", "-q", "origin", "main")

    def asked(self):
        """Lane beta, its merge of main settled by keeping both sides, and the refusal that asks."""
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.claimed("b", "beta", "beta-1")
        self.commit_file(a, PLAN, "# Plan\n\n" + self.A_LINE)
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.pull_parent(a)
        self.ok(self.lanes(a, "check", "alpha"))
        self.push(a, "alpha")
        self.merge_pr("alpha")
        self.commit_file(b, PLAN, "# Plan\n\n" + self.B_LINE)
        git(b, "fetch", "-q", "origin")                     # beta pulls while held: end comes after the check
        code, out = run(b, ["git", "merge", "--no-edit", "origin/main"])
        self.assertNotEqual(code, 0, "git did not stop at the clash:\n" + out)
        write(b, PLAN, "# Plan\n\n" + self.BOTH)
        git(b, "add", PLAN)
        git(b, "commit", "-q", "--no-edit")
        out = self.refused(self.lanes(b, "check", "beta"), "plan.md", "Plan-approved: ")
        keys = sorted(set(re.findall(r"Plan-approved: ([0-9a-f]{12})", out)))
        self.assertTrue(keys, "the refusal names nothing to approve:\n" + out)
        return b, out, keys

    def record(self, b, keys, who, words="yes, keep both"):
        args = ["commit", "-q", "--allow-empty", "-m", "plan.md: approved"]
        for k in keys:
            args += ["-m", 'Plan-approved: %s %s: "%s"' % (k, who, words)]
        git(b, *args)


class AnyNameApproves(Clash):
    def test_a_yes_under_another_name_is_read(self):
        b, _, keys = self.asked()
        self.record(b, keys, "the reviewer")
        out = self.ok(self.lanes(b, "check", "beta"))
        self.assertIn("plan.md", out)


class TheAskNamesNoOne(Clash):
    def test_the_refusal_names_no_one_and_a_line_with_no_name_is_no_yes(self):
        b, out, keys = self.asked()
        self.assertRegex(out, r"Plan-approved: [0-9a-f]{12} <[^>]+>: ",
                         "the refusal does not show where the approver's name goes:\n" + out)
        args = ["commit", "-q", "--allow-empty", "-m", "plan.md: approved"]
        for k in keys:
            args += ["-m", 'Plan-approved: %s : "yes"' % k]
        git(b, *args)
        self.refused(self.lanes(b, "check", "beta"), "plan.md")


# --- places where a step must stop and say why -------------------------------------------------------

class WhereAStepMustStop(Lanes):
    def shims(self, **tools):
        """A folder of stand-in tools, put first on PATH. Each value is the script's body."""
        d = os.path.join(self.t, "shims-%d" % len(os.listdir(self.t)))
        os.makedirs(d)
        for name, body in tools.items():
            p = os.path.join(d, name)
            with open(p, "w") as f:
                f.write("#!/bin/sh\n" + body + "\n")
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        return d

    def lanes_with(self, cwd, shim_dir, *args):
        """lanes.sh after the open's fetch, with the stand-in tools first on PATH."""
        git(cwd, "fetch", "-q", "origin")
        env = dict(ENV, PATH=shim_dir + os.pathsep + ENV.get("PATH", ""))
        return run(cwd, [SH, "allostatik/scripts/lanes.sh"] + list(args), env=env)

    def dropped_change(self):
        """Lane alpha changes a plan.md line and is merged; the session lane changed the same line
        and settles the clash keeping only its own side. The check refuses it, naming "Unit B"."""
        self.commit_file(self.owner, PLAN, "# Plan\n\nLanes: in flight. Load: parked.\n")
        git(self.owner, "push", "-q", "origin", "main")
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, PLAN, "# Plan\n\nLanes: in Unit B. Load: parked.\n")
        self.push(a, "alpha")
        s = self.opened(self.clone("s"))
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight. Load: queued.\n")
        self.merge_pr("alpha")
        git(s, "fetch", "-q", "origin")
        run(s, ["git", "merge", "--no-edit", "origin/main"])           # clashes on plan.md
        write(s, PLAN, "# Plan\n\nLanes: in flight. Load: queued.\n")  # the session's side only
        git(s, "add", "-A"); git(s, "commit", "-q", "--no-edit")
        return s

    def test_with_shasum_gone_and_sha256sum_there_the_dropped_change_is_still_refused(self):
        s = self.dropped_change()
        real = shutil.which("shasum") or shutil.which("sha256sum")
        self.assertTrue(real, "this machine has no sha256 tool to stand in with")
        hasher = 'exec "%s" -a 256 "$@"' % real if real.endswith("shasum") and not real.endswith("sha256sum") else 'exec "%s" "$@"' % real
        d = self.shims(shasum="exit 127", sha256sum=hasher)
        out = self.refused(self.lanes_with(s, d, "check", "session"), "Unit B")
        self.assertNotIn("check session: passed", out)

    def test_with_no_sha256_tool_the_check_stops_and_never_says_passed(self):
        s = self.dropped_change()
        d = self.shims(shasum="exit 127", sha256sum="exit 127")
        out = self.refused(self.lanes_with(s, d, "check", "session"), "un-runnable")
        self.assertNotIn("check session: passed", out)

    def test_a_git_without_merge_tree_write_tree_stops_the_check(self):
        s = self.dropped_change()
        real = shutil.which("git")
        d = self.shims(git='for a in "$@"; do [ "$a" = "--write-tree" ] && exit 129; done\nexec "%s" "$@"' % real)
        out = self.refused(self.lanes_with(s, d, "check", "session"), "2.38", "un-runnable")
        self.assertNotIn("check session: passed", out)

    def test_a_rewrite_kept_over_the_parents_deletion_asks_the_user(self):
        self.commit_file(self.owner, PLAN, "# Plan\n\nLanes: in flight.\n\nLoad: parked.\n")
        git(self.owner, "push", "-q", "origin", "main")
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, PLAN, "# Plan\n\nLanes: in flight.\n")            # alpha deletes the paragraph
        self.push(a, "alpha")
        s = self.opened(self.clone("s"))
        self.commit_file(s, PLAN, "# Plan\n\nLanes: in flight.\n\nLoad: queued, says the session.\n")
        self.merge_pr("alpha")
        git(s, "fetch", "-q", "origin")
        code, out = run(s, ["git", "merge", "--no-edit", "origin/main"])
        self.assertNotEqual(code, 0, "git merged it cleanly, so this is not the case meant:\n" + out)
        write(s, PLAN, "# Plan\n\nLanes: in flight.\n\nLoad: queued, says the session.\n")   # its rewrite, kept
        git(s, "add", "-A"); git(s, "commit", "-q", "--no-edit")
        out = self.refused(self.lanes(s, "check", "session"), "the user", "Load: queued, says the session.")
        self.approve(s, out)
        self.ok(self.lanes(s, "check", "session"))

    def test_end_refuses_a_lane_its_check_refuses(self):
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.claimed("b", "beta", "beta-1")
        self.entry(b, "beta-1", "done")
        self.ok(self.end(b, "beta", "beta-1"))
        self.push(b, "beta")
        self.merge_pr("beta")                                   # alpha is now behind main
        self.entry(a, "alpha-1", "done")
        self.refused(self.lanes(a, "check", "alpha"), "behind")
        out = self.refused(self.end(a, "alpha", "alpha-1"), "behind", "end check")
        self.assertNotIn("ended alpha-1", self.lane_file(a, "alpha"))
        self.pull_parent(a)
        out = self.ok(self.end(a, "alpha", "alpha-1"))
        self.assertIn("ended alpha-1", out)
        self.assertIn("ended alpha-1 ", self.lane_file(a, "alpha"))

    def test_a_claim_under_a_held_sittings_name_is_refused_and_says_both_readings(self):
        self.ok(self.lanes(self.owner, "claim", "alpha", "alpha-1"))
        wt = self.folder("alpha-1")
        out = self.refused(self.lanes(self.owner, "claim", "alpha", "alpha-1"),
                           "If this session made that claim", "by path", "another session")
        self.assertIn(os.path.join(".claude", "worktrees", "alpha-1"), out)
        self.assertEqual(self.lane_file(wt, "alpha").count("claimed alpha-1 "), 1)
        inside = self.ok(self.lanes(wt, "claim", "alpha", "alpha-1"))        # in the folder itself: as before
        self.assertIn("work here", inside)

    def test_a_project_in_a_folder_inside_its_repository_is_stopped_at_once(self):
        top = os.path.join(self.t, "nested")
        git(self.t, "init", "-q", "-b", "main", top)
        app = os.path.join(top, "app")
        shutil.copytree(os.path.join(self.owner, "allostatik"), os.path.join(app, "allostatik"))
        write(top, ".gitignore", ".claude/worktrees/\n")
        write(app, "allostatik/session-ledger.md", "OPENED s11 2026-01-01 09:00\nCLOSED s11 2026-01-01 10:00\n")
        git(top, "add", "-A"); git(top, "commit", "-q", "-m", "a project in app/")
        bare = os.path.join(self.t, "nested.git")
        git(self.t, "init", "-q", "--bare", "-b", "main", bare)
        git(top, "remote", "add", "origin", bare); git(top, "push", "-q", "-u", "origin", "main")
        for args in (("next", "session"), ("claim", "session", "s12"), ("list",)):
            code, out = run(app, [SH, "allostatik/scripts/lanes.sh"] + list(args))
            self.assertNotEqual(code, 0, "%s ran in a nested project:\n%s" % (args[0], out))
            self.assertIn("top", out)
            self.assertNotIn("s1\n", out)
        self.assertFalse(os.path.exists(os.path.join(top, "allostatik")), "a stray allostatik/ was written at the top")
        self.assertFalse(os.path.exists(os.path.join(top, ".claude")), "a folder was made for a claim that should have stopped")

    def test_a_main_checkout_on_a_lanes_branch_is_told_to_switch_back(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "done")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.push(a, "alpha")
        self.merge_pr("alpha")
        c = self.owner
        git(c, "fetch", "-q", "origin")
        git(c, "checkout", "-q", "-B", "lane/alpha", "origin/lane/alpha")     # switched by hand
        out = self.refused(self.lanes(c, "claim", "alpha", "alpha-2"), "main", "switch")
        self.assertNotIn("git worktree remove", out)
        self.assertFalse(os.path.exists(self.folder("alpha-2")))

    def test_a_name_of_two_lines_is_refused_as_usage(self):
        code, out = self.lanes(self.owner, "claim", "alpha\nbeta", "alpha-1")
        self.assertEqual(code, 2, out)
        self.assertIn("usage", out)
        for raw in ("sed:", "awk:", "fatal:", "error:"):
            self.assertNotIn(raw, out)


# --- a copy that cannot see every lane ------------------------------------------------------------

class ACopyThatCannotSeeEveryLane(Lanes):
    """A copy made by git clone --single-branch, or by --depth 1, which implies it, follows main alone, so a
    fetch passes the other lanes by. Until 0.6.1 lanes.sh read that as no lane: list said none, next gave out
    a held lane's name and claim took it, while check passed and end closed. A copy whose lanes, or origin's
    branches, have their history cut short cannot say what is merged. In either, every step now stops with exit 2, changes nothing,
    and names the command that mends the copy. The cases run every step in both kinds of copy, and the mend
    as printed."""

    NARROW = "git remote set-branches --add origin '*'"
    STEPS = (["list"], ["next", "alpha"], ["claim", "alpha", "alpha-1"], ["claim", "beta", "beta-1"],
             ["resume", "alpha", "alpha-1.1"], ["end", "alpha", "alpha-1"], ["reopen", "alpha", "alpha-1"],
             ["release", "alpha", "owner", "gone"], ["check", "alpha"], ["child", "alpha", "gamma", "gamma-1"],
             ["merge", "gamma"])

    def copy(self, name, *how):
        """A session in a folder of its own, as clone() makes one, in a copy made as `how` says. From a URL:
        git ignores --depth for a plain path."""
        d = os.path.join(self.t, name)
        home = d + ".home"
        git(self.t, "clone", "-q", *how, "file://" + self.origin, home)
        git(home, "checkout", "-q", "--detach")
        git(home, "worktree", "add", "-q", d, "main")
        return d

    def stopped(self, result, mend):
        code, out = result
        self.assertEqual(code, 2, out)
        self.assertIn("Nothing changed", out)
        self.assertTrue(out.rstrip().endswith("run the step again: " + mend), out)
        return out

    def mend(self, cwd, out):
        """The command the stop printed, run as printed."""
        code, o = run(cwd, ["sh", "-c", out.rstrip().rsplit("run the step again: ", 1)[1]])
        self.assertEqual(code, 0, o)

    def untouched(self, d):
        self.assertEqual(git(d, "branch", "--show-current").strip(), "main")
        self.assertEqual(git(d, "branch", "--list", "lane/*").strip(), "")
        self.assertEqual(git(d, "status", "--porcelain").strip(), "")
        self.assertFalse(os.path.exists(os.path.join(d + ".home", ".claude", "worktrees")))

    def test_every_step_stops_in_a_single_branch_copy_and_its_mend_shows_the_held_lane(self):
        self.claimed("a", "alpha", "alpha-1")          # pushed, not merged, as a project's first lane is
        b = self.copy("b", "--single-branch")
        for args in self.STEPS:
            out = self.stopped(self.lanes(b, *args), self.NARROW + " && git fetch origin")
        self.untouched(b)
        self.mend(b, out)
        self.assertIn("alpha: held by alpha-1", self.ok(self.lanes(b, "list")))
        self.refused(self.lanes(b, "next", "alpha"), "held by alpha-1")
        self.refused(self.lanes(b, "claim", "alpha", "alpha-1"), "alpha-1 holds alpha already")

    def test_a_depth_1_copy_stops_and_its_mend_brings_every_branch_and_the_history(self):
        self.claimed("a", "alpha", "alpha-1")
        b = self.copy("b", "--depth", "1")
        for args in self.STEPS:
            out = self.stopped(self.lanes(b, *args), self.NARROW + " && git fetch --prune --unshallow origin")
        self.untouched(b)
        self.mend(b, out)
        self.assertEqual(git(b, "rev-parse", "--is-shallow-repository").strip(), "false")
        self.refused(self.lanes(b, "claim", "alpha", "alpha-1"), "alpha-1 holds alpha already")

    def test_a_shallow_copy_of_every_branch_stops_and_is_told_only_to_unshallow(self):
        self.claimed("a", "alpha", "alpha-1")
        b = self.copy("b", "--depth", "1", "--no-single-branch")
        for args in self.STEPS:
            out = self.stopped(self.lanes(b, *args), "git fetch --prune --unshallow origin")
        self.untouched(b)
        self.assertIn("cannot say what is merged", out)
        self.assertNotIn("set-branches", out)
        self.mend(b, out)
        out = self.ok(self.lanes(b, "list"))
        self.assertIn("alpha: held by alpha-1", out)
        self.assertNotIn("fatal:", out)

    def test_the_mend_works_where_a_deleted_branch_left_a_cut_short_commit(self):
        """A branch deleted on origin, and gone from it, leaves its cut-short commit in a shallow copy, where no
        fetch can deepen it, even under a local branch no lane is read through. The copy fetches as git does by
        default, so the deleted branch's ref stays until the mend prunes it. Then the copy runs."""
        self.commit_file(self.owner, "allostatik/plan.md", "# Plan\n\nA second line.\n")
        git(self.owner, "push", "-q", "origin", "main")
        a = self.claimed("a", "alpha", "alpha-1")
        b = self.copy("b", "--depth", "1", "--no-single-branch")
        git(b, "branch", "old", "origin/lane/alpha")
        git(a, "push", "-q", "origin", "--delete", "lane/alpha")
        git(self.origin, "gc", "-q", "--prune=now")
        git(b, "fetch", "-q", "origin")                   # as git fetches by default: the deleted branch's ref stays
        self.mend(b, self.stopped(self.lanes(b, "list"), "git fetch --prune --unshallow origin"))
        self.assertEqual(git(b, "rev-parse", "--is-shallow-repository").strip(), "true")   # alpha's commit stays cut short
        self.assertNotIn("fatal:", self.ok(self.lanes(b, "list")))
        self.ok(self.lanes(b, "next", "alpha"))

    def test_a_lane_held_again_after_its_merge_is_not_given_out(self):
        """main's copy of the lane file says its last sitting ended, and only the lane's branch says it is held again."""
        a = self.claimed("a", "alpha", "alpha-1")
        self.ok(self.end(a, "alpha", "alpha-1"))
        self.push(a, "alpha")
        self.merge_pr("alpha")
        self.claimed("a2", "alpha", "alpha-2")
        b = self.copy("b", "--single-branch")
        for args in (["next", "alpha"], ["claim", "alpha", "alpha-2"]):
            self.stopped(self.lanes(b, *args), self.NARROW + " && git fetch origin")
        self.untouched(b)

    def test_a_copy_that_names_its_branches_one_by_one_stops(self):
        """Its list cannot hold a lane made after it was written, so it would go blind again."""
        self.claimed("a", "alpha", "alpha-1")
        b = self.copy("b", "--single-branch")
        git(b, "remote", "set-branches", "--add", "origin", "lane/alpha")
        git(b, "fetch", "-q", "origin")
        for args in self.STEPS:
            self.stopped(self.lanes(b, *args), self.NARROW + " && git fetch origin")
        self.untouched(b)

    def test_end_and_check_stop_in_the_holders_own_copy_once_it_is_narrowed(self):
        """The lane's own sitting, in a copy that follows main alone: check would pass and end would close it."""
        a = self.claimed("a", "alpha", "alpha-1")
        self.commit_file(a, "allostatik/log/alpha-1-outcomes.md", "Session alpha-1 outcomes.\n")
        home = a + ".home"
        git(home, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main")
        git(home, "update-ref", "-d", "refs/remotes/origin/lane/alpha")
        for args in (["check", "alpha"], ["end", "alpha", "alpha-1"]):
            self.stopped(self.lanes(a, *args), self.NARROW + " && git fetch origin")
        self.assertNotIn("ended alpha-1", self.lane_file(a, "alpha"))

    def test_a_copy_set_up_as_the_guard_workflow_sets_it_up_runs_as_before(self):
        """actions/checkout, as allostatik-guard.yml runs it: git init, git remote add origin, then a fetch of every
        branch by its own refspec, at full depth (read from a run's log, 2026-12-31)."""
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "work")
        self.push(a, "alpha")
        g = os.path.join(self.t, "guard")
        git(self.t, "init", "-q", g)
        git(g, "remote", "add", "origin", "file://" + self.origin)
        git(g, "-c", "protocol.version=2", "fetch", "-q", "--no-tags", "--prune", "--no-recurse-submodules", "origin",
            "+refs/heads/*:refs/remotes/origin/*", "+refs/tags/*:refs/tags/*")
        git(g, "checkout", "-q", "-B", "lane/alpha", "refs/remotes/origin/lane/alpha")
        self.assertIn("check alpha: passed", self.ok(run(g, [SH, "allostatik/scripts/lanes.sh", "check", "alpha"])))

    def test_a_copy_with_no_origin_runs_as_before(self):
        d = os.path.join(self.t, "alone")
        git(self.t, "clone", "-q", self.origin, d)
        git(d, "remote", "remove", "origin")
        code, out = run(d, [SH, "allostatik/scripts/lanes.sh", "list"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("Nothing changed", out)


# --- workers under a lane -------------------------------------------------------------------------

TASK = "allostatik/tasks/a.md"


def task_file(state="queued", parent=None):
    """A task file, as allostatik/tasks/README.md says to write one: a header, then its sections.
    A claim sets state to claimed and, under a lane, names the lane on a parent line below it."""
    head = "---\nid: a\ntitle: Make a.txt say done.\nstate: %s\n" % state
    if parent:
        head += "parent: %s\n" % parent
    return (head + "touches: a.txt\n---\n\n## Objective\n\nMake a.txt say done.\n\n"
            "## Done looks like\n\n- `grep -q done a.txt` — it says done.\n\n## Where it stands\n")


class Workers(Lanes):
    """A queued task on main. Lane porter's sitting claims it for a worker of its own. The claim is
    two lines of the task file's header, written by hand as the lane routine's steps give them, so
    these cases need lanes.sh and a task file and no other script."""

    def setUp(self):
        super().setUp()
        c = self.owner
        write(c, "a.txt", "start\n"); write(c, "b.txt", "other\n")
        write(c, TASK, task_file())
        git(c, "add", "-A"); git(c, "commit", "-q", "-m", "a task, queued")
        git(c, "push", "-q", "origin", "main")
        self.p = self.claimed("p", "porter", "porter-1")
        self.commit_file(self.p, "b.txt", "the lane's own work\n")   # porter holds work main lacks
        self.push(self.p, "porter")

    def lane_claims(self):
        """porter's sitting claims task a on lane/porter and pushes it."""
        p = self.p
        self.commit_file(p, TASK, task_file("claimed", "porter"))
        self.push(p, "porter")
        return p

    def worker(self):
        """The worker, on task/a from lane/porter, does the work."""
        p = self.lane_claims()
        git(p, "checkout", "-q", "-b", "task/a")
        self.commit_file(p, "a.txt", "done\n")
        return p

    def merged_in_review(self):
        """The worker closes, its task in review, and porter's sitting merges its branch."""
        p = self.worker()
        self.commit_file(p, TASK, task_file("review", "porter"))
        git(p, "checkout", "-q", "lane/porter")
        git(p, "merge", "-q", "--no-ff", "-m", "merge task/a into lane/porter", "task/a")
        return p

    def test_list_shows_a_worker_until_it_is_merged_into_its_parent(self):
        p = self.worker()
        with open(os.path.join(p, TASK), "a") as f:
            f.write("\nQuestion for the user: keep a? Default: yes.\n")
        git(p, "commit", "-q", "-am", "question")
        git(p, "push", "-q", "-u", "origin", "task/a")
        out = self.ok(self.lanes(self.clone("c"), "list"))
        line = [l for l in out.splitlines() if l.startswith("a:")]
        self.assertTrue(line, out)
        self.assertIn("a worker on task/a, claimed; a child of porter", line[0])
        self.assertIn("Question for the user: keep a?", out)
        self.assertIn("a.txt", out)
        git(p, "checkout", "-q", "lane/porter")
        git(p, "merge", "-q", "--no-ff", "-m", "merge task/a", "task/a")
        self.push(p, "porter")
        out = self.ok(self.lanes(self.clone("d"), "list"))
        self.assertFalse([l for l in out.splitlines() if l.startswith("a:")], out)

    def test_a_live_worker_blocks_its_lanes_end_and_its_end_check(self):
        p = self.lane_claims()
        self.refused(self.end(p, "porter", "porter-1"), "still has a live worker: a", "release")
        self.assertNotIn("ended porter-1", self.lane_file(p, "porter"))
        out = self.refused(self.lanes(p, "check", "porter"), "still has a live worker: a", "release")
        # The refusal says how the worker is merged in steps any project can take, and names no
        # script a project may not have placed.
        self.assertIn("git merge --no-ff <the commit you verified>", out)
        self.assertNotIn("tasks.py", out)

    def test_a_merged_worker_still_in_review_blocks_until_its_task_is_done(self):
        p = self.merged_in_review()
        self.refused(self.lanes(p, "check", "porter"), "still has a live worker: a")
        self.commit_file(p, TASK, task_file("done", "porter"))
        self.ok(self.lanes(p, "check", "porter"))

    def test_a_done_worker_does_not_block_the_end(self):
        p = self.merged_in_review()
        self.commit_file(p, TASK, task_file("done", "porter"))
        self.ok(self.end(p, "porter", "porter-1"))
        self.assertIn("ended porter-1 ", self.lane_file(p, "porter"))

    def test_a_workers_unpushed_branch_reads_ok_at_the_clean_start_while_its_task_is_live(self):
        p = self.worker()
        self.commit_file(p, TASK, task_file("review", "porter"))        # the worker closes, on task/a
        git(p, "checkout", "-q", "lane/porter")
        out = self.ok(self.state(p))
        self.assertIn("task a, review", out)                             # a worker waiting on its merge, not dirt
        git(p, "checkout", "-q", "task/a")
        self.commit_file(p, TASK, task_file("queued"))                   # no live worker's branch any more
        git(p, "checkout", "-q", "lane/porter")
        code, out = self.state(p)
        self.assertEqual(code, 1, out)
        self.assertIn("task/a", out)

    def test_a_task_files_body_is_not_its_header(self):
        c = self.owner                        # a queued task whose body quotes a claim, in a fence
        self.commit_file(c, TASK, task_file() + "\n```\nstate: claimed\nparent: porter\n```\n")
        git(c, "push", "-q", "origin", "main")
        self.pull_parent(self.p)
        self.ok(self.lanes(self.p, "check", "porter"))     # no live worker: only the header is read

    def test_a_merged_childs_entries_are_its_parents_own_and_not_arrivals(self):
        a = self.p
        d = self.clone("d")
        self.ok(self.lanes(d, "child", "porter", "porter-docs", "porter-docs-1"))
        self.entry(d, "porter-docs-1", "child-note")
        self.ok(self.end(d, "porter-docs", "porter-docs-1"))
        self.ok(self.lanes(d, "merge", "porter-docs"))
        self.assertEqual(git(d, "branch", "--show-current").strip(), "lane/porter-docs")   # back on its own branch
        git(d, "push", "-q", "origin", "lane/porter")
        git(a, "fetch", "-q", "origin"); git(a, "merge", "-q", "--no-edit", "origin/lane/porter")
        out = self.ok(self.lanes(a, "check", "porter"))
        self.assertNotIn("porter-docs-1-child-note", out.split("arrived from other lanes")[1].split("lanes in flight")[0])


# --- what the clean start, state-check.sh, reads of lanes --------------------------------------------

class CleanStartKnowsLanes(Lanes):
    def dirty(self, cwd):
        code, out = self.state(cwd)
        self.assertEqual(code, 1, out)
        self.assertIn("DIRTY", out)
        return out

    def test_claimed_worktree_reads_ok(self):
        c = self.owner
        self.ok(self.state(c))
        wt = os.path.join(self.t, "wt")
        git(c, "worktree", "add", "-q", "--detach", wt, "origin/main")
        self.ok(self.lanes(wt, "claim", "alpha", "alpha-1"))
        self.push(wt, "alpha")                                # one cause: the worktree alone
        self.assertIn("alpha", self.ok(self.state(c)))

    def test_claimed_unpushed_branch_reads_ok(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "alpha", "alpha-1"))   # one cause: the unpushed branch alone
        git(c, "checkout", "-q", "main")
        self.assertIn("alpha", self.ok(self.state(c)))

    def test_unclaimed_worktree_reads_dirty(self):
        c = self.owner
        git(c, "worktree", "add", "-q", "--detach", os.path.join(self.t, "wt"), "origin/main")
        self.dirty(c)

    def test_main_folder_on_a_lane_beside_a_stray_worktree_reads_dirty(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "alpha", "alpha-1"))
        self.push(c, "alpha")
        stray = os.path.join(self.t, "stray")
        git(c, "worktree", "add", "-q", "--detach", stray, "origin/main")
        self.assertIn("stray", self.dirty(c))


class CleanStartSeesEveryWorktree(Lanes):
    def lane_worktree(self):
        c = self.owner
        wt = os.path.join(self.t, "wt")
        git(c, "worktree", "add", "-q", "--detach", wt, "origin/main")
        self.ok(self.lanes(wt, "claim", "alpha", "alpha-1"))
        self.push(wt, "alpha")
        return c, wt

    def dirty(self, cwd, *names):
        code, out = self.state(cwd)
        self.assertEqual(code, 1, out)
        for n in ("DIRTY",) + names:
            self.assertIn(n, out)

    def test_dirty_main_folder_read_from_a_lane_worktree(self):
        c, wt = self.lane_worktree()
        write(c, PLAN, "# Plan\n\nuncommitted in the main folder\n")
        self.dirty(wt, "uncommitted")

    def test_dirty_lane_worktree_read_from_the_main_folder(self):
        c, wt = self.lane_worktree()                         # a held lane's work in flight
        write(wt, PLAN, "# Plan\n\nuncommitted in the lane's worktree\n")
        out = self.ok(self.state(c))
        self.assertIn("uncommitted", out)
        self.assertIn("wt", out)

    def test_half_merged_lane_worktree_read_from_the_main_folder(self):
        c, wt = self.lane_worktree()
        self.commit_file(wt, PLAN, "# Plan\n\nthe lane's line\n")
        self.commit_file(c, PLAN, "# Plan\n\nmain's line\n")
        git(c, "push", "-q", "origin", "main")
        git(wt, "fetch", "-q", "origin")
        run(wt, ["git", "merge", "--no-edit", "origin/main"])     # stops at the clash
        out = self.ok(self.state(c))                          # a held lane's work in flight
        self.assertIn("MERGE_HEAD", out)
        self.assertIn("wt", out)


class ClaimFromTheNewerCopy(Lanes):
    def test_released_on_the_remote_with_unpushed_work_here_reads_dirty(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.entry(a, "alpha-1", "unpushed")
        git(a, "checkout", "-q", "main")
        c = self.owner
        self.ok(self.lanes(c, "release", "alpha", "owner", "died"))
        git(c, "push", "-q", "origin", "lane/alpha")
        git(c, "checkout", "-q", "main")
        git(a, "fetch", "-q", "origin")
        code, out = self.state(a)
        self.assertEqual(code, 1, out)
        self.assertIn("released", out)
        self.assertIn("lane/alpha", out)

    def test_claim_not_yet_on_the_remote_still_reads_ok(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "alpha", "alpha-1"))
        git(c, "checkout", "-q", "main")
        self.assertIn("alpha", self.ok(self.state(c)))


class SurfaceBranchesAndFinishedLanes(Lanes):
    def test_own_surface_branch_with_nothing_of_its_own_reads_ok(self):
        c = self.owner
        git(c, "checkout", "-q", "-b", "claude/fix-thing")
        self.assertIn("claims", self.ok(self.state(c)))

    def test_own_surface_branch_with_its_own_commit_reads_dirty(self):
        c = self.owner
        git(c, "checkout", "-q", "-b", "claude/fix-thing")
        self.commit_file(c, "allostatik/x.md", "x\n")
        code, out = self.state(c)
        self.assertEqual(code, 1, out)

    def test_surface_worktree_reads_ok_from_itself_and_dirty_from_main(self):
        c = self.owner
        wt = os.path.join(self.t, "wt")
        git(c, "worktree", "add", "-q", "-b", "worktree-foo", wt, "origin/main")
        self.ok(self.state(wt))
        code, out = self.state(c)
        self.assertEqual(code, 1, out)                       # a stray worktree reads DIRTY

    def test_claim_removes_the_surface_branch(self):
        c = self.owner
        wt = os.path.join(self.t, "wt")
        git(c, "worktree", "add", "-q", "-b", "worktree-foo", wt, "origin/main")
        self.ok(self.lanes(wt, "claim", "foo", "foo-1"))
        self.push(wt, "foo")
        self.assertNotIn("worktree-foo", git(c, "branch", "--list"))
        self.ok(self.state(c))

    def test_worker_on_worktree_branch_reads_ok(self):
        c = self.owner
        wt = os.path.join(self.t, "wt")
        git(c, "worktree", "add", "-q", "-b", "worktree-t1", wt, "origin/main")
        self.commit_file(wt, "allostatik/tasks/t1.md", "---\nid: t1\nstate: claimed\n---\n")
        self.assertIn("t1", self.ok(self.state(c)))

    def test_finished_lane_with_its_branch_deleted_reads_ok(self):
        a = self.clone("a", own_folder=False)                 # the main checkout
        self.ok(self.lanes(a, "claim", "alpha", "alpha-1"))
        f = os.path.join(a, ".claude", "worktrees", "alpha-1")
        self.entry(f, "alpha-1", "done")
        self.ok(self.end(f, "alpha", "alpha-1"))
        self.push(f, "alpha")
        self.merge_pr("alpha")
        git(self.owner, "push", "-q", "origin", "--delete", "lane/alpha")
        git(a, "worktree", "remove", f)                       # the close removes its folder
        git(a, "fetch", "-q", "--prune", "origin")
        git(a, "merge", "-q", "--ff-only", "origin/main")
        self.ok(self.state(a))


class BehindIsNamed(Lanes):
    def behind(self):
        self.commit_file(self.owner, "allostatik/merged.md", "a pull request merged\n")
        git(self.owner, "push", "-q", "origin", "main")

    def test_main_behind_reads_dirty_named_behind(self):
        c = self.clone("c", own_folder=False)                 # the main checkout the open fast-forwards
        self.behind()
        git(c, "fetch", "-q", "origin")
        code, out = self.state(c)
        self.assertEqual(code, 1, out)
        self.assertIn("behind", out)
        git(c, "merge", "-q", "--ff-only", "origin/main")       # what the open does
        self.ok(self.state(c))

    def test_unused_main_behind_in_a_lane_clone_reads_ok(self):
        a = self.claimed("a", "alpha", "alpha-1")
        self.behind()
        git(a, "fetch", "-q", "origin")
        out = self.ok(self.state(a))
        self.assertIn("behind", out)


class FoldersReadByTheirClaim(Lanes):
    """A held lane's folder is work in flight; an ended lane's folder is still dirt."""

    def two_sessions(self):
        c = self.owner
        self.ok(self.lanes(c, "claim", "session", "s9"))
        self.ok(self.lanes(c, "claim", "alpha", "alpha-1"))
        s9 = os.path.join(c, ".claude", "worktrees", "s9")
        al = os.path.join(c, ".claude", "worktrees", "alpha-1")
        self.push(s9, "session"); self.push(al, "alpha")
        return c, s9, al

    def test_another_sessions_unsaved_work_does_not_stop_an_open(self):
        c, s9, al = self.two_sessions()
        write(s9, PLAN, "# Plan\n\ns9, mid-work\n")
        out = self.ok(self.state(al))
        self.assertIn("uncommitted", out)
        self.assertIn("session", out)
        self.ok(self.state(c))

    def test_an_ended_lanes_folder_with_unsaved_work_is_dirt(self):
        c, s9, al = self.two_sessions()
        self.ok(self.end(s9, "session", "s9"))
        self.push(s9, "session")
        write(s9, PLAN, "# Plan\n\nleft behind\n")
        code, out = self.state(al)
        self.assertEqual(code, 1, out)
        self.assertIn("uncommitted", out)

    def test_the_folder_running_the_check_is_judged_as_before(self):
        c, s9, al = self.two_sessions()
        write(s9, PLAN, "# Plan\n\ns9, mid-work\n")
        code, out = self.state(s9)
        self.assertEqual(code, 1, out)


# --- the script's own words ----------------------------------------------------------------------

def printed_lines():
    """lanes.sh's lines that are not comments, each without its trailing comment. A comment line
    starts with '#'; a trailing comment is written after two or more spaces: 'code   # why'."""
    out = []
    with open(LANES_SH) as f:
        for n, line in enumerate(f, 1):
            if line.lstrip().startswith("#"):
                continue
            out.append((n, re.sub(r"\s{2,}#\s.*$", "", line.rstrip("\n"))))
    return out


class WhatTheScriptPrints(unittest.TestCase):
    def test_it_cites_no_session_or_decision_by_number_and_calls_the_user_no_he(self):
        """The script is shown whole to the user who turns lanes on, and what it prints is read in
        every project. Neither holds a note from the project it was written in, as "(s12)" or
        "(d34)", and what it prints calls the user neither he, his nor him."""
        cite = re.compile(r"\((?:s|d|#)[0-9]+[,)]|[,;] s[0-9]+\)")
        he = re.compile(r"\b(?:he|his|him)\b")
        with open(LANES_SH) as f:
            hits = ["%d: %s" % (n, line.strip()[:110]) for n, line in enumerate(f, 1) if cite.search(line)]
        hits += ["%d: %s" % (n, text.strip()[:110]) for n, text in printed_lines() if he.search(text)]
        self.assertEqual(hits, [], "lanes.sh holds another project's words on %d line(s):\n%s"
                         % (len(hits), "\n".join(hits)))


# --- how the cases are run ----------------------------------------------------------------------
# One after another the cases take many minutes, nearly all of it waiting on git. Each case
# plants its own project under its own temporary folder and shares nothing with another, so they
# run side by side. Each gets a process of its own, so one case cannot change another's folder or
# environment, and a case whose process dies is counted as an error instead of going missing. A
# case is counted only when its own process reports it ran, and every failure is printed in full,
# in the order unittest runs the cases.

MARK = "LANES-CASE-RESULT "


def _case_ids(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            for i in _case_ids(t):
                yield i
        else:
            yield t.id().split(".", 1)[1]        # "__main__.Class.test" -> "Class.test"


def _run_one(case_id):
    """The child: run one case and print its result as one line of JSON."""
    import json, sys
    res = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromName(case_id, sys.modules[__name__]).run(res)
    print(MARK + json.dumps({"ran": res.testsRun, "skipped": len(res.skipped),
                             "FAIL": [[str(t), tb] for t, tb in res.failures],
                             "ERROR": [[str(t), tb] for t, tb in res.errors]}))
    return 0 if res.wasSuccessful() and res.testsRun else 1


def _spawn(case_id):
    """The parent's side of one case: start its process and read its result. Anything but a
    result that agrees with the exit code is an error, with what the process printed."""
    import json, sys
    try:
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "--case", case_id],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        code, out = p.returncode, p.stdout
    except Exception as e:                       # the process could not be started at all
        code, out = None, "%s: %s" % (type(e).__name__, e)
    last = out.rstrip("\n").rsplit("\n", 1)[-1]
    r = None
    if last.startswith(MARK):
        try:
            r = json.loads(last[len(MARK):])
        except ValueError:
            r = None
    clean = r is not None and not r["FAIL"] and not r["ERROR"] and r["ran"] == 1
    if r is None or clean != (code == 0):
        return {"ran": 1, "skipped": 0, "FAIL": [], "ERROR": [[
            "%s (its process)" % case_id,
            "The case's process ended with exit %s and no result that agrees with it. It printed:\n%s" % (code, out)]]}
    return r


def _run_all():
    import sys, time
    from concurrent.futures import ThreadPoolExecutor
    ids = list(_case_ids(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])))
    try:
        jobs = max(1, int(os.environ.get("LANES_JOBS") or os.cpu_count() or 1))
    except ValueError:
        sys.stderr.write("LANES_JOBS must be a whole number; got %r\n" % os.environ["LANES_JOBS"])
        return 2
    t = time.time()
    with ThreadPoolExecutor(max_workers=jobs) as pool:     # the threads only wait on the processes
        results = list(pool.map(_spawn, ids))
    took = time.time() - t
    w = sys.stderr.write
    for kind in ("ERROR", "FAIL"):
        for r in results:
            for name, tb in r[kind]:
                w("%s\n%s: %s\n%s\n%s\n" % ("=" * 70, kind, name, "-" * 70, tb))
    ran = sum(r["ran"] for r in results)
    fails = sum(len(r["FAIL"]) for r in results)
    errors = sum(len(r["ERROR"]) for r in results)
    skipped = sum(r["skipped"] for r in results)
    w("%s\nRan %d test%s in %.3fs\n\n" % ("-" * 70, ran, "" if ran == 1 else "s", took))
    notes = [n for n in ("failures=%d" % fails if fails else "", "errors=%d" % errors if errors else "",
                         "skipped=%d" % skipped if skipped else "") if n]
    bad = fails or errors or ran != len(ids)
    if ran != len(ids):
        notes.append("%d of %d cases ran" % (ran, len(ids)))
    w(("FAILED" if bad else "OK") + (" (%s)" % ", ".join(notes) if notes else "") + "\n")
    return 1 if bad else 0


def _git_too_old():
    """What to say when this git cannot run the end check, or None."""
    version = subprocess.run(["git", "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             universal_newlines=True).stdout.strip()
    m = re.search(r"(\d+)\.(\d+)", version)
    if m and (int(m.group(1)), int(m.group(2))) >= (2, 38):
        return None
    return "test_lanes: needs git 2.38 or newer for `git merge-tree --write-tree`; this is " + (version or "no git")


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "--case":
        sys.exit(_run_one(sys.argv[2]))
    old = _git_too_old()
    if old:
        print(old)
        sys.exit(125)
    if len(sys.argv) > 1:
        unittest.main()
    sys.exit(_run_all())
