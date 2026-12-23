#!/bin/sh
# test-converting.sh — CONVERTING.md on a made-up record that holds the shapes a first real conversion met: a log
# written as a list, a dotted session, a range, a numbered list inside an observation, a line that only points at an
# entry, a script of the project's own that opens the old files, and a folder of its own named decisions/. The page's
# searches are taken from the page and run as it prints them. CONVERTING=FILE reads another copy of the page, as an
# older release's. POSIX sh; needs git and a sha256 tool. Run: sh scripts/test-converting.sh
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PAGE=${CONVERTING:-$ROOT/CONVERTING.md}
BP=$ROOT/templates/project-boilerplate
BASE=$(mktemp -d); trap 'rm -rf "$BASE"' EXIT INT TERM HUP
export HOME=$BASE/home GIT_CONFIG_NOSYSTEM=1; unset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT; mkdir -p "$HOME"   # hermetic git config
git config --global user.name T; git config --global user.email t@example.invalid
git config --global init.defaultBranch main; git config --global commit.gpgsign false
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok    %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$*"; }
A=allostatik
command_in() { tr '`' '\n' < "$PAGE" | grep "^$1" | grep -F -- "$2" | head -n 1; }   # the page's command that starts with $1 and names $2
step() { awk -v n="$1" 'index($0, "**" n ". ") == 1 { s = 1 } index($0, "**" n + 1 ". ") == 1 { s = 0 } s' "$PAGE"; }
says() { if printf '%s\n' "$2" | grep -qF -- "$3"; then ok "$1"; else bad "$1 — the page lacks: $3"; fi; }

echo "the conversion page: $PAGE"

echo "-- step 5's searches on a log written as a list"
P=$BASE/pieces; mkdir -p "$P/$A/record-conversion/log" "$P/$A/log"; cd "$P" || exit 2
printf '# Log\n\n- **Session 3 (2026-03-01).** Beds dug.\n- **Sessions 1-2 (2026-02-01).** Seeds bought.\n' > $A/record-conversion/log/0001-header.md
left=$(command_in 'grep' "$A/record-conversion/log"); each=$(command_in 'grep' "$A/log/s")
n=$(sh -c "$left" | grep -c .); [ "$n" = 2 ] && ok "a log left behind whole is shown, both entries" || bad "of two entries left behind, the search shows $n"
printf -- '- **Session 3 (2026-03-01).** Beds dug.\n' > $A/log/s3-outcomes.md
out=$(sh -c "$each"); [ -z "$out" ] && ok "one entry converted rightly is not called a mistake" || bad "one entry converted rightly is called a mistake: $out"
printf -- '- **Sessions 1-2 (2026-02-01).** Seeds bought.\n' > $A/log/s2-outcomes.md
out=$(sh -c "$each"); [ -z "$out" ] && ok "nor are two, a range among them" || bad "two entries converted rightly are called mistakes: $(printf '%s' "$out" | tr '\n' ' ')"
printf -- '- **Session 5.** Fed.\n- **Session 6.** Weeded.\n' > $A/log/s5-outcomes.md
out=$(sh -c "$each"); case $out in *s5-outcomes.md:2*) ok "and two sessions in one file still are" ;; *) bad "two sessions in one file pass: ${out:-nothing printed}" ;; esac

echo "-- the shapes step 2 must rule on"
two=$(step 2)
says "a numbered list inside an observation stays in it" "$two" 'So does a numbered list inside it'
says "a line that only points at an entry is not one" "$two" 'A line that only points at an entry'
says "a dotted session keeps its number" "$two" '`s4.2` for `Session 4.2`'
says "a range is named for its last session" "$two" 'as `Sessions 1-3`, takes the last, `s3`'
says "a retired block that names no session has a rule" "$two" 'where its heading names no session'
printf 'OPENED s4 2026-02-20 09:00\nCLOSED s4 2026-02-20 11:00\n' > $A/session-ledger.md
rm "$A/log/s5-outcomes.md" "$A/log/s2-outcomes.md"; printf 'x\n' > "$A/log/s4.2-outcomes.md"
out=$(sh "$BP/$A/scripts/check-entries.sh" fresh | head -n 1); [ "$out" = 'newest: s4.2' ] && ok "and the open reads a dotted entry as the newest" || bad "with s4.2 written the open says: $out"

