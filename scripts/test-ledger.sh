#!/bin/sh
# test-ledger.sh — each rule of ledger.sh, proven by a fixture: the line it must write, and the
# line it must refuse or warn on, naming the rule. Each case lays a fresh project from
# templates/project-boilerplate (and templates/lanes, where lanes are on) and runs the placed
# script there, with a stand-in clock on PATH, so a line typed or carried rather than read from
# the clock is caught.
# POSIX sh; needs git. Run: sh scripts/test-ledger.sh
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BP=$ROOT/templates/project-boilerplate
LN=$ROOT/templates/lanes
LS=allostatik/scripts/ledger.sh
SC=allostatik/scripts/session-check.sh
LG=allostatik/session-ledger.md
BASE=$(mktemp -d); trap 'rm -rf "$BASE"' EXIT INT TERM HUP
export HOME=$BASE/home GIT_CONFIG_NOSYSTEM=1; unset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT; mkdir -p "$HOME"   # hermetic git config
git config --global user.name T; git config --global user.email t@example.invalid
git config --global init.defaultBranch main; git config --global commit.gpgsign false
CLOCK="2031-02-03 04:05"                       # what the stand-in clock says
mkdir -p "$BASE/bin"; printf '#!/bin/sh\necho "%s"\n' "$CLOCK" > "$BASE/bin/date"; chmod +x "$BASE/bin/date"
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok    %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$*"; }

