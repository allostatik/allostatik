#!/bin/sh
# test-first-run-figure.sh — a new project records its own start figure at first run (first-run.md, step 4), and a
# project that did so is not warned while its first ten entries are written. The room is read from the page, so the
# page and this test cannot part. Each project is made up, laid by init.sh with a bare remote of its own, and its
# slots are filled as first run fills them; each of the ten entries is a session, opened, logged and closed. One project
# runs the open after each entry; the others run it after the last, when the start is longest, to keep this short.
# It also lays the state in which setup ends, a commit made and a fresh conversation about to open, in a project with
# git and no remote, and holds that open to what steps 3 and 5 say of it.
# POSIX sh; needs git and a sha256 tool. Run: sh scripts/test-first-run-figure.sh
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PAGE=$ROOT/templates/project-boilerplate/allostatik/routines/first-run.md
BASE=$(mktemp -d); trap 'rm -rf "$BASE"' EXIT INT TERM HUP
export HOME=$BASE/home GIT_CONFIG_NOSYSTEM=1; unset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT; mkdir -p "$HOME"   # hermetic git config
git config --global user.name T; git config --global user.email t@example.invalid
git config --global init.defaultBranch main; git config --global commit.gpgsign false
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok    %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$*"; }
yes_no() { n=$1; shift; if "$@"; then ok "$n"; else bad "$n"; fi; }

echo "first run's start figure: $PAGE"

echo "-- the page"
step4=$(awk '/^## First run — set up the files/ { r = 1 } /^## First run — existing project/ { r = 0 } r && /^4\. / { s = 1 } r && /^5\. / { s = 0 } s' "$PAGE")
holds() { printf '%s\n' "$step4" | grep -q -- "$1"; }
yes_no "step 4 runs the script that counts the start" holds 'sh allostatik/scripts/check-entries.sh start'
room=$(printf '%s\n' "$step4" | sed -n 's/.*add \([0-9][0-9,]*\) to the total it prints, round that up to the next thousand.*/\1/p' | tr -d ,)
[ -n "$room" ] && ok "and says how much room to add, and to round up to a thousand ($room)" || { bad "step 4 does not say how much room to add"; room=0; }
[ "$(printf '%s\n' "$step4" | awk '/Deploy the pointer/ && !p { p = NR } /check-entries.sh start/ && !c { c = NR } END { print (p && c && p < c) + 0 }')" = 1 ] &&
  ok "after the pointer is in, since the script counts what the pointer loads" || bad "the figure is taken before the pointer is in"
grep -q '^6\. .*steps 3–5.*step 4.s note of how much a session reads' "$PAGE" && ok "the routine for an existing project does the same step" || bad "the migrate routine does not name the step"
said=$(printf '%s\n' "$step4" | sed -n 's/.*Say it in words like these: \*"\([^"]*\)"\*.*/\1/p')
[ -n "$said" ] && [ "$(printf '%s' "$said" | tr -cd . | wc -c | tr -d ' ')" -le 2 ] && ! printf '%s\n' "$said" | grep -qiE 'figure|ratchet|byte|settings|check-entries|index|record' &&
  ok "the user is told in two sentences at most, with none of the tool's words" || bad "what the user is told is missing, long, or in the tool's words: $said"

