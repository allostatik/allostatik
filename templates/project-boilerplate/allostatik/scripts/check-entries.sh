#!/bin/sh
# BEGIN allostatik-check-entries v0.3.15 sha256:2bccda7bd571
# check-entries.sh -- checks on a record kept as one file per entry (D367, D372, D373).
# Run from the project root:  sh allostatik/scripts/check-entries.sh MODE [ARGS]
#
#   shape                    The project is in one shape, not both. Refuses, naming the file,
#                            when allostatik/decisions/, observations/ or log/ sits beside the old
#                            decisions.md, observations.md or log.md. Why: a row written the old
#                            way on a branch that was open during the conversion would merge in
#                            silently and sit where no index reads it.
#   written-once COMMIT      Names every entry, change, log or conversion file that existed at
#                            COMMIT and has since been changed or deleted. Why: each is written
#                            once, and a correction is a new file, so two lanes never meet in one.
#   arrived COMMIT SITTING   Lists the entry, change and log files present now and absent at
#                            COMMIT whose names do not start with "SITTING-": what other lanes
#                            added. A lane reads this at its end check, after pulling its parent.
#   fresh                    Prints the newest session entry, "newest: sN", N the highest number
#                            among the log's sN-outcomes files compared as numbers (or the old
#                            log.md's "Session N outcomes" lines). Fails with "skipped close" when
#                            the ledger closed a later session (a close that wrote no entry), when
#                            its last session line opened a later one, or when that line is a
#                            REOPENED with no CLOSED after it. Run at the open before OPENED is
#                            written, and at the close after the entry is, it names no running
#                            session; run between, it names this one, and says so (s150).
#   stamps                   Every stamped region hashes to its stamp, or to a permission entry
#                            naming that hash: a decision file, or in the old shape one row of
#                            decisions.md, holding "Upgrade-kept customization (region NAME" and
#                            "sha256:HASH". Fails naming each unrecorded fork; a script region
#                            with anything but its #! line outside its markers, since a script
#                            runs whole; and, as un-runnable rather than passed, when no sha256
#                            tool gives a hash (s152). It checks its own region too, but an edited
#                            copy can report anything about itself, so Part 1 states a command that
#                            hashes this script's region without it.
#   converted COMMIT         The conversion from the old files lost no byte (D373, D380). COMMIT holds
#                            the old decisions.md, observations.md and log.md. For each one there,
#                            allostatik/record-conversion/NAME.list names its pieces in order, one
#                            line each, the old start line, a space, the path from the project root; joined, the
#                            pieces must rebuild the old file byte for byte (cmp), and each piece must
#                            start on the line after the one before it ends, so the list is also the
#                            lookup for an old line reference. Prints SAME or DIFFERENT per file.
#
# Exit 0 pass, 1 fail, 2 usage. Shell and git only (D287).

A=allostatik
FOLDERS="$A/decisions $A/observations $A/changes $A/log $A/record-conversion"
g() { git --no-optional-locks "$@"; }
h12() { if command -v sha256sum >/dev/null 2>&1; then sha256sum; else shasum -a 256; fi | cut -c1-12; }
usage() { echo "usage: sh $A/scripts/check-entries.sh shape | written-once COMMIT | arrived COMMIT SITTING | fresh | stamps | converted COMMIT" >&2; exit 2; }
[ -d "$A" ] || { echo "no $A/ here: run this from the project root" >&2; exit 2; }   # else every check passes on nothing

shape() {
  new=""
  for d in decisions observations log; do [ -d "$A/$d" ] && new="$new $A/$d/"; done
  [ -n "$new" ] || exit 0
  bad=0
  for f in decisions.md observations.md log.md; do
    if [ -e "$A/$f" ]; then echo "both shapes: $A/$f is beside$new"; bad=1; fi
  done
  exit $bad
}

written_once() {
  [ -n "${1:-}" ] || usage
  g rev-parse -q --verify "$1^{commit}" >/dev/null || { echo "not a commit: $1" >&2; exit 2; }
  out=$(g diff --name-status --no-renames "$1" -- $FOLDERS | awk -F'\t' '$1 != "A" && $2 !~ /\/README\.md$/ { print $1 "\t" $2 }')
  [ -z "$out" ] && exit 0
  printf '%s\n' "$out" | awk -F'\t' '{ print ($1 == "D" ? "deleted: " : "changed: ") $2 }'
  echo "written once: these existed at $1 and have since changed; a correction is a new file"
  exit 1
}

