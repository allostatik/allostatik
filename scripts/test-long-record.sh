#!/bin/sh
# test-long-record.sh — the scripts that read the record (s188): build-index.sh, check-entries.sh, state-check.sh
# and lanes.sh. They were made faster on a long record, and a script that reads fewer things can also read the wrong
# ones and still exit 0. So these cases hold what each must print, not only how fast it is:
#   the index           an awkward record, line for line; the two ways it reads a folder, the same bytes; one fault
#                       planted, which must be seen; a sort that dies; its time as a record grows
#   whose folder        a project's own decisions/ folder beside the three shared files is not a half-done conversion
#   dotted sessions     s4.10 is newer than s4.9, and after s14.2 comes s15
#   a git that stops    each git call failed once, one at a time, on states that must not pass; and the few calls to
#                       awk, sed and cat whose failure read as nothing found
#   an odd byte         one byte that is no UTF-8, in a file the user writes, hides nothing and stops nothing
#   asked once          the remotes at the same time, merged lanes in one call, session names in one pass
# Every name and record here is made up. POSIX sh; needs git 2.38 or newer. Run: sh scripts/test-long-record.sh
# SH=dash runs the shipped scripts under another shell.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SH=${SH:-sh}
B=$ROOT/templates/project-boilerplate/allostatik; S=$B/scripts; L=$ROOT/templates/lanes/allostatik/scripts/lanes.sh
BASE=$(mktemp -d); BASE=$(cd "$BASE" && pwd -P); trap 'rm -rf "$BASE"' EXIT; trap 'exit 2' INT TERM HUP
export HOME=$BASE/home GIT_CONFIG_NOSYSTEM=1; unset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE; mkdir -p "$HOME"
git config --global user.name T; git config --global user.email t@example.invalid
git config --global init.defaultBranch main; git config --global commit.gpgsign false
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok    %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$*"; }
# is <case> <got> <wanted>
is() { if [ "$2" = "$3" ]; then ok "$1"; else bad "$1"; printf '        | got:    %s\n        | wanted: %s\n' "$2" "$3"; fi; }
nl='
'
REAL=$(command -v git); mkdir "$BASE/none"

echo "the scripts that read the record: $S and $L, under $SH"

# ---- the index ---------------------------------------------------------------------------------------------------
ch() { printf -- '---\nentry: %s\nwhat: %s\nsitting: %s\ndate: %s\n%s---\n' "$2" "$3" "$4" "$5" "${6:+into: $6$nl}" > "$g/changes/$1.md"; }
mkdir "$BASE/garden"; g=$BASE/garden/allostatik; mkdir -p "$g/decisions/s7-a-folder.md" "$g/observations" "$g/changes/a folder.md"
printf 'rules\n' > "$g/decisions/README.md"; printf 'rules\n' > "$g/changes/README.md"
printf '| Beds face south | Because of the wall. |\n' > "$g/decisions/d001-beds-face-south.md"
printf '| Water at dawn | It was superseded by s4. |\n' > "$g/decisions/d002-water-at-dawn.md"
printf '| Sow in rows | No line break at its end. |' > "$g/decisions/d100-sow-in-rows.md"
printf '**Net the beans.** Pigeons.\r\n' > "$g/decisions/s4-net the beans.md"
printf 'Mulch everything. Twice.\n' > "$g/decisions/s4-mulch *.md"
printf '# Café corner\n' > "$g/decisions/s12-café.md"
: > "$g/decisions/s13-empty.md"
printf '| Never dig | Archived. |\n' > "$g/decisions/s14-never-dig.md"
printf '| Fold into s12 | Merged. |\n' > "$g/decisions/s15-folded.md"
ln -s ../../elsewhere.md "$g/decisions/s16-linked.md"
printf '7. **Slugs come after rain.** Seen twice.\n' > "$g/observations/007-slugs.md"
printf '**Compost runs hot.** Yes.\n' > "$g/observations/beds-3-hot.md"
printf '**Compost runs cold.** Yes.\n' > "$g/observations/beds-12-cold.md"
ch s5-one 's14-never-dig' archived s5 2026-01-05
ch s5-two 's15-folded' merged s5 2026-01-05 's12-café'
ch 's5 three' 's4-mulch *' amended s5 2026-01-05
ch s6-one '007-slugs' fired s6 2026-01-06; ch s6-two '007-slugs' fired s6 2026-01-06; ch s8-one '007-slugs' held s8 2026-01-08
ch 'café-1' 'beds-3-hot' retired s9 2026-01-09; ch 'café-2' 'beds-3-hot' corrected s10 2026-01-09 'beds-12-cold'
printf -- '---\r\nentry: s4-net the beans\r\nwhat: cited\r\nsitting: s9\r\n---\r\n' > "$g/changes/s9 *.md"
: > "$g/changes/s10-empty.md"; ln -s ../../elsewhere.md "$g/changes/s11-link.md"
WANT=$(cat <<'EOF'
# Record index -- built from the entry files at this session's start, not saved

## decisions

d001-beds-face-south · Beds face south
d002-water-at-dawn · Water at dawn **[?revised]**
d100-sow-in-rows · Sow in rows
s4-mulch * · Mulch everything. **[AMENDED s5]**
s4-net the beans · **Net the beans.**
s12-café · # Café corner
s13-empty · **[empty file]**
s16-linked · **[a link, not read]**

## observations

007-slugs · **Slugs come after rain.**
beds-3-hot · **Compost runs hot.** **[CLASH: CORRECTED s10 by beds-12-cold and RETIRED s9]**
beds-12-cold · **Compost runs cold.**

## changes

007-slugs: fired 1x (s6); held 1x (s8)
s4-net the beans: cited 1x (s9)

not listed: 1 archived, 1 merged; their files are in decisions/ and observations/, and changes/ says why
EOF
)
index() { ( cd "$BASE/garden" && LC_ALL=C $SH "$1" 2>&1 ); }
got=$(index "$S/build-index.sh"); is "an awkward record: names with a space, a star and an accent, an empty file, a link, a folder named x.md" "$got" "$WANT"
( cd "$BASE/garden" && LC_ALL=C $SH "$S/build-index.sh" >/dev/null 2>&1 ); is "and its exit is 0" "$?" 0
ed() {   # ed <new file> <sed program>: the index script with one line changed; fails where nothing changed
  sed "$2" "$S/build-index.sh" > "$BASE/$1"; ! cmp -s "$S/build-index.sh" "$BASE/$1"
}
if ed slow.sh 's/^  if l=\$(names "\$dir"); then .*$/  if ( exit 3 ); then :/'; then
  is "read one name at a time, as a name with a line break needs, it prints the same" "$(index "$BASE/slow.sh")" "$WANT"