# lay NAME ordinary|short|long [own]: an install at $BASE/NAME/proj, session 1 opened, its slots filled; sets P. With
# "own", the project had a CLAUDE.md before, so the installer left the block beside it.
lay() {
  d=$BASE/$1; P=$d/proj; mkdir -p "$P"; git init -q --bare "$d/remote.git"; git init -q "$P"; git -C "$P" remote add origin "$d/remote.git"
  [ "${3:-}" != own ] || printf '# Bee log\n\nNotes on four hives.\n' > "$P/CLAUDE.md"
  sh "$ROOT/init.sh" "$P" > "$d/install.txt" || bad "init.sh failed for $1"
  ( cd "$P" && sh allostatik/scripts/ledger.sh OPENED s1 ) >/dev/null
  for f in "$P/CLAUDE.md" "$P/AGENTS.md" "$P"/allostatik/*.md "$P"/allostatik/knowledge/*.md "$P/allostatik/knowledge/docs/README.md" "$P/allostatik/skills/README.md"; do
    awk '/^<!-- BEGIN allostatik/ { r = 1 } !r { gsub(/\[PROJECT-NAME\]/, "Bee log"); gsub(/\[[A-Z][A-Z0-9]*(-[A-Z0-9]+)+\]/, "keep four hives well through the winter") } { print } /^<!-- END allostatik/ { r = 0 }' "$f" > "$d/w" && cp "$d/w" "$f"
  done
  case $2 in
    short) awk '/^## (Standing essentials bundle|Other files available|Handoffs|Destination)/ { skip = 1; next } /^## / { skip = 0 } !skip' "$P/allostatik/project-instructions.md" > "$d/w" && cp "$d/w" "$P/allostatik/project-instructions.md" ;;
    long) awk 'BEGIN { for (i = 1; i <= 300; i++) print "- Rule " i ": weigh each hive after ten, since the scale reads low in the cold, and write it down there." }' >> "$P/allostatik/project-instructions.md" ;;
  esac
}
start() { ( cd "$P" && sh allostatik/scripts/check-entries.sh start 2>&1 ); }
count() { start | sed -n 's/^start: \([0-9][0-9]*\) bytes.*/\1/p'; }
write_figure() { awk -v f="$1" '/^\| `start` \|/ { sub(/\| [0-9,]+ bytes \|/, "| " f " bytes |") } { print }' "$P/allostatik/workflow.md" > "$BASE/w" && cp "$BASE/w" "$P/allostatik/workflow.md"; }
record() { n=$(count); write_figure $(( (n + room + 999) / 1000 * 1000 )); }   # the step, as the page words it
settle() { ( cd "$P" && git add -A && git commit -q -m "$1" && git push -q origin HEAD:main ) >/dev/null 2>&1; }
close() { printf '# Session %s\n\nWhat was done.\n' "$1" > "$P/allostatik/log/s$1-outcomes.md"; ( cd "$P" && sh allostatik/scripts/ledger.sh CLOSED "s$1" ) >/dev/null; settle "s$1"; }
open() { OUT=$(cd "$P" && sh allostatik/scripts/session-check.sh open 2>&1); RC=$?; }

# Ten entries as long as the longer ones real projects write: about 200 bytes of index each, eight decisions, an
# observation and a firing of it. Returns in WARNS the numbers of the entries after which the open warned of the start,
# and in ODD anything else an open said.
entry() {
  case $1 in
    4) printf '**The scale reads low on cold mornings, so a hive weighed before ten looks lighter than it is and worries us.** Seen three times.\n' > "$P/allostatik/observations/s$2-the-scale-reads-low-on-cold-mornings-before-ten.md" ;;
    8) printf 'entry: s5-the-scale-reads-low-on-cold-mornings-before-ten\nwhat: fired\ndate: 2026-01-0%s\nsitting: s%s\n' "$1" "$2" > "$P/allostatik/changes/s$2-the-scale-reads-low-fired.md" ;;
    *) printf '| **Choice %s: the hives by the wall are weighed on Sunday after ten, and the number goes in the same place each time** | Sunday | Someone is always there then |\n' "$1" > "$P/allostatik/decisions/s$2-the-hives-by-the-wall-are-weighed-on-sundays-$1.md" ;;
  esac
}
ten() {   # each | last [HOW-MANY]
  many=${2:-10}; close 1; WARNS=''; ODD=''; from=$(count); i=1
  while [ $i -le "$many" ]; do
    s=$((i + 1)); ( cd "$P" && sh allostatik/scripts/ledger.sh OPENED "s$s" ) >/dev/null
    entry $i $s; close $s
    [ "$1" = each ] || [ $i = "$many" ] || { i=$((i + 1)); continue; }
    open
    ! printf '%s\n' "$OUT" | grep -q '^WARN start' || WARNS="$WARNS $i"
    [ "$RC" = 0 ] && ! printf '%s\n' "$OUT" | grep -v '^WARN start' | grep -qE '^(WARN|FAIL|CANNOT)' || ODD="$ODD $i: $OUT"
    i=$((i + 1))
  done
  ADDED=$(( $(count) - from ))
}
quiet_ten() {   # CASE
  if [ -z "$WARNS$ODD" ]; then ok "$1 (they added $ADDED bytes)"; else bad "$1 — warned after:${WARNS:- none}${ODD:+; and said:$ODD}"; fi
}

echo "-- ten entries, one a session, and the open run after each"
lay ordinary ordinary; record; case $(start) in *'at or under'*) ok "the figure written, the script says at or under" ;; *) bad "the figure written, the script says: $(start)" ;; esac
ten each; quiet_ten "an ordinary project is not warned while its first ten entries are written"
lay exact ordinary; write_figure "$(count)"; ten each 1
[ "$WARNS" = " 1" ] && ok "with no room added it would be warned at the first, so this test can fail" || bad "with no room added, the open warned after:${WARNS:- none}"
lay short short; record; ten last; quiet_ten "nor is a project whose filled files are short"
lay long long; case $(start) in *'grown past'*) ok "a project whose filled files are long is past the template's figure at once" ;; *) bad "the long fixture is not past the template's figure: $(start)" ;; esac
record; ten last; quiet_ten "and is not warned either, once it records its own"

