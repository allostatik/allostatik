#!/bin/sh
# test-lane-steps.sh — the lane routine's two sections for a worker, "A worker's steps" and
# "Merging a worker's work", run as the routine writes them (0.4.0). The routine gives a project
# hand steps where it has no tasks.py: plain git commands, which only running them can check.
# This runs each command the two sections give, in a made-up project with lanes on, against the
# copies that ship: templates/lanes/allostatik/scripts/lanes.sh and workflow-lanes.md, and the
# template's check-entries.sh and state-check.sh, which lanes.sh's end check and the clean start run.
#
# The project is built as a real one is: init.sh places the boilerplate, and the two lane files
# and the two .gitignore lines are added as LANES.md's steps 4 and 5 add them. Four tasks are
# written by hand, as allostatik/tasks/README.md says to. A worker takes the first from claim to
# merge; the other three stray, reword their finish line, and miss or clash, and each is caught by
# the check the routine names for it.
#
# Every command is read from the lane routine before it is run: a command the routine no longer
# gives, as written here, fails by name, so the two cannot drift apart unseen.
# POSIX sh; needs git. Run: sh scripts/test-lane-steps.sh
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SH=${SH:-sh}
LN=$ROOT/templates/lanes          # what a project takes when it turns lanes on
LR=$LN/allostatik/workflow-lanes.md
BASE=$(mktemp -d); trap 'rm -rf "$BASE"' EXIT INT TERM HUP
export HOME=$BASE/home GIT_CONFIG_NOSYSTEM=1; unset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT; mkdir -p "$HOME"   # hermetic: no system, user or environment git config
git config --global user.name T; git config --global user.email t@example.invalid
git config --global init.defaultBranch main; git config --global commit.gpgsign false
git config --global protocol.file.allow always
export GIT_MERGE_AUTOEDIT=no   # a merge takes its own message and opens no editor, so each merge runs as the routine writes it
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok    %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$*"; }
# is GOT WANT NAME: one step's result against what the routine says it is
is() { if [ "$1" = "$2" ]; then ok "$3"; else bad "$3: wanted [$2], got [$1]"; fi; }

# --- The commands, as the lane routine gives them. <id> is the task, <name> the lane, <parent> the
# parent's branch and <tmp> the throwaway folder; fill puts this run's names in.
C_PUSH_LANE='git push origin lane/<name>'
C_ADD='git worktree add --no-track -b task/<id> ../<id> lane/<name>'
C_BRANCH='git branch --show-current'
C_STATUS='git status --short'
C_MOVED='git fetch origin && git diff --name-only HEAD...origin/<parent>'
C_PUSH_TASK='git push -u origin task/<id>'
C_PULL='git fetch origin && git merge origin/<parent>'
C_ABORT='git merge --abort'
C_OWN='git diff --name-only origin/<parent>...HEAD'
C_INSIDE='git diff --name-only --no-renames <parent>...task/<id>'
C_TOUCHES='git show <parent>:allostatik/tasks/<id>.md'
C_LINE="git show <parent>:allostatik/tasks/<id>.md | awk '/^## /{f=(\$0==\"## Done looks like\")} f && /^- \`/'"
C_TRIAL='git worktree add --detach <tmp> <parent>'
C_TRIAL_MERGE='git -C <tmp> merge --no-ff --no-edit task/<id>'
C_TRIAL_GONE='git worktree remove --force <tmp>'
C_MERGE='git merge --no-ff task/<id>'
C_FOLDER_GONE='git worktree remove ../<id>'
C_READ=$(grep -o "awk '[^']*' allostatik/workflow-lanes.md" "$LR" 2>/dev/null | head -n 1)
[ -f "$LR" ] && ok "the lane routine ships at templates/lanes/allostatik/workflow-lanes.md" || bad "no lane routine at $LR: nothing below can be read from it"
missing=''
for c in "$C_PUSH_LANE" "$C_ADD" "$C_BRANCH" "$C_STATUS" "$C_MOVED" "$C_PUSH_TASK" "$C_PULL" "$C_ABORT" "$C_OWN" \
         "$C_INSIDE" "$C_TOUCHES" "$C_LINE" "$C_TRIAL" "$C_TRIAL_MERGE" "$C_TRIAL_GONE" "$C_MERGE" "$C_FOLDER_GONE"; do
  grep -qF -- "\`$c\`" "$LR" 2>/dev/null || { missing="$missing x"; bad "the lane routine no longer gives this command as written here: $c"; }