else bad "read one name at a time: the line to change is not there, so this case tests nothing"; fi
printf -- '---\nentry: d100-sow-in-rows\nwhat: applied\nsitting: s9\n---\n' > "$g/changes/a${nl}b.md"
is "a change file with a line break in its name is read too" "$(index "$S/build-index.sh" | grep '^d100-sow-in-rows:')" "d100-sow-in-rows: applied 1x (s9)"
rm "$g/changes/a${nl}b.md"
# The planted fault: names that never expand. The index loses every change file, brings archived entries back, and exits 0.
if ed trap.sh 's/^  if l=\$(names "\$dir"); then IFS=\$nl; set -f; set -- \$l;/  if set -f; IFS=$nl; set -- $(names "$dir"); then :;/'; then
  t=$(index "$BASE/trap.sh"); c=$?
  if [ $c -eq 0 ] && [ "$t" != "$WANT" ]; then ok "the planted fault prints a wrong index and exits 0, and the comparison above sees it"
  else bad "the planted fault: exit $c, and it $([ "$t" = "$WANT" ] && echo printed the right index || echo printed another)"; fi
else bad "the planted fault: the line to change is not there, so this case tests nothing"; fi
for how in 'head -n 2; exit 0' 'head -n 2; exit 139' 'exit 139'; do   # as when what feeds it dies, or it does
  mkdir -p "$BASE/bin"; printf '#!/bin/sh\n%s\n' "$how" > "$BASE/bin/sort"; chmod +x "$BASE/bin/sort"
  ( cd "$BASE/garden" && PATH="$BASE/bin:$PATH" $SH "$S/build-index.sh" >/dev/null 2>"$BASE/err" ); c=$?
  is "a sort that does \`$how\`: exit 1, and it says the index is not whole" "$c $(grep -c 'not whole' "$BASE/err")" "1 1"
done; rm "$BASE/bin/sort"

# Its time, as processor time, so a busy machine does not fail it. Four times the changes may cost four times as much, and
# up to eight here; the way it was written until 0.5.1 cost near sixteen.
long() {   # long <n>: a record of n change files, and the hundredths of a second its index takes
  p=$BASE/long$1; mkdir -p "$p/allostatik/changes" "$p/allostatik/decisions"
  awk -v n="$1" -v d="$p/allostatik" 'BEGIN { for (i = 1; i <= n; i++) { f = d "/changes/s" i "-why-this-one-changed-again.md"
      printf "---\nentry: s%d-x\nwhat: applied\nsitting: s%d\ndate: 2026-01-02\n---\n", i % 40, i > f; close(f) }
    for (i = 0; i < 40; i++) { f = d "/decisions/s" i "-x.md"; print "| T | b |" > f; close(f) } }'
  ( cd "$p" && $SH "$S/build-index.sh" > "$BASE/long.out" && times ) | tail -n 1 | tr 'ms' '  ' | awk '{ printf "%d", ($1 * 60 + $2 + $3 * 60 + $4) * 100 }'
}
a=$(long 750); b=$(long 3000)
if [ "$b" -le $((a * 8 + 50)) ]; then ok "an index of 3,000 change files costs at most eight times one of 750 (hundredths of a second: $a, then $b)"
else bad "an index of 3,000 change files costs more than eight times one of 750 (hundredths of a second: $a, then $b)"; fi
is "and it holds each entry's changes" "$(grep -c '^s[0-9]*-x: applied 75x' "$BASE/long.out")" 40