echo "-- a project that had a CLAUDE.md of its own"
lay own ordinary own
case $(start) in *' and the 0 files it loads '*) ok "until the block is in, the script counts no file the pointer loads, and says so" ;; *) bad "before the block is in: $(start)" ;; esac
early=$(count); sed -n '/^<!-- BEGIN allostatik/,/^<!-- END allostatik/p' "$P/allostatik/CLAUDE.md.allostatik-block" >> "$P/CLAUDE.md"
[ $(( (early + room + 999) / 1000 * 1000 )) -lt "$(count)" ] && ok "so a figure taken then would warn at every open" || bad "the count before the block ($early) is not short of the one after"
record; ten last; quiet_ten "taken after the block, it is not warned while ten entries are written"

echo "-- growth nobody meant is still caught"
lay import ordinary; record; close 1; printf '\n@allostatik/routines/close.md\n' >> "$P/CLAUDE.md"; settle import; open
printf '%s\n' "$OUT" | grep -q '^WARN start' && ok "a file loaded at every start by mistake warns" || bad "a routine file loaded by mistake passed: $OUT"
lay paste ordinary; record; close 1
awk -v n=$((room + 1000)) 'BEGIN { l = "Tuesday: weighed all four, two were light, and the wind was cold again."; for (b = 0; b < n; b += length(l) + 1) print l }' >> "$P/allostatik/plan.md"; settle paste; open
printf '%s\n' "$OUT" | grep -q '^WARN start' && ok "and so do notes pasted into the plan, $((room + 1000)) bytes of them" || bad "notes pasted into the plan passed: $OUT"

echo "-- the fresh conversation that ends setup, in a project with git and no remote"
part() { awk -v n="$1" '/^## First run — set up the files/ { r = 1 } /^## First run — existing project/ { r = 0 } r && index($0, n ". ") == 1 { s = 1 } r && index($0, n + 1 ". ") == 1 { s = 0 } r && /^After this/ { s = 0 } s' "$PAGE"; }
in_part() { if part "$2" | grep -qF -- "$3"; then ok "$1"; else bad "$1 — step $2 lacks: $3"; fi; }
fails() { printf '%s\n' "$OUT" | sed -n 's/^FAIL \([a-z-]*\).*/\1/p' | sort -u | tr '\n' ' '; }
lay local ordinary; record; git -C "$P" remote remove origin
( cd "$P" && sh allostatik/scripts/ledger.sh STEP first-run 4/5 ) >/dev/null; keep() { ( cd "$P" && git add -A && git commit -q -m "$1" ) >/dev/null 2>&1; }
keep setup; open; [ "$(fails)" = "clean fresh " ] && ok "left as the template has it, the Storage cell fails that open" || bad "with the template's Storage cell the open failed: $(fails)"
in_part "so step 3 sets it by what git remote prints" 3 '`local-only` where it prints nothing'
awk '!d && /^\| this project / { d = sub(/`remote origin`/, "`local-only`") } { print }' "$P/allostatik/workflow.md" > "$BASE/w" && cp "$BASE/w" "$P/allostatik/workflow.md"
open; [ "$(fails)" = "clean fresh " ] && ok "work not yet committed fails it too" || bad "with the work not committed the open failed: $(fails)"
in_part "so step 5 commits first, on the user's yes" 5 'commit on their yes'
keep setup-2; open; [ "$(fails)" = "fresh " ] && printf '%s\n' "$OUT" | grep -q 'skipped close: the ledger opened s1 ' && ok "then the one thing it fails is session 1, still open" || bad "after the commit the open said: $OUT"
in_part "which step 5 tells the user of beforehand" 5 "It will also say that session 1 isn't finished."
in_part "and tells the fresh conversation not to take for a lost one" 5 '**If you are that fresh conversation:**'
in_part "nor to write anything for" 5 'So write no log entry for it and no ledger line.'
said=$(part 5 | sed -n 's/.*in words like these: \*"\([^"]*\)"\*.*/\1/p')
[ -n "$said" ] && ! printf '%s\n' "$said" | grep -qiE 'ledger|skipped|close|commit|step|routine|fail|log' && ok "the user is told in none of the tool's words" || bad "what the user is told is missing or in the tool's words: $said"
( cd "$P" && sh allostatik/scripts/ledger.sh STEP-DONE first-run ) >/dev/null; printf '# Session 1\n\nSetup.\n' > "$P/allostatik/log/s1-outcomes.md"; ( cd "$P" && sh allostatik/scripts/ledger.sh CLOSED s1 ) >/dev/null; keep s1; open
[ "$RC" = 0 ] && ok "session 1 closed as step 5 ends, the next open passes" || bad "after session 1's close the open said: $OUT"

echo "passed: $PASS  failed: $FAIL"
[ "$FAIL" -eq 0 ]