done
[ -z "$missing" ] && ok "the lane routine gives each of the 17 commands this test runs, word for word"
[ -n "$C_READ" ] && ok "the lane routine gives a worker the command that prints its section" || bad "the lane routine gives no awk command that reads allostatik/workflow-lanes.md"
M=$BASE/trial   # <tmp>: outside the project, as the routine asks
fill() { printf '%s' "$1" | sed "s|<id>|$ID|g; s|<name>|alpha|g; s|<parent>|lane/alpha|g; s|<tmp>|$M|g"; }
# run FOLDER COMMAND: the command, with this run's names in, run in FOLDER; its output is kept in $out
run() { out=$( cd "$1" && eval "$(fill "$2")" 2>&1 ); }
# line_of REF: the second check's command for one copy of the task file. The routine gives it for
# the parent, and says to run it again with task/<id> in place of <parent>.
line_of() { ( cd "$S" && eval "$(printf '%s' "$C_LINE" | sed "s|<id>|$ID|g; s|<parent>|$1|g")" 2>&1 ); }

# --- The project: a fresh install, lanes turned on, four tasks, pushed.
P=$BASE/proj; mkdir -p "$P"
git init -q --bare "$BASE/origin.git"
$SH "$ROOT/init.sh" "$P" >/dev/null 2>&1 || bad "init.sh could not place the boilerplate"
mkdir -p "$P/allostatik/scripts" && cp "$LN/allostatik/scripts/lanes.sh" "$P/allostatik/scripts/lanes.sh" 2>/dev/null && cp "$LR" "$P/allostatik/workflow-lanes.md" 2>/dev/null \
  || bad "could not place the two lane files from templates/lanes"
printf '.claude/worktrees/\n.handoff-*.md\n' >> "$P/.gitignore"
task() {  # task ID TOUCHES CHECK: a task file, as allostatik/tasks/README.md says to write one
  printf -- '---\nid: %s\ntitle: Make the file say done.\nstate: queued\ntouches: %s\n---\n\n## Objective\n\nMake the file say done.\n\n## Done looks like\n\n- `%s` — it says done.\n\n## Where it stands\n' \
    "$1" "$2" "$3" > "$P/allostatik/tasks/$1.md"
}
task t1 a.txt 'grep -q done a.txt'; task t2 c.txt 'grep -q done c.txt'; task t3 c.txt 'grep -q done c.txt'; task t4 c.txt 'grep -q done c.txt'
echo start > "$P/a.txt"; echo other > "$P/b.txt"; echo third > "$P/c.txt"
( cd "$P" && git init -q && git add -A && git commit -q -m "a fresh install, lanes on, four tasks" \
  && git remote add origin "$BASE/origin.git" && git push -q -u origin main ) >/dev/null 2>&1 || bad "could not commit and push the project"
( cd "$P" && $SH allostatik/scripts/check-entries.sh stamps ) >/dev/null 2>&1 && ok "the project's stamps pass with the two lane files read" || bad "stamps fails on the project this test built"
# header FILE KEY VALUE: set one line of a task file's header
header() { sed "s|^$2: .*|$2: $3|" "$1" > "$1.new" && mv "$1.new" "$1"; }
# claimed FILE: the claim, as step 1 writes it: state claimed, and the parent lane's name under it
claimed() { awk '/^state: / && !d { print "state: claimed"; print "parent: alpha"; d = 1; next } { print }' "$1" > "$1.new" && mv "$1.new" "$1"; }