# ---- whose folder it is ------------------------------------------------------------------------------------------
ce() { ( cd "$P" && $SH "$S/check-entries.sh" "$@" 2>&1 ); }
own() {   # own <name>: a project on the three shared files, in $P
  P=$BASE/$1; mkdir -p "$P/allostatik/scripts"; printf '@allostatik/plan.md\n' > "$P/CLAUDE.md"; echo plan > "$P/allostatik/plan.md"
  for x in decisions observations log; do echo "| a | b |" > "$P/allostatik/$x.md"; done; cp "$S/build-index.sh" "$P/allostatik/scripts/"
}
shape_is() {   # shape_is <case> <exit of shape> <exit of files-shape>
  ce shape >/dev/null; s=$?; w=$(ce files-shape); is "$1" "$s ${w:-quiet} $(ce files-shape >/dev/null; echo $?)" "$2 quiet $3"
}
own own-dated; shape_is "the three shared files alone" 0 0
mkdir "$P/allostatik/decisions"; echo '# Why' > "$P/allostatik/decisions/2026-01-02_Why_The_South_Bed.md"
shape_is "beside a decisions/ folder of the project's own, of dated records" 0 0
printf '# Our decisions\n\nLong records, one a file.\n' > "$P/allostatik/decisions/README.md"; echo '# Why' > "$P/allostatik/decisions/ADR-001.md"
shape_is "and of numbered ones, with a README of its own" 0 0
echo saved > "$P/allostatik/decisions-and-observations-index.md"
is "the start counts the saved index there, never that folder" "$(ce start | sed 's/.*the record \([0-9]*\)).*/\1/')" 6
n=$(ce start | sed 's/^start: \([0-9]*\) bytes.*/\1/')
is "with no figure recorded, start offers the count plus 5,000, rounded up to a thousand, never the count itself" \
  "$(ce start | sed 's/.*no figure recorded: .* | `start` | \([0-9]*\) bytes |.*/\1/')" "$(((n + 5999) / 1000 * 1000))"
printf '<!-- END allostatik-part1 -->\n| `start` | 1 bytes |\n' > "$P/allostatik/workflow.md"; n=$(ce start | sed 's/^start: \([0-9]*\) bytes.*/\1/')
is "and past a figure it offers the same room, and exits 1" \
  "$(ce start | sed 's/.*; grown past the 1 recorded: trim what grew, or record \([0-9]*\) in Settings as the new figure$/\1/') $(ce start >/dev/null; echo $?)" "$(((n + 5999) / 1000 * 1000)) 1"