arrived() {
  [ -n "${1:-}" ] && [ -n "${2:-}" ] || usage
  g rev-parse -q --verify "$1^{commit}" >/dev/null || { echo "not a commit: $1" >&2; exit 2; }
  t=$(mktemp); trap 'rm -f "$t"' EXIT
  g -c core.quotePath=false ls-tree -r --name-only "$1" -- $FOLDERS > "$t"   # names as find prints them, not quoted (s152)
  for d in $FOLDERS; do [ -d "$d" ] && find "$d" -type f -name '*.md'; done |
    if [ -s "$t" ]; then grep -vxF -f "$t"; else cat; fi |       # BusyBox grep prints nothing given an empty pattern file (s152)
    while IFS= read -r f; do
      b=${f##*/}
      case "$b" in README.md|"$2"-*) continue ;; esac
      echo "$f"
    done | sort
  exit 0
}

fresh() {
  if [ -d "$A/log" ]; then
    newest=$(for f in "$A"/log/s*-outcomes*.md; do
      [ -f "$f" ] || continue
      b=${f##*/s}; printf '%s\n' "$b" | sed -n 's/^\([0-9][0-9.]*\)-outcomes.*/\1/p; s/^\([0-9][0-9]*\)-[0-9][0-9]*-outcomes.*/\1/p'
    done | sort -n | tail -1)
  elif [ -f "$A/log.md" ]; then
    newest=$(awk '$1 == "Session" && $2 ~ /^[0-9]/ { print $2 + 0 }' "$A/log.md" | sort -n | tail -1)   # "Session 12 outcomes", "Session 12 (date): ..." (s153)
  else
    echo "no log: neither $A/log/ nor $A/log.md"; exit 1
  fi
  shown=${newest:+s$newest}; shown=${shown:-none yet}   # a new project's log has no entry before its first close
  echo "newest: $shown"
  [ -f "$A/session-ledger.md" ] || exit 0
  # The ledger's session lines, read by field so `CLOSED s3` with nothing after it counts too.
  # Prints the newest session closed, then the last line's session if that line opened or reopened one.
  set -- $(awk '{ sub(/\r$/, "") }
    ($1 == "OPENED" || $1 == "REOPENED" || $1 == "CLOSED") && $2 ~ /^s[0-9]+$/ {
      n = substr($2, 2) + 0; last = $1; at = n; if ($1 == "CLOSED" && n > c) c = n }
    END { print c + 0, (last == "OPENED" || last == "REOPENED") ? at : 0, (last == "REOPENED") ? at : 0 }' "$A/session-ledger.md")
  closed=$1; open=$2; reopened=$3
  if awk -v c="$closed" -v n="${newest:-0}" 'BEGIN { exit !(c + 0 > n + 0) }'; then
    echo "skipped close: the ledger closed s$closed, and the newest log entry is $shown"
    exit 1
  fi
  if awk -v o="$open" -v n="${newest:-0}" 'BEGIN { exit !(o + 0 > n + 0) }'; then
    echo "skipped close: the ledger opened s$open and has no CLOSED after it, and the newest log entry is $shown (unless s$open is the session running now and has not written its entry yet)"
    exit 1
  fi
  if [ "$reopened" != 0 ]; then
    echo "skipped close: the ledger reopened s$reopened and has no CLOSED after it (unless s$reopened is the session running now, between its reopen and its second close)"
    exit 1
  fi
  exit 0
}

stamps() {
  bad=0
  for spec in "part1 $A/workflow.md <!--" "claude-md CLAUDE.md <!--" "agents-md AGENTS.md <!--" \
              "state-check $A/scripts/state-check.sh #" "build-index $A/scripts/build-index.sh #" \
              "check-entries $A/scripts/check-entries.sh #"; do
    set -- $spec; name=$1; file=$2; open=$3
    case "$name" in claude-md|agents-md) tag="allostatik" ;; *) tag="allostatik-$name" ;; esac
    if [ ! -f "$file" ]; then                      # a fence or a script may be absent (Part 1); the routine may not
      [ "$name" = part1 ] || continue
      echo "region part1 ($file): the file is missing"; bad=1; continue
    fi
    # Marker lines are this region's own: its tag, then a space; an END is the tag alone, or in
    # markdown the tag and a space. So no region ends at another's END (s153).
    b=$(awk -v m="$open BEGIN $tag " 'index($0, m) == 1 { print NR; exit }' "$file")
    e=$(awk -v m="$open END $tag" -v o="$open" -v b="${b:-0}" '{ sub(/\r$/, "") }
      NR > b && ($0 == m || (o == "<!--" && index($0, m " ") == 1)) { print NR; exit }' "$file")
    if [ -z "$b" ]; then
      [ -z "$e" ] || { echo "region $name ($file): no BEGIN marker, only an END"; bad=1; continue; }
      case "$name" in
        claude-md|agents-md) continue ;;             # no markers: the adopter's own file, not a region
        part1) echo "region part1 ($file): no markers, so not the routine as shipped"; bad=1; continue ;;
        *) echo "region $name ($file): no BEGIN marker, so not the script as shipped"; bad=1; continue ;;
      esac
    fi
    [ -n "$e" ] || { echo "region $name ($file): a BEGIN marker with no END"; bad=1; continue; }
    if [ "$open" = "#" ]; then                     # a script runs whole, so nothing but its #! line may sit outside the region (s152)
      x=$(awk -v b="$b" -v e="$e" '{ sub(/\r$/, "") } (NR < b && !(NR == 1 && /^#!/)) || (NR > e && NF) { print NR; exit }' "$file")
      [ -z "$x" ] || { echo "region $name ($file): line $x is outside its markers, so not the script as shipped"; bad=1; continue; }
    fi
    # the stamp is the marker's own field, the fifth, never a hash written later in its comment (s153)
    stamp=$(awk -v b="$b" 'NR == b { sub(/\r$/, ""); s = $5; if (substr(s, 1, 7) == "sha256:") print substr(s, 8); exit }' "$file")
    printf '%s\n' "$stamp" | grep -qx '[0-9a-f]\{12\}' || { echo "region $name ($file): no stamp on its BEGIN marker"; bad=1; continue; }
    # the body, CRLF read as LF and a lone CR kept as content, as the stamp's definition says (s153)
    hash=$(sed -n "$((b + 1)),$((e - 1))p" "$file" | awk '{ sub(/\r$/, ""); print }' | h12)
    printf '%s\n' "$hash" | grep -qx '[0-9a-f]\{12\}' ||    # else an empty hash matches any permission entry (s152)
      { echo "region $name ($file): no sha256 tool gave a hash here, so the check is un-runnable, not passed"; bad=1; continue; }
    [ "$hash" = "$stamp" ] && continue
    # a permission is one line naming the region and this hash, not marked superseded
    found=""
    for f in "$A"/decisions/*.md "$A/decisions.md"; do
      [ -f "$f" ] || continue
      grep -F "Upgrade-kept customization (region $name," "$f" | grep -F "sha256:$hash" | grep -vF '[SUPERSEDED' | grep -q . && { found=1; break; }
    done
    [ -n "$found" ] && continue
    echo "unrecorded fork: region $name ($file) hashes to $hash, its stamp says $stamp, and no permission entry names sha256:$hash"
    bad=1
  done
  exit $bad
}

converted() {
  [ -n "${1:-}" ] || usage
  g rev-parse -q --verify "$1^{commit}" >/dev/null || { echo "not a commit: $1"; exit 2; }
  T=$(mktemp -d) || exit 2
  trap 'rm -rf "$T"' EXIT
  # lines in a file: its newlines, plus one when the last byte is not a newline
  lines() { n=$(wc -l < "$1" | tr -d ' '); if [ -s "$1" ] && [ -n "$(tail -c 1 "$1")" ]; then n=$((n + 1)); fi; echo "$n"; }
  bad=0; seen=0
  for name in decisions observations log; do
    g show "$1:$A/$name.md" > "$T/old" 2>/dev/null || { echo "$name.md: not in $1, nothing to rebuild"; continue; }
    seen=1
    L="$A/record-conversion/$name.list"
    [ -f "$L" ] || { echo "$name.md: DIFFERENT (no $L)"; bad=1; continue; }
    : > "$T/new"; expect=1; lookup=0
    while read -r start path || [ -n "$start" ]; do   # a last line with no newline is still read (s153)
      [ -n "$start" ] || continue
      path=$(printf '%s' "$path" | tr -d '\r')
      case "$path" in                               # a piece is a record file, never an old file or one outside the record
        "$A"/decisions.md|"$A"/observations.md|"$A"/log.md|*..*) echo "$name.md: $path is not a piece"; bad=1; lookup=1; continue ;;
        "$A"/*) ;;
        *) echo "$name.md: $path is outside $A/"; bad=1; lookup=1; continue ;;
      esac
      [ -f "$path" ] || { echo "$name.md: missing piece $path"; bad=1; lookup=1; continue; }
      [ "$start" = "$expect" ] || { echo "$name.md: $path starts at line $start, but the piece before it ends at line $((expect - 1))"; lookup=1; }
      cat "$path" >> "$T/new"
      expect=$((start + $(lines "$path")))
    done < "$L"
    total=$(lines "$T/old")
    [ "$((expect - 1))" = "$total" ] || { echo "$name.md: the pieces end at line $((expect - 1)), the old file at $total"; lookup=1; }
    if cmp -s "$T/old" "$T/new"; then echo "$name.md: SAME"; else echo "$name.md: DIFFERENT"; bad=1; fi
    [ "$lookup" = 0 ] || { echo "$name.md: the list is not a lookup: a piece starts off its line"; bad=1; }
  done
  [ "$seen" = 1 ] || { echo "no old record file in $1: nothing was converted from it"; exit 1; }
  exit "$bad"
}

case "${1:-}" in
  shape) shape ;;
  written-once) shift; written_once "$@" ;;
  arrived) shift; arrived "$@" ;;
  fresh) fresh ;;
  stamps) stamps ;;
  converted) shift; converted "$@" ;;
  *) usage ;;
esac
# END allostatik-check-entries