( cd "$P" && git fetch -q origin && $SH allostatik/scripts/lanes.sh claim alpha alpha-1 ) >/dev/null 2>&1
S=$P/.claude/worktrees/alpha-1   # the sitting's own folder, which the claim makes
[ -d "$S" ] && is "$(git -C "$S" branch --show-current)" "lane/alpha" "the sitting: lanes.sh claim alpha alpha-1 makes its folder, on lane/alpha" || bad "lanes.sh claim made no folder for the sitting: nothing below can run"
git -C "$S" push -q -u origin lane/alpha 2>/dev/null

# clean_start: the open's clean-start check, run in the main checkout as every session's open runs it.
# seen PATTERN: 1 when its one line matches, else 0. A worker's folder is a task's, and never dirt.
clean_start() { out=$( cd "$P" && $SH allostatik/scripts/state-check.sh 2>&1 ); }
seen() { printf '%s\n' "$out" | grep -c -- "$1"; }

# --- A worker's steps
ID=t1; W=$P/.claude/worktrees/t1
claimed "$S/allostatik/tasks/t1.md"; git -C "$S" commit -q -am "claim t1"
run "$S" "$C_PUSH_LANE"; is $? 0 "1 Claim: the claim is pushed with the lane"
run "$S" "$C_ADD"; is $? 0 "1 Claim: the worker's folder is made beside the sitting's own, on task/t1"
is "$(git -C "$P" status --short)" "" "1 Claim: the worker's folder is no dirt in the main checkout"
is "$(git -C "$W" rev-parse HEAD)" "$(git -C "$S" rev-parse HEAD)" "1 Claim: the worker's branch starts at the claim"
clean_start; is "$? $(seen '^OK .*task t1, claimed, in worktree .*/\.claude/worktrees/t1')" "0 1" "1 Claim: the clean start reads the worker's folder as task t1's, claimed, and not as dirt"
run "$W" "$C_BRANCH"; is "$out" "task/t1" "2 Start: the branch is task/t1"
run "$W" "$C_STATUS"; is "$out" "" "2 Start: the folder is clean"
is "$(sed -n 's/^state: //p' "$W/allostatik/tasks/t1.md")" "claimed" "2 Start: the header reads state: claimed"
run "$W" "$C_MOVED"; is "$out" "" "2 Start: the parent changed nothing since the branch left it"
echo done > "$W/a.txt"; git -C "$W" commit -q -am "t1 work"
printf '\nQuestion for the user: keep the old line? Options: keep, drop. Default: drop.\n' >> "$W/allostatik/tasks/t1.md"
git -C "$W" commit -q -am "t1 question"
run "$W" "$C_PUSH_TASK"; is $? 0 "3 Work: a finished part is pushed"
echo "the lane's own work" > "$S/b.txt"; git -C "$S" commit -q -am "lane work"; git -C "$S" push -q origin lane/alpha 2>/dev/null
is "$( cd "$P" && git fetch -q origin && $SH allostatik/scripts/lanes.sh list | grep -c 'Question for the user: keep the old line' )" 1 "4 A question: the next open's list shows it"
run "$W" "$C_MOVED"; is "$out" "b.txt" "2 Start, for a later worker: the parent's change since is listed"
run "$W" "$C_PULL"; is $? 0 "6 Close: the parent is pulled by merge"
run "$W" "$C_OWN"; is "$(printf '%s' "$out" | tr '\n' ' ')" "a.txt allostatik/tasks/t1.md" "6 Close: the branch changed its task file and what touches names, and no more"
( cd "$W" && sh -c 'grep -q done a.txt' ); is $? 0 "6 Close: the check exits 0 from the folder's root"
printf '\n## Integration note\n\nGoal: a says done.\nVerified: 1 check passed.\nSplit: one worker, not split.\n\n### What changed\n\na.txt.\n\n### What I did not do\n\nNothing.\n\n### My doubts\n\nNothing.\n' >> "$W/allostatik/tasks/t1.md"
header "$W/allostatik/tasks/t1.md" state review
git -C "$W" commit -q -am "t1 closed"; git -C "$W" push -q origin task/t1 2>/dev/null
is "$( cd "$P" && git fetch -q origin && $SH allostatik/scripts/lanes.sh list | grep -c 'a worker on task/t1, review; a child of alpha' )" 1 "6 Close: the list shows the worker in review, under its parent"
clean_start; is "$? $(seen '^OK .*task t1, review, in worktree .*/\.claude/worktrees/t1')" "0 1" "6 Close: the clean start reads a worker in review as waiting for its merge"