# lay NAME [lanes|nogit|nocommit]: a project from the template at $BASE/NAME, committed; sets P.
lay() {
  P=$BASE/$1; mkdir -p "$P"; cp -R "$BP/." "$P/"
  [ "${2:-}" != lanes ] || cp -R "$LN/." "$P/"
  case "${2:-}" in
    nogit) ;;
    nocommit) git -C "$P" init -q ;;
    *) git -C "$P" init -q && git -C "$P" add -A && git -C "$P" commit -q -m lay ;;
  esac
}
commit() { git -C "$P" add -A && git -C "$P" commit -q -m "$1"; }
head_of() { git -C "$P" rev-parse --short HEAD; }
snap() { cat "$P/$LG" "$P"/allostatik/lanes/*.md 2>/dev/null; }   # what a run may write
# run ARGS...: the placed script in $P, with the stand-in clock; sets OUT (stdout), ERR and RC
run() { SNAP=$(snap); OUT=$(cd "$P" && PATH="$BASE/bin:$PATH" sh "$LS" "$@" 2>"$BASE/err"); RC=$?; ERR=$(cat "$BASE/err"); }
last() { tail -n 1 "$P/$1" 2>/dev/null; }
# wrote CASE FILE LINE: the run exited 0, printed LINE, and LINE is FILE's last line
wrote() {
  if [ "$RC" -eq 0 ] && [ "$OUT" = "$3" ] && [ "$(last "$2")" = "$3" ]; then ok "$1"
  else bad "$1 — exit $RC, printed '$OUT', $2 ends '$(last "$2")', wanted '$3'"; [ -z "$ERR" ] || printf '%s\n' "$ERR" | sed 's/^/        | /'; fi
}
# refused CASE RULE PATTERN: the run exited 1, printed nothing, named RULE, matched PATTERN, and
# left the ledger and every lane file as they were
refused() {
  if [ "$RC" -eq 1 ] && [ -z "$OUT" ] && [ "$(snap)" = "$SNAP" ] && printf '%s\n' "$ERR" | grep -q -- "refused by rule $2 " && printf '%s\n' "$ERR" | grep -q -- "$3"; then ok "$1"
  else bad "$1 — exit $RC, printed '$OUT'$([ "$(snap)" = "$SNAP" ] || echo ', and a file was written')"; printf '%s\n' "$ERR" | sed 's/^/        | /'; fi
}
# warned CASE PATTERN FILE LINE: written, exit 0, and a pair warning matching PATTERN
warned() {
  if [ "$RC" -eq 0 ] && [ "$(last "$3")" = "$4" ] && printf '%s\n' "$ERR" | grep -q -- "WARN rule pair " && printf '%s\n' "$ERR" | grep -q -- "$2"; then ok "$1"
  else bad "$1 — exit $RC, $3 ends '$(last "$3")', wanted '$4'"; printf '%s\n' "$ERR" | sed 's/^/        | /'; fi
}
# a lane file on lane/NAME, its last state line STATE
lane() {
  git -C "$P" checkout -q -b "lane/$1" 2>/dev/null || git -C "$P" checkout -q "lane/$1"
  mkdir -p "$P/allostatik/lanes"; printf 'name: %s\nparent: main\n\n%s\n' "$1" "$2" > "$P/allostatik/lanes/$1.md"; commit "lane $1"
}

echo "ledger.sh: $BP/$LS"

echo "-- the forms"
lay forms; run forms
n=$(printf '%s\n' "$OUT" | grep -c .)
[ "$RC" -eq 0 ] && [ "$n" -eq 9 ] && ok "forms prints the nine forms, one a line" || bad "forms printed $n lines, exit $RC"
for v in OPENED REOPENED CLOSED STEP STEP-DONE STEP-BLOCKED STEP-DECLINED MERGE-OWED PUSH-OWED; do
  printf '%s\n' "$OUT" | grep -q "^$v <" || bad "forms has no $v form"
done

echo "-- each verb, the clock and the commit (open step 7; close step 5; rule 8)"
lay verbs; c=$(head_of)
run OPENED s1;  wrote "OPENED: the session, the clock read, the commit read" "$LG" "OPENED s1 $CLOCK $c"
[ -f "$P/$LG" ] && ok "the ledger is made on first use" || bad "no ledger made"
run STEP upgrade 1/5 v0.5.1 unresolved routine:0123456789ab from:none tree:clean part1:v0.5.0 sha256:3ab6cb5d63a7
wrote "STEP with an item of positions" "$LG" "STEP upgrade 1/5 v0.5.1 unresolved routine:0123456789ab from:none tree:clean part1:v0.5.0 sha256:3ab6cb5d63a7"
run STEP first-run 2/5; wrote "STEP with no item" "$LG" "STEP first-run 2/5"
run STEP-DONE first-run; wrote "STEP-DONE" "$LG" "STEP-DONE first-run"
run STEP-BLOCKED open 3/7 the shell is down here; wrote "STEP-BLOCKED: the reason, its words joined" "$LG" "STEP-BLOCKED open 3/7 the shell is down here"
run STEP-DECLINED upgrade 2/5 "the adopter said not now"; wrote "STEP-DECLINED: a reason given as one word" "$LG" "STEP-DECLINED upgrade 2/5 the adopter said not now"
run CLOSED s1;  wrote "CLOSED: the clock read, and no commit, as its form has none" "$LG" "CLOSED s1 $CLOCK"
echo x > "$P/x.txt"; commit x; c2=$(head_of)
run REOPENED s1; wrote "REOPENED: the commit the reopen starts from, read now" "$LG" "REOPENED s1 $CLOCK $c2"
run step-done first-run; wrote "a verb in lower case is read as the line's own word" "$LG" "STEP-DONE first-run"
lay nogit nogit; run OPENED s1;  wrote "no repository: the commit left off" "$LG" "OPENED s1 $CLOCK"
lay nocommit nocommit; run OPENED s1; wrote "no commit yet: the commit left off" "$LG" "OPENED s1 $CLOCK"
lay nonl; printf 'OPENED s1 2031-01-01 10:00' > "$P/$LG"; run CLOSED s1
[ "$(sed -n 2p "$P/$LG")" = "CLOSED s1 $CLOCK" ] && ok "a ledger with no last newline gets the line on a line of its own" || bad "the line joined the last one: $(cat "$P/$LG")"

echo "-- the form (rule form)"
lay form
run TALLY 3; refused "a line no form starts is refused" form "no line starts 'TALLY'"
run claimed s1; refused "a line lanes.sh writes is not this script's" form "no line starts 'CLAIMED'"
run OPENED; refused "a line short of its form is refused" form "wants <session>"
run OPENED s1 extra; refused "a line longer than its form is refused" form "more than its form holds"
run OPENED S-1; refused "a session's name of another shape is refused" form "not a session's name"
no=""; for s in s12 s32b s050.1 s10-tail-2; do run OPENED "$s"; [ "$RC" -eq 0 ] || no="$no $s"; done
[ -z "$no" ] && ok "the session names projects use are taken: s12, s32b, s050.1, s10-tail-2" || bad "a session name projects use is refused:$no"
run STEP First_Run 1/5; refused "a routine's name of another shape is refused" form "not a routine's name"
run STEP migrate 0/6; wrote "a step numbered 0 is taken: routines number their steps from 0" "$LG" "STEP migrate 0/6"
run STEP x 0/0; refused "a routine of no steps is refused" form "not a step"
run STEP x 6/5; refused "a step past its total is refused" form "not a step"

echo "-- what a line may hold (rule text)"
lay text
run STEP migrate 3/6 knowledge/environment.md; wrote "a file name inside allostatik/ is an item" "$LG" "STEP migrate 3/6 knowledge/environment.md"
run STEP migrate 3/6 knowledge/; wrote "and a folder's" "$LG" "STEP migrate 3/6 knowledge/"
for t in /etc/passwd '~/notes.md' ../x knowledge/../../x v1..2 ./x https://example.invalid/x 'confirmed:' 'two words' 'a;b' '$(id)' '-rf'; do
  run STEP migrate 3/6 "$t"; refused "an item '$t' is refused" text "is not a position"
done
long=$(printf '%201s' '' | tr ' ' 'x')
for r in 'see https://example.invalid' 'run `id`' 'it $(id)' 'it ${HOME}' 'see /etc/x' 'see ~/x' 'see ./x' 'see ../x' 'see (/etc/x)' 'see C:\Users\x' 'see c:/x' "$long" "two
lines"; do
  run STEP-BLOCKED open 3/7 "$r"; refused "a reason holding '$(printf '%s' "$r" | cut -c1-24 | tr '\n' ' ')' is refused" text "the reason" "$LG"
done
run STEP-BLOCKED open 3/7 "the link cannot reach origin/main (host key); handed to the user"
wrote "a reason with a ref, punctuation and a bracket is taken" "$LG" "STEP-BLOCKED open 3/7 the link cannot reach origin/main (host key); handed to the user"
run STEP-BLOCKED open 3/7; refused "a reason is not optional" text "no reason given"
# An older ledger.sh takes a newer release's step-1 line: a region, a class and a routine no
# release yet names, each matched by its shape (review D, finding 4).
run STEP upgrade 1/5 v9.1.0 unresolved routine:0123456789ab from:none tree:clean hooks:v9.1.0 sha256:0123456789ab routine-later:v9.1.0 sha256:aaaaaaaaaaaa
wrote "an older script takes a newer release's STEP upgrade 1/5 line" "$LG" "STEP upgrade 1/5 v9.1.0 unresolved routine:0123456789ab from:none tree:clean hooks:v9.1.0 sha256:0123456789ab routine-later:v9.1.0 sha256:aaaaaaaaaaaa"
run STEP upgrade 2/5 part1:CURRENT hooks:NEW-CLASS later-region:ABSENT
wrote "and its STEP upgrade 2/5 line, classes it does not know included" "$LG" "STEP upgrade 2/5 part1:CURRENT hooks:NEW-CLASS later-region:ABSENT"
run STEP upgrade 3/5 hooks placed v9.1.0 sha256:0123456789ab; wrote "and its STEP upgrade 3/5 line" "$LG" "STEP upgrade 3/5 hooks placed v9.1.0 sha256:0123456789ab"

echo "-- where a line goes (rule where)"
nl='
'
for a in "STEP upgrade 3/5 part1${nl}CLOSED s1 2020-01-01 00:00" ; do run STEP upgrade 3/5 "part1${nl}CLOSED s1 2020-01-01 00:00"; refused "an item on two lines is refused: one call writes one line (3S-line)" text "is not a position" "$LG"; done
run STEP "x${nl}CLOSED" 1/2; refused "and a routine's name" form "not a routine's name" "$LG"
run OPENED "s1${nl}CLOSED s1"; refused "and a session's" form "not a session's name" "$LG"
run STEP x "1/2${nl}3/3"; refused "and a step" form "not a step" "$LG"
lay badgit; rm -rf "$P/.git"; echo "gitdir: $BASE/nowhere" > "$P/.git"
run OPENED s1; [ "$RC" -eq 0 ] && printf '%s\n' "$ERR" | grep -q 'git cannot read it' && ok "where git cannot read the repository, a line with no commit says why" || bad "exit $RC, $ERR"
lay badlane lanes; rm -rf "$P/.git"; echo "gitdir: $BASE/nowhere" > "$P/.git"
run STEP x 1/2; refused "and with lanes on, no line is written, since the branch that says where is unread" where "git cannot read it"
lay nolanes
run PUSH-OWED allostatik-dev lane/session; refused "without lanes, an owed line is refused" where "lanes are off here"
run MERGE-OWED s1; refused "and so is MERGE-OWED" where "lanes are off here"
lay lanesmain lanes
run STEP-BLOCKED open 3/7 the shell is down; refused "lanes on, on main, before the claim: refused" where "no lane is claimed yet"
[ ! -f "$P/$LG" ] && ok "and nothing is written, the ledger included" || bad "a ledger was written before the claim"
run OPENED s5; refused "lanes on, OPENED names the claim that stands in for it" where "the claim stands in for OPENED"
lay laneson lanes; printf 'OPENED s4 2031-01-01 10:00 abc1234\nSTEP lanes-on 4/7\n' > "$P/$LG"; commit ledger
run OPENED s5; refused "while the session that turns lanes on is open, no other may open there (S5)" where "the claim stands in for OPENED"
run CLOSED s5; refused "nor close under a name of its own (S5)" where "only s4's lines"
run STEP lanes-on 5/7; wrote "the session that turns lanes on writes the ledger while it is open" "$LG" "STEP lanes-on 5/7"
run PUSH-OWED allostatik-dev main; refused "but takes no owed line there: it goes in a lane file" where "goes in a lane file: run it"
run STEP-DONE lanes-on; wrote "and its STEP-DONE" "$LG" "STEP-DONE lanes-on"
run CLOSED s4; wrote "and its CLOSED" "$LG" "CLOSED s4 $CLOCK"
run STEP-BLOCKED open 3/7 the shell is down; refused "once it has closed, main takes no line" where "no lane is claimed yet"
run STEP lanes-on 5/7; refused "nor more of its own work, and the refusal says a reopen comes first" where "ledger.sh REOPENED s4"
run STEP-BLOCKED close 6/8 push not available here; wrote "but its own close's, after CLOSED (S4)" "$LG" "STEP-BLOCKED close 6/8 push not available here"
run STEP-BLOCKED open 3/7 the last close was skipped; refused "a reason that says close is not the close's line" where "no lane is claimed yet"
run REOPENED s5; refused "no reopen under another name (S4)" where "only s4's lines"
run REOPENED s4; wrote "and its REOPENED, for work after its close (S4)" "$LG" "REOPENED s4 $CLOCK $(head_of)"
run STEP upgrade 1/5 v9.1.0; wrote "a reopened session writes its progress" "$LG" "STEP upgrade 1/5 v9.1.0"
run CLOSED s4; wrote "and its CLOSED again" "$LG" "CLOSED s4 $CLOCK"
[ -z "$ERR" ] && ok "none of it warned" || bad "the reopened close warned: $ERR"
commit closed; lane session "claimed s5 2031-01-02 10:00 abc1234"; git -C "$P" checkout -q main
run REOPENED s4; refused "once a lane is claimed, main takes no line, the reopen included (S4)" where "a lane is claimed"
git -C "$P" worktree add -q .claude/worktrees/s5 lane/session
run STEP upgrade 1/5 v0.5.1; refused "and the refusal names the folder of the lane that is held (N6)" where "( cd .*/.claude/worktrees/s5. && sh allostatik/scripts/ledger.sh STEP"
printf '%s\n' "$ERR" | grep -q 'Before your own claim, say it in your output.*s5: ( cd ' && ok "and puts what comes before a claim first, and names whose folder it is" || bad "the refusal hands over a folder without saying whose: $ERR"
printf '%s\n' "$ERR" | grep -q 'no lane is claimed yet' && bad "and it still says no lane is claimed" || ok "and does not say that no lane is claimed"
run CLOSED s4; refused "for a session line it names the lane's own steps, and no folder" where "lanes.sh end"
printf '%s\n' "$ERR" | grep -q '( cd ' && bad "and it still gives a command that would be refused" || ok "since ledger.sh would refuse it in any folder"
lay lanesdead lanes; printf 'OPENED s4 2031-01-01 10:00 abc1234\nSTEP-DONE lanes-on\n' > "$P/$LG"; commit ledger
lane session "claimed s5 2031-01-02 10:00 abc1234"; git -C "$P" checkout -q main
run STEP upgrade 1/5 v0.5.1; refused "a ledger left open by a skipped close takes no line once a lane is claimed (S5)" where "a lane is claimed"
run CLOSED s4; refused "nor that session's CLOSED" where "a lane is claimed"
git -C "$P" merge -q lane/session; git -C "$P" branch -q -D lane/session
run STEP upgrade 1/5 v0.5.1; refused "nor after that lane is merged and its branch removed" where "a lane is claimed"
lay lanesfar lanes; printf 'OPENED s4 2031-01-01 10:00 abc1234\n' > "$P/$LG"; commit ledger; lane session "claimed s5 2031-01-02 10:00 abc1234"
git -C "$P" checkout -q main; git -C "$P" update-ref refs/remotes/origin/lane/session lane/session; git -C "$P" branch -q -D lane/session
run CLOSED s4; refused "a claim made elsewhere counts once it is fetched" where "a lane is claimed"
lay lanesagain lanes; lane old "claimed old-1 2030-01-01 10:00 abc1234"; git -C "$P" checkout -q main; git -C "$P" merge -q lane/old
printf 'OPENED s8 2031-01-01 10:00 %s\n' "$(head_of)" > "$P/$LG"; commit ledger
run CLOSED s8; wrote "a project that turned lanes off and on again: the claims its OPENED found there do not count" "$LG" "CLOSED s8 $CLOCK"
lay lanefile lanes; lane alpha "claimed alpha-1 2031-01-01 10:00 abc1234"
run STEP upgrade 2/5 part1:CURRENT; wrote "on lane/alpha, held: the lane's own file" allostatik/lanes/alpha.md "STEP upgrade 2/5 part1:CURRENT"
[ ! -f "$P/$LG" ] && ok "and the ledger is not written" || bad "a lane wrote the ledger"
run OPENED s9; refused "a lane file takes no session line" where "takes no session line" allostatik/lanes/alpha.md
run CLOSED alpha-1; refused "nor a CLOSED" where "takes no session line"
lay laneres lanes; lane beta "resumed beta-1.1 2031-01-01 10:00"
run STEP-DONE upgrade; wrote "a resumed lane is held" allostatik/lanes/beta.md "STEP-DONE upgrade"
lay laneend lanes; lane gamma "ended gamma-1 2031-01-01 11:00"
run STEP-BLOCKED close 6/8 push not available here; refused "after its end a lane file takes no progress line" where "PUSH-OWED" allostatik/lanes/gamma.md
run PUSH-OWED allostatik-dev lane/gamma; wrote "after its end it takes PUSH-OWED" allostatik/lanes/gamma.md "PUSH-OWED allostatik-dev lane/gamma"
run MERGE-OWED gamma-1; wrote "and MERGE-OWED, with the clock read" allostatik/lanes/gamma.md "MERGE-OWED gamma-1 $CLOCK"
run PUSH-OWED ~/code/x lane/gamma; refused "a repository given as a path is refused" text "never a path"
lay lanerel lanes; lane delta "released delta-1 by Colby: moved"
run PUSH-OWED allostatik-dev lane/delta; refused "a released lane takes no line, owed ones included" where "not held" allostatik/lanes/delta.md
lay nofile lanes; git -C "$P" checkout -q -b lane/eps
run STEP x 1/2; refused "a lane branch with no lane file is refused" where "holds no lane file"
lay worker lanes; git -C "$P" checkout -q -b task/a
run STEP x 1/2; refused "a worker's branch, task/ID, takes no line" where "a worker's branch"
git -C "$P" checkout -q -b worktree-a; mkdir -p "$P/allostatik/tasks"; echo t > "$P/allostatik/tasks/a.md"; run STEP x 1/2; refused "nor worktree-ID" where "a worker's branch"
run next; [ "$RC" -eq 1 ] && printf '%s\n' "$ERR" | grep -q 'lanes.sh next session' && ok "with lanes on, next names lanes.sh's next" || bad "next with lanes on: exit $RC, $ERR"

echo "-- pairing (rule pair): warned, never refused"
lay nxf; rm -rf "$P/allostatik/log"; printf '# Log\n\nSession 40 outcomes: x\n' > "$P/allostatik/log.md"
run next; [ "$RC" -eq 1 ] && [ -z "$OUT" ] && printf '%s\n' "$ERR" | grep -q 'log.md' && ok "with no ledger and the log in one file, next says where to look and never guesses s1" || bad "next printed '$OUT', exit $RC, $ERR"
lay wt lanes; git -C "$P" checkout -q -b worktree-mine; printf 'OPENED s1 2031-01-01 10:00\n' > "$P/$LG"
run STEP lanes-on 5/7; wrote "a tool's own worktree-NAME branch with no task of that name is no worker's" "$LG" "STEP lanes-on 5/7"
lay pair; printf 'OPENED s3 2031-01-01 10:00 abc1234\n' > "$P/$LG"
run CLOSED s4; warned "CLOSED naming another session than the ledger last opened warns, and writes" "last opened s3" "$LG" "CLOSED s4 $CLOCK"
run CLOSED s4; warned "a CLOSED with nothing open warns, and writes" "nothing open" "$LG" "CLOSED s4 $CLOCK"
run OPENED s3; warned "an OPENED under a name already opened warns, and writes" "already opened s3" "$LG" "OPENED s3 $CLOCK $(head_of)"
run REOPENED s3; warned "a REOPENED with the session still open warns, and writes" "still open" "$LG" "REOPENED s3 $CLOCK $(head_of)"
run CLOSED s3; [ "$RC" -eq 0 ] && [ -z "$ERR" ] && ok "a CLOSED that pairs says nothing but its line" || bad "a pairing CLOSED warned: $ERR"
lay mo lanes; lane zeta "ended zeta-2 2031-01-01 11:00"
run MERGE-OWED zeta-1; warned "a MERGE-OWED naming another sitting than the lane's last warns" "lane's last sitting is zeta-2" allostatik/lanes/zeta.md "MERGE-OWED zeta-1 $CLOCK"
lay nx; printf 'OPENED s7 2031-01-01 10:00\nCLOSED s7 2031-01-01 11:00\n' > "$P/$LG"; echo e > "$P/allostatik/log/s9-outcomes.md"
run next; [ "$RC" -eq 0 ] && [ "$OUT" = s10 ] && ok "next prints one past the highest the ledger or the log holds" || bad "next printed '$OUT', exit $RC"

echo "-- one rule, written in two scripts that each stand alone"
body() { awk '/^lane_claimed\(\)/ { f = 1 } f { print } f && /^}/ { exit }' "$BP/$1"; }
if [ -n "$(body "$LS")" ] && [ "$(body "$LS")" = "$(body "$SC")" ]; then ok "ledger.sh and session-check.sh judge a claimed lane by the same words"
else bad "lane_claimed() differs between ledger.sh and session-check.sh, or is gone from one: change both"; fi

echo "-- the trace, and where it runs"
lay tr; run STEP x 1/2 /etc/passwd; run TALLY 1; run CLOSED s1
t=$P/.git/allostatik-trace
grep -q ' ledger FAIL text$' "$t" && grep -q ' ledger FAIL form$' "$t" && grep -q ' ledger WARN pair$' "$t" && ok "each refusal and warning is traced, naming its rule" || bad "the trace lacks a refusal or a warning: $(cat "$t" 2>/dev/null)"
[ "$(grep -c ' ledger run$' "$t")" = 3 ] && ok "and each run" || bad "runs traced: $(grep -c ' ledger run$' "$t")"
LO=$(cd "$P" && sh "$SC" list 2>&1)
printf '%s\n' "$LO" | grep -q '^ledger where: ' && printf '%s\n' "$LO" | grep -q '  text: FAIL 1' && printf '%s\n' "$LO" | grep -q '  pair: WARN 1' && printf '%s\n' "$LO" | grep -q '  ledger: 3 runs' \
  && ok "session-check.sh list names the ledger's rules and counts them" || { bad "session-check.sh list does not count the ledger's rules"; printf '%s\n' "$LO" | sed 's/^/        | /'; }
git -C "$P" status --porcelain | grep -q 'trace' && bad "the trace shows in git status" || ok "the trace is outside the tree"
OUT=$(cd "$BASE" && sh "$P/$LS" OPENED s1 2>&1); RC=$?
[ "$RC" -eq 2 ] && printf '%s\n' "$OUT" | grep -q 'project root' && ok "run anywhere but the project root, it refuses" || bad "outside the root: exit $RC, $OUT"

lay quiet; mkdir "$P/.git/allostatik-trace"; run OPENED s1
[ "$RC" -eq 0 ] && [ -z "$ERR" ] && ok "a trace that cannot be written is no error, and says nothing" || bad "an unwritable trace: exit $RC, $ERR"
lay linked; echo '{ "a": 1 }' > "$BASE/settings.json"; ln -s "$BASE/settings.json" "$P/$LG"; run OPENED s1 2>/dev/null
[ "$RC" -eq 1 ] && printf '%s\n' "$ERR" | grep -q 'refused by rule where .*is a link' && [ "$(cat "$BASE/settings.json")" = '{ "a": 1 }' ] && ok "a ledger that is a link is refused, and what it leads to is left alone (0.5.1)" || bad "a linked ledger: exit $RC, $ERR, $(cat "$BASE/settings.json")"
lay oddhint lanes; printf 'OPENED s4;touch${IFS}MARKER;echo 2026-01-01 10:00\nCLOSED s4;touch${IFS}MARKER;echo 2026-01-01 11:00\n' > "$P/$LG"; commit odd; run STEP upgrade 1/9
refused "a name in the ledger that is no session's is put in no command (0.5.1)" where 'no session is open in the ledger'
printf '%s\n' "$ERR" | grep -q 'REOPENED s4;' && bad "and it is in one: $ERR" || ok "and the refusal shows none"

echo
echo "ledger: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