rm "$P/allostatik/workflow.md"
mkdir "$P/allostatik/log"; echo '# Diary' > "$P/allostatik/log/2026-01.md"
is "fresh says it is the files shape, with a log/ folder of the project's own" "$(ce fresh | cut -d: -f1) $(ce fresh >/dev/null; echo $?)" "files shape 2"
for f in decisions/d001-why.md observations/001-why.md changes/s3-why.md log/s3-outcomes.md; do
  own "as-${f%%/*}"; mkdir "$P/allostatik/${f%%/*}"; echo x > "$P/allostatik/$f"
  case $f in changes/*) mkdir "$P/allostatik/decisions" ;; esac
  shape_is "a file named as an entry is, $f, beside decisions.md: still both shapes" 1 1
done
for d in decisions observations log; do
  own "rules-$d"; mkdir "$P/allostatik/$d"; cp "$B/$d/README.md" "$P/allostatik/$d/README.md"; shape_is "the placed rules in $d/, beside decisions.md: still both shapes" 1 1
done
own begun; mkdir "$P/allostatik/record-conversion" "$P/allostatik/log"; shape_is "a conversion begun, its log/ folder still empty: still both shapes" 1 1
own lanes; mkdir "$P/allostatik/decisions"; echo x > "$P/allostatik/scripts/lanes.sh"; shape_is "lanes on, which need entries: still both shapes" 1 1
P=$BASE/new; mkdir "$P"; cp -R "$B" "$P/allostatik"; shape_is "a new project, its record in entry folders" 0 1

# ---- dotted sessions ---------------------------------------------------------------------------------------------
own dotted; rm "$P/allostatik/decisions.md" "$P/allostatik/observations.md" "$P/allostatik/log.md"; mkdir "$P/allostatik/log"
for n in 3 4 4.1 4.9 4.10; do echo x > "$P/allostatik/log/s$n-outcomes.md"; done
is "fresh: s4.10 is newer than s4.9" "$(ce fresh)" "newest: s4.10"
echo x > "$P/allostatik/log/s4.10.2-outcomes.md"; is "and s4.10.2 than s4.10" "$(ce fresh)" "newest: s4.10.2"
echo x > "$P/allostatik/log/s12-outcomes.md"; is "and s12 than either" "$(ce fresh)" "newest: s12"

# ---- a project with lanes, and its remote ------------------------------------------------------------------------
lane_project() {   # lane_project <name>: $P a main checkout with lanes on, pushed to $P.git
  P=$BASE/$1; mkdir -p "$P/allostatik/scripts" "$P/allostatik/lanes"
  for d in decisions observations changes log; do mkdir "$P/allostatik/$d"; cp "$B/$d/README.md" "$P/allostatik/$d/"; done
  cp "$S/check-entries.sh" "$S/build-index.sh" "$S/state-check.sh" "$L" "$P/allostatik/scripts/"
  echo '# Plan' > "$P/allostatik/plan.md"; echo '.claude/worktrees/' > "$P/.gitignore"; echo '| First | Why. |' > "$P/allostatik/decisions/s1-first.md"
  printf 'OPENED s12 2026-01-02 09:00\nCLOSED s12 2026-01-02 10:00\nOPENED s14.2 2026-01-09 09:00\nCLOSED s14.2 2026-01-09 10:00\n' > "$P/allostatik/session-ledger.md"
  git init -q --bare "$P.git"; git -C "$P" init -q; git -C "$P" add -A; git -C "$P" commit -qm start
  git -C "$P" remote add origin "$P.git"; git -C "$P" push -q -u origin main 2>/dev/null
}
ln_() { d=$1; shift; ( cd "$d" && $SH allostatik/scripts/lanes.sh "$@" 2>&1 ); }
lane() {   # lane <lane> <sitting>: claimed, in its own folder, $W
  ln_ "$P" claim "$1" "$2" >/dev/null || bad "could not claim $1 for a case below"; W=$P/.claude/worktrees/$2
}
keep() { git -C "$W" add -A; git -C "$W" commit -qm "$1"; }
lane_project beds
is "after s14.2 in the ledger, lanes.sh next session names s15, as ledger.sh next does" "$(ln_ "$P" next session)" s15

# ---- a git that stops: each call failed once, one at a time ------------------------------------------------------
mkdir "$BASE/stop"; cat > "$BASE/stop/git" <<EOF
#!/bin/sh
read -r n < "$BASE/n"; n=\$((n + 1)); echo \$n > "$BASE/n"
[ "\$n" != "\$STOP_AT" ] || { echo "\$*" >> "$BASE/who"; exit 128; }
exec "$REAL" "\$@"
EOF
chmod +x "$BASE/stop/git"
for t in awk sed cat tr; do mkdir "$BASE/stop-$t"; sed "s#^exec .*#exec \"$(command -v $t)\" \"\$@\"#" "$BASE/stop/git" > "$BASE/stop-$t/$t"; chmod +x "$BASE/stop-$t/$t"; done
# stops <case> <folder> <script and its arguments>: the healthy run must not exit 0, and nor may one with a git call failed.
# TOOL names another tool to fail, and LAST=1 fails only its last call
TOOL=git; LAST=''
stops() {
  c=$1; d=$2; shift 2; echo 0 > "$BASE/n"; by=$BASE/stop; [ $TOOL = git ] || by=$by-$TOOL
  ( cd "$d" && STOP_AT=0 PATH="$by:$PATH" $SH "$@" >/dev/null 2>&1 ); r=$?; read -r calls < "$BASE/n"
  if [ $r -eq 0 ] || [ "$calls" -eq 0 ]; then bad "$c: with $TOOL whole it must refuse, and it exited $r after $calls $TOOL calls"; return; fi
  k=1; slipped=''; [ -z "$LAST" ] || k=$calls
  while [ $k -le "$calls" ]; do
    echo 0 > "$BASE/n"; : > "$BASE/who"
    ( cd "$d" && STOP_AT=$k PATH="$by:$PATH" $SH "$@" >/dev/null 2>&1 ) && slipped="$slipped; $(head -n 1 "$BASE/who")"
    k=$((k + 1))
  done
  if [ -n "$LAST" ]; then is "$c: the last of its $calls $TOOL calls can't fail and let it pass" "${slipped:-none}" none
  else is "$c: none of its $calls $TOOL calls can fail and let it pass" "${slipped:-none}" none; fi
}
lane beds beds-1; echo '| Mine | Why. |' > "$W/allostatik/decisions/beds-1-mine.md"; keep mine
echo '# beds-1' > "$W/allostatik/log/beds-1-outcomes.md"; keep log; ln_ "$W" end beds beds-1 >/dev/null; is "beds-1 ends" "$?" 0
git -C "$P" worktree remove "$W"; lane beds beds-2; echo more >> "$W/allostatik/decisions/beds-1-mine.md"; keep rewrite
stops "a lane that rewrote its own earlier sitting's entry" "$W" allostatik/scripts/lanes.sh check beds
lane frame frame-1; echo x >> "$W/allostatik/session-ledger.md"; keep ledger
stops "a lane that wrote the ledger" "$W" allostatik/scripts/lanes.sh check frame
TOOL=sed LAST=1; stops "the same lane, where sed hands on what was found" "$W" allostatik/scripts/lanes.sh check frame; TOOL=git LAST=''
stops "a lane another sitting holds" "$P" allostatik/scripts/lanes.sh claim frame frame-2
is "and frame is still held by frame-1 alone" "$(grep -c '^claimed ' "$W/allostatik/lanes/frame.md") $(ls "$P/.claude/worktrees" | tr '\n' ' ')" "1 beds-2 frame-1 "
# A merge of two histories with no commit in common, where the hand that merged kept neither plan.
lane hoe hoe-1; mkdir -p "$BASE/other/allostatik"; git -C "$BASE/other" init -q; printf '# Plan\n\n## Paths\n\nLay the gravel.\n' > "$BASE/other/allostatik/plan.md"
git -C "$BASE/other" add -A; git -C "$BASE/other" commit -qm other; git -C "$W" fetch -q "$BASE/other" HEAD
git -C "$W" merge -q --allow-unrelated-histories FETCH_HEAD >/dev/null 2>&1; echo '# Plan' > "$W/allostatik/plan.md"; keep 'merge the other garden'
stops "a merge of two unrelated histories that lost a plan" "$W" allostatik/scripts/lanes.sh check hoe
lane_project shed; echo '| First | Changed. |' > "$P/allostatik/decisions/s1-first.md"; git -C "$P" rm -q --cached allostatik/plan.md
stops "written-once, an entry rewritten" "$P" allostatik/scripts/check-entries.sh written-once HEAD
# A word taken out has a way through that check (0.6.0), so what stops partway along it may not open it wider.
redact() { printf 'entry: allostatik/decisions/s1-first.md\nwhat: redacted\nsitting: s2\n' > "$P/allostatik/changes/$1-redacted.md"; }
lane_project hut; echo '| First | A key, and why. |' > "$P/allostatik/decisions/s1-first.md"; redact s1; git -C "$P" add -A; git -C "$P" commit -qm key
echo '| First | A [removed] and why. |' > "$P/allostatik/decisions/s1-first.md"
for TOOL in git awk tr; do stops "written-once, a word out that only an older change file speaks of" "$P" allostatik/scripts/check-entries.sh written-once HEAD; done
redact s2; ( cd "$P" && $SH allostatik/scripts/check-entries.sh written-once HEAD >/dev/null 2>&1 ); is "and with one of this session's it passes" "$?" 0
echo '| First | A [removed] and how. |' > "$P/allostatik/decisions/s1-first.md"
for TOOL in git awk tr; do stops "written-once, a word out and another reworded" "$P" allostatik/scripts/check-entries.sh written-once HEAD; done
echo '| [removed] | A key, and why. |' > "$P/allostatik/decisions/s1-first.md"
for TOOL in git awk sed tr; do stops "written-once, a word out of a title with no yes to it" "$P" allostatik/scripts/check-entries.sh written-once HEAD; done; TOOL=git
# One question to git for each change file took half a minute for one changed entry, on a record of 1,900 of them.
P=$BASE/long750; cp -R "$BASE/hut/allostatik/scripts" "$P/allostatik/"
git -C "$P" init -q; git -C "$P" add -A; git -C "$P" commit -qm long
for i in 1 2 3; do echo '| T | [removed] |' > "$P/allostatik/decisions/s$i-x.md"; done
printf 'entry: allostatik/decisions/s1-x.md\nwhat: redacted\nsitting: s99\n' > "$P/allostatik/changes/s99-redacted.md"
echo 0 > "$BASE/n"; got=$( cd "$P" && STOP_AT=0 PATH="$BASE/stop:$PATH" $SH allostatik/scripts/check-entries.sh written-once HEAD 2>&1 ); read -r calls < "$BASE/n"
is "written-once on 750 change files, three entries changed: one passes, two are named, and git is asked $calls times, never once for each file" \
  "$(printf '%s\n' "$got" | grep -c '^changed: ') $(printf '%s\n' "$got" | grep -c '^taken out of: ') $([ "$calls" -le 12 ] && echo few || echo "$calls calls")" "2 1 few"
lane_project pond; git clone -q "$P.git" "$BASE/pond2" 2>/dev/null; echo b > "$BASE/pond2/b"; git -C "$BASE/pond2" add b; git -C "$BASE/pond2" commit -qm b
git -C "$BASE/pond2" push -q origin main 2>/dev/null; git -C "$P" fetch -q
stops "the clean start, on a branch behind its remote" "$P" allostatik/scripts/state-check.sh
TOOL=cat; stops "the same start, where cat reads each verdict" "$P" allostatik/scripts/state-check.sh
printf 'CLOSED s16 2026-01-10 10:00\n' >> "$P/allostatik/session-ledger.md"; echo x > "$P/allostatik/log/s4.10-outcomes.md"
TOOL=awk; stops "fresh, on a close that was skipped" "$P" allostatik/scripts/check-entries.sh fresh; TOOL=git; git -C "$P" checkout -q allostatik/session-ledger.md
printf 'CLOSED s4 2026-01-10 10:00\n' > "$P/allostatik/session-ledger.md"; is "and s4 closed is not past an entry for s4.10" "$( cd "$P" && $SH allostatik/scripts/check-entries.sh fresh 2>&1; echo $? )" "newest: s4.10${nl}0"
printf 'CLOSED s5 2026-01-10 10:00\n' > "$P/allostatik/session-ledger.md"; ( cd "$P" && $SH allostatik/scripts/check-entries.sh fresh >/dev/null 2>&1 ); is "while s5 closed is" "$?" 1
git -C "$P" checkout -q allostatik/session-ledger.md; rm "$P/allostatik/log/s4.10-outcomes.md"
git -C "$P" merge -q --ff-only origin/main; git -C "$P" worktree add -q -b own "$BASE/pond3" 2>/dev/null; echo x > "$BASE/pond3/x"; git -C "$BASE/pond3" add x; git -C "$BASE/pond3" commit -qm x
stops "the clean start, with a folder no lane claimed" "$P" allostatik/scripts/state-check.sh
own old; git -C "$P" init -q; git -C "$P" add -A; git -C "$P" commit -qm old; rm "$P/allostatik/log.md"
stops "a conversion with no list of its pieces" "$P" "$S/check-entries.sh" converted HEAD

# ---- asked once --------------------------------------------------------------------------------------------------
# Three repositories. Each remote is asked by a git that waits, up to 20 seconds, until another is being asked too.
mkdir "$BASE/slow" "$BASE/asked"; cat > "$BASE/slow/git" <<EOF
#!/bin/sh
case " \$* " in *" ls-remote "*)
  : > "$BASE/asked/\$\$"; i=0
  while [ "\$(ls "$BASE/asked" | wc -l)" -lt 2 ] && [ \$i -lt 200 ]; do sleep 0.1; i=\$((i + 1)); done
  [ \$i -lt 200 ] || : > "$BASE/alone" ;;
esac
exec "$REAL" "\$@"
EOF
chmod +x "$BASE/slow/git"
lane_project one; O=$P; lane_project two; git -C "$P" branch late
printf '# W\n\n## Repositories\n\n| Repository | Storage |\n|---|---|\n| `%s` | `remote origin` |\n| `%s` | `remote origin` |\n| `%s` | `remote origin` |\n' "$BASE/none" "$O" "$P" > "$O/allostatik/workflow.md"
git -C "$O" add -A; git -C "$O" commit -qm rows; git -C "$O" push -q origin main 2>/dev/null
out=$( cd "$O" && PATH="$BASE/slow:$PATH" $SH allostatik/scripts/state-check.sh 2>&1 </dev/null ); c=$?
is "three repositories, one of them unreadable: a line each, in the table's order, and the exit is the worst" \
  "$c $(printf '%s\n' "$out" | sed "s#$BASE/##g; s/ *: /: /; s/exit 128.*/exit 128/; s/ at .*remote.*object/ there/; s/  */ /g" | cut -c1-60 | tr '\n' '/')" \
  "1 BLOCKED none: could not read: remote: exit 128/OK one/DIRTY two: not at two.git as the same object: late/"