# --- Merging a worker's work
git -C "$S" fetch -q origin
( cd "$S" && $SH allostatik/scripts/lanes.sh check alpha ) >/dev/null 2>&1; is $? 1 "the lane's end check refuses a lane with a worker not yet done"
run "$S" "$C_INSIDE"; is "$(printf '%s' "$out" | tr '\n' ' ')" "a.txt allostatik/tasks/t1.md" "1 Verify, inside its files: the branch's changes are listed"
run "$S" "$C_TOUCHES"; is "$(printf '%s\n' "$out" | sed -n 's/^touches: //p')" "a.txt" "1 Verify, inside its files: touches is read from the parent's copy"
is "$(line_of lane/alpha | grep -c '^- `')" 1 "1 Verify, finish line left alone: the command prints the parent's finish line"
is "$(line_of task/t1)" "$(line_of lane/alpha)" "1 Verify, finish line left alone: the branch's is the parent's, line for line"
before=$(git -C "$S" rev-parse lane/alpha task/t1 | tr '\n' ' ')
run "$S" "$C_TRIAL"; is $? 0 "1 Verify, merged result: a throwaway folder at the parent's commit"
run "$S" "$C_TRIAL_MERGE"; is $? 0 "1 Verify, merged result: the branch merges there"
is "$(git -C "$S" rev-parse lane/alpha task/t1 | tr '\n' ' ')" "$before" "1 Verify, merged result: no branch moved"
( cd "$M" && sh -c 'grep -q done a.txt' ); is $? 0 "1 Verify, merged result: the check exits 0 there"
run "$S" "$C_TRIAL_GONE"; is "$?$( [ -e "$M" ] && echo ' still there')" 0 "1 Verify, merged result: the throwaway folder is removed"
run "$S" "$C_MERGE"; is $? 0 "2 Merge: the branch is merged, by a merge commit"
is "$(git -C "$S" log -1 --format=%P | wc -w | tr -d ' ')" 2 "2 Merge: the merge commit keeps the worker's commits"
header "$S/allostatik/tasks/t1.md" state done; git -C "$S" commit -q -am "t1 done"
run "$S" "$C_FOLDER_GONE"; is "$?$( [ -e "$W" ] && echo ' still there')" 0 "3 Done: the worker's folder is removed"
is "$(git -C "$S" branch --list task/t1 | tr -d ' ')" "task/t1" "3 Done: the worker's branch stays"
clean_start; is "$? $(seen 'task t1')" "0 0" "3 Done: the clean start no longer names the worker, and its branch left behind is no dirt"
git -C "$S" merge -q --no-edit origin/main 2>/dev/null
( cd "$S" && $SH allostatik/scripts/lanes.sh check alpha ) >/dev/null 2>&1; is $? 0 "3 Done: the lane's end check passes once the task reads done"

