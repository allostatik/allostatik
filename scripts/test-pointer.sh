#!/bin/sh
# test-pointer.sh — the pointer, the block a person pastes into a project's instructions, is held in
# five files: README.md, why.md and the three installers. This fails when any copy differs from
# README.md's by a word, and when a file not on the list below holds a copy, since nothing would
# keep that one in step. test-installers.sh case 4 compares what the installers print with
# README.md, and does not read why.md.
# POSIX sh; needs nothing else. Run: sh scripts/test-pointer.sh [folder to read, this repository if none]
set -u
ROOT=${1:-$(cd "$(dirname "$0")/.." && pwd)}
HELD="README.md why.md init.sh installers/npm/bin/allostatik.js installers/pip/src/allostatik/cli.py"
FIRST='This is an Allostatik project. The canonical files in its'
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok    %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$*"; }

# pointer FILE: its copy as one line of plain words. A page holds it as one quoted line. An installer
# holds it as a run of source lines, each a string: what is around the string goes (echo, the quotes,
# the comma), then the escapes and the indent.
pointer() {
  case "$1" in
    *.md) sed -n "s/^> \($FIRST.*\)\$/\1/p" "$1" ;;
    *) awk -v first="$FIRST" '
         index($0, first) { f = 1 }
         f { s = $0; sub(/^[ \t]*(echo )?["\047]/, "", s); if (s == $0 || s !~ /^     [^ -]/) exit
             sub(/["\047],?[ \t]*$/, "", s); gsub(/\\/, "", s); sub(/^ +/, "", s); printf "%s%s", sep, s; sep = " " }
         END { if (f) print "" }' "$1" ;;
  esac
}

want=$(pointer "$ROOT/README.md")
case "$want" in
  "$FIRST"*github.com/allostatik/allostatik*) ok "README.md holds the pointer, $(printf '%s\n' "$want" | wc -w | tr -d ' ') words" ;;
  *) bad "README.md holds no pointer this test can read, so no copy was compared: '$want'" ;;
esac
for f in $HELD; do
  [ "$f" != README.md ] || continue
  got=$(pointer "$ROOT/$f" 2>/dev/null)
  if [ -n "$want" ] && [ "$got" = "$want" ]; then ok "$f holds the same words"
  else bad "$f differs from README.md"; printf '        README.md: %s\n        %s: %s\n' "$want" "$f" "${got:-no pointer found}"; fi
done

# A sixth copy: any other file with the pointer's first sentence in it. What the bundle step copies
# into the two packages is no source, and git ignores it.
others=$(cd "$ROOT" && find . \( -name .git -o -name node_modules -o -path ./installers/npm/templates -o -path ./installers/pip/src/allostatik/templates \) -prune -o -type f -exec grep -lF "${FIRST%% The*}" {} + | sed 's|^\./||' | sort)
more=0
for f in $others; do
  case " $HELD scripts/test-pointer.sh " in
    *" $f "*) ;;
    *) more=1; bad "$f holds the pointer too, and nothing compares it: add it to HELD" ;;
  esac
done
[ "$more" -eq 1 ] || ok "no other file holds a copy"

echo
echo "pointer: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