if ( : < /dev/tty ) 2>/dev/null; then echo "  --    the remotes asked at the same time: not run from a terminal, where they are asked one by one"
else is "the remotes are asked at the same time" "$([ -e "$BASE/alone" ] || [ "$(ls "$BASE/asked" | wc -l)" -lt 2 ] && echo one by one || echo together)" together; fi

lane_project rows; lane open open-1; git -C "$W" push -q -u origin lane/open 2>/dev/null; echo 0 > "$BASE/n"
list() { ( cd "$P" && STOP_AT=0 PATH="$BASE/stop:$PATH" $SH allostatik/scripts/lanes.sh list 2>&1 ) | sed 's/ ([^)]* ago)//'; }   # how long ago changes as it runs
one=$(list); read -r few < "$BASE/n"
for i in a b c d e f g h; do git -C "$P" push -q origin "main:refs/heads/lane/old-$i" "main:refs/heads/worktree-old-$i" 2>/dev/null; done; git -C "$P" fetch -q
echo 0 > "$BASE/n"; two=$(list); read -r many < "$BASE/n"
is "lanes.sh list: eight merged lanes and eight merged workers change nothing it prints" "$two" "${one:-something}"
is "and cost no git call more" "$many $([ "$few" -gt 0 ] && echo "after some")" "$few after some"
printf '%s\n' "$one" | grep -q '^open: held by open-1 since ' && ok "and the held one is there" || bad "the held lane is not listed: $one"
# whole <case>: with any one git call failed, list prints what it prints with git whole, or it does not exit 0
whole() {
  echo 0 > "$BASE/n"; w=$(list); read -r calls < "$BASE/n"; k=1; slipped=''; [ "$calls" -gt 0 ] || slipped='; it made none'
  while [ $k -le "$calls" ]; do
    echo 0 > "$BASE/n"; : > "$BASE/who"
    x=$( cd "$P" && STOP_AT=$k PATH="$BASE/stop:$PATH" $SH allostatik/scripts/lanes.sh list 2>/dev/null ) &&
      [ "$(printf '%s\n' "$x" | sed 's/ ([^)]* ago)//')" != "$w" ] && slipped="$slipped; $(head -n 1 "$BASE/who")"
    k=$((k + 1))
  done
  is "$1: with any of its $calls git calls failed, it prints the same or it stops" "${slipped:-none}" none
}
whole "lanes.sh list"