# --- Three workers that go wrong, each caught by the check the routine names for it
for ID in t2 t3 t4; do claimed "$S/allostatik/tasks/$ID.md"; git -C "$S" commit -q -am "claim $ID"; run "$S" "$C_ADD"; done
W2=$P/.claude/worktrees/t2; W3=$P/.claude/worktrees/t3; W4=$P/.claude/worktrees/t4
ID=t2; echo done > "$W2/c.txt"; echo sneaky > "$W2/b.txt"; git -C "$W2" commit -q -am "t2"
run "$S" "$C_INSIDE"; is "$(printf '%s\n' "$out" | grep -c '^b.txt$')" 1 "a branch that strays: the first check lists the file outside touches"
ID=t3; sed 's/grep -q done c.txt/true/' "$W3/allostatik/tasks/t3.md" > "$W3/x" && mv "$W3/x" "$W3/allostatik/tasks/t3.md"; git -C "$W3" commit -q -am "t3"
is "$( [ "$(line_of task/t3)" = "$(line_of lane/alpha)" ] && echo same || echo differs )" differs "a reworded finish line: the second check's two lists differ"
# A heading slipped in above a check takes it out of the finish line with no list item changed: a
# diff of changed items prints nothing there, and the two lists still differ.
ID=t2; awk '{ print } /^## Done looks like$/ { print ""; print "## Aside" }' "$W2/allostatik/tasks/t2.md" > "$W2/x" && mv "$W2/x" "$W2/allostatik/tasks/t2.md"; git -C "$W2" commit -q -am "t2 slips a heading in"
is "$( cd "$S" && git diff lane/alpha task/t2 -- allostatik/tasks/t2.md | grep -c '^[-+]- `' )" 0 "a check moved out from under its heading: no list item changed"
is "$( [ "$(line_of task/t2)" = "$(line_of lane/alpha)" ] && echo same || echo differs )" differs "a check moved out from under its heading: the second check's two lists differ"
ID=t4; echo almost > "$W4/c.txt"; git -C "$W4" commit -q -am "t4"
run "$S" "$C_TRIAL"; run "$S" "$C_TRIAL_MERGE"; ( cd "$M" && sh -c 'grep -q done c.txt' ); is $? 1 "work that misses: the check fails on the merged result"
run "$S" "$C_TRIAL_GONE"
echo "the lane's c" > "$S/c.txt"; git -C "$S" commit -q -am "lane changes c"
run "$S" "$C_TRIAL"; run "$S" "$C_TRIAL_MERGE"; is $? 1 "a clash: the trial merge stops"
run "$S" "$C_TRIAL_GONE"; is "$?$( [ -e "$M" ] && echo ' still there')" 0 "a clash: the throwaway folder is removed all the same"
is "$(git -C "$S" status --short)" "" "a clash: the sitting's own folder is left as it was"
git -C "$S" push -q origin lane/alpha 2>/dev/null
run "$W4" "$C_PULL"; is $? 1 "a clash at the worker's close: the pull by merge stops"
run "$W4" "$C_ABORT"; is "$?$(git -C "$W4" status --short)" 0 "a clash at the worker's close: git merge --abort leaves the folder clean"
( cd "$S" && $SH allostatik/scripts/lanes.sh check alpha ) >/dev/null 2>&1; is $? 1 "three workers still claimed hold the lane"
for ID in t2 t3 t4; do header "$S/allostatik/tasks/$ID.md" state released; done; git -C "$S" commit -q -am "released"
( cd "$S" && $SH allostatik/scripts/lanes.sh check alpha ) >/dev/null 2>&1; is $? 0 "A release: a released worker no longer holds the lane"
is "$(git -C "$S" branch --list 'task/t[234]' | grep -c .)" 3 "A release: the three branches stay, unmerged"

# --- The worker's read command, as the routine gives it: its own section, and no other
if [ -n "$C_READ" ]; then
  is "$( cd "$P" && sh -c "$C_READ" | grep -c '^## ' )" 1 "the worker's read command prints one section"
  is "$( cd "$P" && sh -c "$C_READ" | sed -n 1p )" "## A worker's steps" "the worker's read command prints the worker's section"
  is "$( cd "$P" && sh -c "$C_READ" | grep -c '^6\. \*\*Close\.\*\*' )" 1 "the worker's read command reaches the last step"
fi

echo "passed: $PASS  failed: $FAIL"
[ "$FAIL" -eq 0 ]