echo "-- step 1, on a project with a script and a folder of its own"
G=$BASE/garden; mkdir -p "$G/scripts"; cp -R "$BP/." "$G/"; cd "$G" || exit 2
for d in decisions observations changes log; do rm -r "$A/$d"; done
printf '# Decisions\n\n| Decision | Choice | Rationale |\n|---|---|---|\n| **Beans go south** | April | Sun |\n' > $A/decisions.md
printf '# Observations\n\n1. **Frost kills seedlings.** Seen once.\n' > $A/observations.md
printf '# Log\n\n- **Session 1 (2026-02-01).** Beds dug.\n' > $A/log.md
mkdir $A/decisions; printf '# Why the south bed\n' > $A/decisions/2026-02-01_Why_South.md
printf 'print(open("allostatik/decisions.md").read())\n' > scripts/count.py; printf 'print(open("changelog.md").read())\n' > scripts/news.py
printf 'OPENED s1 2026-02-01 09:00\nCLOSED s1 2026-02-01 10:00\n' > $A/session-ledger.md
git init -q; git init -q --bare "$G.git"; git remote add origin "$G.git"; git add -A; git commit -q -m s1; git push -q -u origin main 2>/dev/null
opened=$(git rev-parse --short HEAD); sh $A/scripts/ledger.sh OPENED s2 >/dev/null
search=$(command_in 'git grep' 'decisions-and-observations-index')
out=$([ -z "$search" ] || sh -c "$search"); [ "$(printf '%s\n' "$out" | cut -d: -f1)" = scripts/count.py ] && ok "its search prints the project's own script, and no other" || bad "the search for scripts that open the old files printed: ${out:-nothing, or the page has none}"
says "a folder of the project's own moves first" "$(step 1)" "A folder of the project's own under one of the four names"
sh $A/scripts/state-check.sh >/dev/null 2>&1 && bad "the open's line left the tree clean, so this case proves nothing" || ok "the open leaves its own line uncommitted, so the clean tree step 1 asks for is not there"
says "so step 1 commits the ledger before it asks" "$(step 1)" "Commit and push \`$A/session-ledger.md\` too"
git mv $A/decisions $A/decision-records; git commit -q -m 'the folder moves'; git add $A/session-ledger.md; git commit -q -m 'the ledger'; git push -q
sh $A/scripts/state-check.sh >/dev/null 2>&1 && ok "and then the tree is clean" || bad "after step 1's commits the tree is not clean: $(sh $A/scripts/state-check.sh 2>&1)"
start=$(git rev-parse --short HEAD); size() { sh $A/scripts/check-entries.sh start 2>&1 | sed -n 's/^start: \([0-9][0-9]*\) bytes.*/\1/p'; }; before=$(size)

echo "-- the conversion, and the close of the session that ran it"
mkdir -p $A/decisions $A/observations $A/changes $A/log $A/record-conversion/decisions $A/record-conversion/observations $A/record-conversion/log
for d in decisions observations changes log; do cp "$BP/$A/$d/README.md" "$A/$d/README.md"; done
cut_up() { n=$(wc -l < "$A/$1.md"); sed '$d' "$A/$1.md" > "$A/record-conversion/$1/0001-header.md"; sed -n '$p' "$A/$1.md" > "$A/$1/$2"; printf '1 %s\n%s %s\n' "$A/record-conversion/$1/0001-header.md" $((n)) "$A/$1/$2" > "$A/record-conversion/$1.list"; }
cut_up decisions d001-beans-go-south.md; cut_up observations 001-frost-kills-seedlings.md; cut_up log s1-outcomes.md
git rm -q $A/decisions.md $A/observations.md $A/log.md; git add $A/decisions $A/observations $A/changes $A/log $A/record-conversion; git commit -q -m converted
out=$(sh $A/scripts/check-entries.sh converted "$start"); [ "$(printf '%s\n' "$out" | grep -c ': SAME$')" = 3 ] && ok "every old file is rebuilt byte for byte" || bad "converted printed: $out"
sh $A/scripts/build-index.sh | grep -q 'Why_South' && bad "the project's own file is listed as an entry" || ok "the project's own file is no entry"
after=$(size); [ -n "$before" ] && [ -n "$after" ] && [ "$before" != "$after" ] && ok "the start's count moved with the record's shape ($before to $after)" || bad "the start read '$before' before and '$after' after, so this case proves nothing"
says "so step 7 offers a new figure, by first run's rule" "$(step 7)" "offer the adopter a new figure by the rule in \`$A/routines/first-run.md\`, step 4"
printf '# Session 2\n' > $A/log/s2-outcomes.md
out=$(sh $A/scripts/session-check.sh close "$opened"); case $out in *'deleted: '*Why_South*) ok "from the open's commit, the close reads the moved file as a deleted entry" ;; *) bad "from the open's commit the close said: $out" ;; esac
says "so step 7 says to run it from step 1's commit" "$(step 7)" 'session-check.sh close <commit>'
says "and to give close step 4 that commit too" "$(step 7)" 'give it the same commit at close step 4'
out=$(sh $A/scripts/session-check.sh close "$start"); [ $? = 0 ] && ok "and from there it passes" || bad "from step 1's commit the close said: $out"

echo "-- step 8"
case $(step 8) in *'so nothing breaks if they stay'*) bad "it says nothing breaks if the old names stay, which a project's own script disproves" ;; *) ok "it does not say that nothing breaks if the old names stay" ;; esac

echo "passed: $PASS  failed: $FAIL"
[ "$FAIL" -eq 0 ]