# ---- a lane still held though the work it pushed is merged -----------------------------------------------------------
# The user merges the first pull request of a sitting that goes on. Seen from another copy of the project.
lane_project plot; lane beds beds-1; echo dug > "$W/beds.txt"; printf 'Question for Ana: peas or beans?\n' >> "$W/allostatik/lanes/beds.md"; keep dug
git -C "$W" push -q -u origin lane/beds 2>/dev/null; one=$P; git clone -q "$P.git" "$BASE/plot2" 2>/dev/null; P=$BASE/plot2
take() { git -C "$P" fetch -q; git -C "$P" merge -q --no-ff -m 'Merge pull request' "origin/lane/$1"; git -C "$P" push -q origin main 2>/dev/null; git -C "$P" fetch -q; }
is "a lane in flight is listed by its branch, once" "$(list | grep -c '^beds: held by beds-1 since ')" 1
take beds
is "its first pull request merged, its sitting going on: it is still listed, with its question" \
  "$(list | sed 's/since [0-9-]* [0-9:]*/since D/' | tr '\n' '/')" \
  "lanes in flight (pushed, not merged into main), as of the last fetch:/beds: held by beds-1 since D; the work it pushed is merged into main/  Question for Ana: peas or beans?/"
ln_ "$P" claim beds beds-2 >/dev/null; is "and a claim on it is refused, as list now says" "$?" 1
whole "lanes.sh list, there"
printf 'Question for Ana: caf\351 or tea?\n' >> "$W/allostatik/lanes/beds.md"; keep more; git -C "$W" push -q origin lane/beds 2>/dev/null; take beds
( LC_ALL=en_US.UTF-8; export LC_ALL; ln_ "$P" list > "$BASE/odd" ); is "a byte in its file that is no UTF-8 does not stop the list" "$? $(grep -c '^beds: held by beds-1 ' "$BASE/odd")" "0 1"
echo '# beds-1' > "$W/allostatik/log/beds-1-outcomes.md"; keep log; git -C "$one" fetch -q; git -C "$W" merge -q --no-edit origin/main; ln_ "$W" end beds beds-1 >/dev/null
git -C "$W" push -q origin lane/beds 2>/dev/null; take beds
is "ended, and merged again: nothing is held" "$(list | sed 1d)" "  none"

# ---- an odd byte --------------------------------------------------------------------------------------------------
# An e-acute as an old editor writes it, one byte that is no UTF-8. In a UTF-8 shell macOS's awk, sed, tr, sort and cut
# stop at it, and GNU grep calls the file binary; half a reading then passed for a whole one.
U=''; for l in en_US.UTF-8 en_US.utf8 C.UTF-8 C.utf8; do locale -a 2>/dev/null | grep -qx "$l" && { U=$l; break; }; done
odd() { ( cd "$P" && LC_ALL=$U && export LC_ALL && $SH "$@" 2>&1 ); }
byte() { { printf 'Caf\351 rules\n\n'; cat "$1"; } > "$BASE/b"; cat "$BASE/b" > "$1"; }   # at the top of a file, so all below it is at stake
if [ -z "$U" ]; then echo "  --    an odd byte: not run, no UTF-8 locale here"; else
P=$g; before=$(odd "$S/build-index.sh" . | wc -l | tr -d ' ')
printf '| Caf\351 | Why. |\n' > "$P/decisions/s7-cafe.md"; printf -- '---\nentry: s7-cafe\nwhat: fired\nsitting: s8\ndate: 2026-01-02\n---\ncaf\351\n' > "$P/changes/s8-cafe.md"
odd "$S/build-index.sh" . > "$BASE/whole"; c=$?
is "the index: whole, with the entry that holds it and the change file that does" "$c $(($(wc -l < "$BASE/whole") - before)) $(LC_ALL=C grep -c '^s7-cafe' "$BASE/whole")" "0 2 2"
rm "$P/decisions/s7-cafe.md" "$P/changes/s8-cafe.md"
printf '| Late | Why. [AMENDED éééééééééééééééééééé s12] |\n' > "$P/decisions/d120-late.md"   # awk looks at 40 characters, and some count bytes
is "and with good letters only, one of them cut in half by the 40 awk looks at" "$(odd "$S/build-index.sh" . | grep -c '^d120-late .*\[AMENDED')" 1; rm "$P/decisions/d120-late.md"
P=$BASE/shop; cp -R "$B/.." "$P"; sed -i.was '6s/$/ /' "$P/allostatik/scripts/ledger.sh"; rm "$P/allostatik/scripts/ledger.sh.was"
h=$(odd "$S/check-entries.sh" stamps | sed -n 's/.* names sha256://p'); printf '| Upgrade-kept customization (region ledger, v1.0.0→v1.1.0, s2) | sha256:%s |\n' "$h" > "$P/allostatik/decisions/s2-kept.md"
is "stamps names a changed script by its hash, and passes it once it is kept" "${#h} $(odd "$S/check-entries.sh" stamps; echo $?)" "12 0"; plain=$(odd "$S/check-entries.sh" start)
for f in CLAUDE.md AGENTS.md allostatik/workflow.md allostatik/decisions/s2-kept.md allostatik/session-ledger.md; do [ -e "$P/$f" ] || echo > "$P/$f"; byte "$P/$f"; done
is "and does with the byte in five files" "${#h} $(odd "$S/check-entries.sh" stamps; echo $?)" "12 0"
files() { printf '%s\n' "$1" | sed 's/.* and the \([0-9]* files\) .*; \([a-z]* [a-z]*\).*/\1, \2/'; }
is "start counts every file the manifest loads" "$(files "$(odd "$S/check-entries.sh" start)")" "$(files "${plain:-nothing}")"
printf -- '---\nentry: s2-kept\nwhat: retired\n---\ncaf\351\n' > "$P/allostatik/changes/s3-kept.md"; byte "$P/allostatik/changes/s3-kept.md"
is "and a permission withdrawn in a file that holds it is withdrawn" "$(odd "$S/check-entries.sh" stamps | cut -d: -f1; )" "unrecorded fork"
printf 'CLOSED s9 2026-01-02 09:00\n' >> "$P/allostatik/session-ledger.md"; echo x > "$P/allostatik/log/s2-outcomes.md"
is "fresh finds the skipped close below it" "$(odd "$S/check-entries.sh" fresh | sed -n 2p | cut -c1-40)" "skipped close: the ledger closed s9, and"
lane_project cafe; git init -q "$BASE/shelf"; echo x > "$BASE/shelf/x"; printf '# W\n\nCaf\351 rules\n\n## Repositories\n\n| Repository | Storage |\n|---|---|\n| `%s` | `local-only` |\n' "$BASE/shelf" > "$P/allostatik/workflow.md"
byte "$P/allostatik/session-ledger.md"; printf '\nCaf\351 rules.\n' >> "$P/allostatik/plan.md"; git -C "$P" add -A; git -C "$P" commit -qm odd; git -C "$P" push -q origin main 2>/dev/null
is "the clean start still reads the repository its table names" "$(odd allostatik/scripts/state-check.sh | grep -c "^DIRTY *$BASE/shelf: 1 uncommitted")" 1
is "lanes.sh next session still counts the ledger" "$(odd allostatik/scripts/lanes.sh next session)" s15
lane hoe hoe-1; byte "$W/allostatik/lanes/hoe.md"; printf 'Question for Ana: caf\351 or tea?\n' >> "$W/allostatik/lanes/hoe.md"; keep byte; git -C "$W" push -q -u origin lane/hoe 2>/dev/null
is "list shows its question, and nothing a tool said" "$(odd allostatik/scripts/lanes.sh list | LC_ALL=C sed 's/since .*//' | LC_ALL=C tr '\351\n' 'E/')" \
  "lanes in flight (pushed, not merged into main), as of the last fetch:/hoe: held by hoe-1 /  Question for Ana: cafE or tea?/    allostatik/lanes/hoe.md/"
printf '\n## Seeds\n\nBuy caf\351 beans.\n' >> "$P/allostatik/plan.md"; git -C "$P" commit -qam seeds; git -C "$P" push -q origin main 2>/dev/null
printf '\nRake.\n' >> "$W/allostatik/plan.md"; keep rake; git -C "$W" merge -q --no-edit main >/dev/null 2>&1; printf '# Plan\n\nCaf\351 rules.\n\nRake.\n' > "$W/allostatik/plan.md"; keep merged
out=$( cd "$W" && LC_ALL=$U && export LC_ALL && $SH allostatik/scripts/lanes.sh check hoe 2>&1 ); is "the end check still sees the plan text a merge lost" "$? $(printf '%s\n' "$out" | tail -n 1)" "1 check hoe: refused"
fi

P=$BASE/plot2; mkdir "$BASE/count"; printf '#!/bin/sh\necho x >> "%s"\nexec "%s" "$@"\n' "$BASE/seds" "$(command -v sed)" > "$BASE/count/sed"; chmod +x "$BASE/count/sed"
i=20; while [ $i -lt 60 ]; do echo x > "$P/allostatik/log/s$i-outcomes.md"; i=$((i + 1)); done
is "fresh, over forty session entries" "$( cd "$P" && PATH="$BASE/count:$PATH" $SH allostatik/scripts/check-entries.sh fresh | head -n 1)" "newest: s59"
is "read in one pass" "$(grep -c x "$BASE/seds")" 1

echo
echo "passed: $PASS  failed: $FAIL"
[ "$FAIL" -eq 0 ]
