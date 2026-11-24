#!/bin/sh
# BEGIN allostatik-build-index v0.3.15 sha256:ab0987ffee92
# build-index.sh -- the record's index, built at the start of every session and never saved (D374).
#
# Why built and not saved: when every entry is its own file, a saved index goes stale the
# moment another lane merges an entry, and two lanes that both save it meet in one file. Built
# fresh from the entry files, it cannot be stale and nothing about it can conflict.
#
# Run from the project root:  sh allostatik/scripts/build-index.sh [ROOT]
# ROOT is the folder that holds the record, allostatik by default. It prints:
#   - one line per decision and observation file, "name · first sentence", with a flag when a
#     change file marks the entry amended, superseded, retired or corrected, flagged with the
#     latest such file's session (s150). An entry converted from the old files, named by its old
#     number (d034-, 034-), was edited in place before it became a file, so its own text can mark
#     it too: [AMENDED], [SUPERSEDED], [RETIRED], [CORRECTED] or [CLOSES], or [?revised] when its
#     prose says it was superseded, retired, reversed, replaced or is no longer so. Any other entry
#     was written once and never marks itself, so a flag in its text is a quote (s152).
#     A flag means the title alone is not safe to act on: read the entry first.
#     An empty file prints "name · [empty file]", as awk would otherwise skip it (s152).
#     An observation whose latest status is archived or merged prints "name · archived" or
#     "name · merged into NAME" instead of its sentence, as the saved index listed those by
#     number (s131): archiving takes a lesson out of what every session loads (s148).
#   - then one line per entry with change files, "name:", counting each event (fired, held,
#     applied, cited, named, broken) in sessions, not files, with the sessions listed; for an old
#     observation still open, the session its number was first seen in, where its count
#     starts; and the latest status
#     (archived, merged, promoted, revived, ...) with its date. A session is a file's
#     "sitting:"; a file with none counts as its own (D387). Two different statuses on that same
#     date print CLASH, for a person to settle, because the files cannot say which came first.
# Names sort by their number as a number: d11 before d100, s99 before s146, personnel-3 before
# personnel-12. A CRLF checkout reads as LF (s152).
# Shell and awk only, so it runs in any project (D287).

r="${1:-allostatik}"
[ -d "$r" ] || { echo "no $r/ here: run this from the project root, or name the record's folder" >&2; exit 2; }
tab=$(printf '\t')

settled() {   # "entry<TAB>archived" or "entry<TAB>merged into X": the latest dated status, no clash
  set --
  for f in "$r"/changes/*.md; do
    [ -f "$f" ] || continue
    case "$f" in */README.md) continue ;; esac
    set -- "$@" "$f"
  done
  [ $# -gt 0 ] || return 0
  awk '
  function take() {
    if (e == "" || w !~ /^(archived|merged|promoted|revived|unused)$/) return
    if (!(e in top) || d > top[e]) { top[e] = d; st[e] = w; into[e] = i; clash[e] = 0 }
    else if (d == top[e] && w != st[e]) clash[e] = 1
  }
  FNR == 1 { take(); e = w = d = i = "" }
  { sub(/\r$/, "") }                                   # a CRLF checkout reads as LF (s152)
  /^entry: / { e = substr($0, 8) }
  /^what: / { w = substr($0, 7) }
  /^date: / { d = substr($0, 7) }
  /^into: / { i = substr($0, 7) }
  END {
    take()
    for (x in st) if (!clash[x] && st[x] == "archived") print x "\tarchived"
                  else if (!clash[x] && st[x] == "merged") print x "\tmerged into " into[x]
  }' "$@"
}
SETTLED=$( [ -d "$r/changes" ] && settled )
export SETTLED

marked() {    # "entry<TAB>AMENDED s150": the latest change file saying the entry is not safe to act on alone
  set --
  for f in "$r"/changes/*.md; do
    [ -f "$f" ] || continue
    case "$f" in */README.md) continue ;; esac
    set -- "$@" "$f"
  done
  [ $# -gt 0 ] || return 0
  awk '
  function take() {
    if (e == "" || w !~ /^(amended|superseded|retired|corrected)$/) return
    if (!(e in top) || d >= top[e]) { top[e] = d; v = (s != "") ? s : d; mk[e] = toupper(w) ((v != "") ? " " v : "") ((i != "") ? " by " i : "") }
  }
  FNR == 1 { take(); e = w = d = s = i = "" }
  { sub(/\r$/, "") }
  /^entry: / { e = substr($0, 8) }
  /^what: / { w = substr($0, 7) }
  /^date: / { d = substr($0, 7) }
  /^sitting: / { s = substr($0, 10) }
  /^into: / { i = substr($0, 7) }
  END { take(); for (x in mk) print x "\t" mk[x] }' "$@"
}
MARKED=$( [ -d "$r/changes" ] && marked )
export MARKED

entries() {   # $1: decisions or observations
  set --; EMPTY=""
  for f in "$r/$kind"/*.md; do
    [ -f "$f" ] || continue
    case "$f" in */README.md) continue ;; esac
    if [ -s "$f" ]; then set -- "$@" "$f"; else b=${f##*/}; EMPTY="$EMPTY${b%.md}
"; fi                                                 # awk never sees an empty file, so it is listed by name (s152)
  done
  [ $# -gt 0 ] || [ -n "$EMPTY" ] || return 0
  [ $# -gt 0 ] || set -- /dev/null
  export EMPTY
  awk '
  BEGIN { m = split(ENVIRON["SETTLED"], z, "\n"); for (j = 1; j <= m; j++) { k = index(z[j], "\t"); if (k) ST[substr(z[j], 1, k - 1)] = substr(z[j], k + 1) } }
  BEGIN { m = split(ENVIRON["MARKED"], z, "\n"); for (j = 1; j <= m; j++) { k = index(z[j], "\t"); if (k) MK[substr(z[j], 1, k - 1)] = substr(z[j], k + 1) } }
  function emit(   s, t, b, i, n, key) {
    s = first; t = ""; b = ""
    if (substr(s, 1, 1) == "|") {                       # a decision row: the first cell is its title
      s = substr(s, 2); sub(/^ /, "", s)
      i = index(s, " | ")
      if (i) { t = substr(s, 1, i - 1); b = substr(s, i + 3) } else { t = s; b = "" }
      sub(/[ |]+$/, "", b); sub(/^[ \t]+/, "", t); sub(/[ \t]+$/, "", t)
    } else if (match(s, /^[0-9]+\.[ \t]+/)) {          # a numbered observation
      t = bold_or_sentence(substr(s, RLENGTH + 1)); b = BODY
    } else if (match(s, /^[ \t]*\*\*\(Candidate\) #[0-9]+ — /)) {
      t = bold("**" substr(s, RLENGTH + 1))
      if (t != "") { t = "**(Candidate) " substr(t, 3); b = BODY } else { t = "**(Candidate) " substr(s, RLENGTH + 1); b = "" }
    } else {
      t = bold_or_sentence(s); b = BODY
    }
    b = b rest
    if (stem in ST) t = ST[stem]                       # archived or merged: out of the load (s131)
    if (t == "") t = "**[no title on its first line]**"
    line(stem, t ((stem ~ /^d?[0-9][0-9][0-9]/) ? flag(b) : "") ((stem in MK) ? " **[" MK[stem] "]**" : ""))
  }
  function line(n, text,   key, num) {
    key = n; sub(/[0-9].*/, "", key)                   # what comes before the number: s, d, or a lane as personnel- (s152)
    num = substr(n, length(key) + 1); sub(/[^0-9].*/, "", num); if (num == "") num = 0
    printf "%s\t%s\t%s\t%s · %s\n", key, num, n, n, text
  }
  function bold(s,   pos, j, p, c) {                    # a bold title ends at the first ** before a space or the end
    BODY = ""
    if (substr(s, 1, 2) != "**") return ""
    pos = 3
    while ((j = index(substr(s, pos), "**")) > 0) {
      p = pos + j - 1; c = substr(s, p + 2, 1)
      if (c == "" || c == " " || c == "\t") { BODY = substr(s, p + 2); return substr(s, 1, p + 1) }
      pos = p + 1
    }
    j = index(substr(s, 3), "**")
    if (j) { BODY = substr(s, j + 4); return substr(s, 1, j + 3) }
    return ""
  }
  function bold_or_sentence(s,   t, pos, j, p, c) {   # else the first sentence: up to a full stop before a space or the end
    t = bold(s); if (t != "") return t
    pos = 1
    while ((j = index(substr(s, pos), ".")) > 0) {
      p = pos + j - 1; c = substr(s, p + 1, 1)
      if (c == "" || c == " " || c == "\t") { BODY = substr(s, p + 1); return substr(s, 1, p) }
      pos = p + 1
    }
    BODY = ""; return s
  }
  function flag(b,   k, w, x, s) {
    if (match(b, /\[(AMENDED|SUPERSEDED|RETIRED|CORRECTED|CLOSES)/)) {
      k = substr(b, RSTART + 1, RLENGTH - 1)
      w = substr(b, RSTART + RLENGTH, 40); x = index(w, "]"); if (x) w = substr(w, 1, x - 1)
      s = " " w " "
      if (match(s, /[^A-Za-z0-9_]s[0-9][0-9]?[0-9]?[^A-Za-z0-9_]/)) return " **[" k " " substr(s, RSTART + 1, RLENGTH - 2) "]**"
      if (match(w, /[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]/)) return " **[" k " " substr(w, RSTART, RLENGTH) "]**"
      return " **[" k "]**"
    }
    if (match(" " tolower(b) " ", /[^a-z0-9_](superseded|no longer|retired|reversed|obsolete|replaced by)[^a-z0-9_]/)) return " **[?revised]**"
    return ""
  }
  { sub(/\r$/, "") }
  FNR == 1 { if (stem != "") emit(); stem = FILENAME; sub(/.*\//, "", stem); sub(/\.md$/, "", stem); first = $0; rest = ""; next }
  { rest = rest "\n" $0 }
  END {
    if (stem != "") emit()
    m = split(ENVIRON["EMPTY"], z, "\n"); for (j = 1; j <= m; j++) if (z[j] != "") line(z[j], "**[empty file]**")
  }
  ' "$@" | sort -t "$tab" -k1,1 -k2,2n -k3,3 | cut -f4-
}

echo "# Record index -- built from the entry files at this session's start, not saved"
for kind in decisions observations; do
  [ -d "$r/$kind" ] || continue
  echo; echo "## ${kind}"; echo
  entries
done

set --
for f in "$r"/changes/*.md; do
  [ -f "$f" ] || continue
  case "$f" in */README.md) continue ;; esac
  set -- "$@" "$f"
done
[ $# -gt 0 ] || exit 0
echo; echo "## changes"; echo
awk '
function pre(x,   k) { k = x; sub(/[0-9].*/, "", k); return k }
function num_of(x,   v) { v = x; sub(/^[^0-9]*/, "", v); sub(/[^0-9].*/, "", v); return v + 0 }
function lt(a, b) { return pre(a) < pre(b) || (pre(a) == pre(b) && num_of(a) < num_of(b)) }
function ins(l, x,   a, k, m, out, done) {   # x into a space-separated list, kept in session order
  m = split(l, a, " "); out = ""; done = 0
  for (k = 1; k <= m; k++) { if (!done && lt(x, a[k])) { out = out " " x; done = 1 }; out = out " " a[k] }
  if (!done) out = out " " x
  return substr(out, 2)
}
function take(   u) {
  if (e == "" || w == "") return
  seen[e] = 1
  if (w == "first-seen") { fs[e] = (s != "") ? s : d; return }
  if (w == "fired" || w == "held" || w == "applied" || w == "cited" || w == "named" || w == "broken") {
    u = (s != "") ? s : fn                    # one count per session; a file naming none is its own
    if (!((e, w, u) in met)) {
      met[e, w, u] = 1; n[e, w]++
      if (s != "") ls[e, w] = ((e, w) in ls) ? ins(ls[e, w], s) : s
    }
    return
  }
  if (w ~ /^(amended|superseded|retired|corrected)$/) return   # a flag on the entry line itself, not a status (s150)
  if (!(e in top) || d > top[e]) { top[e] = d; st[e] = w; into[e] = i; also[e] = "" }
  else if (d == top[e] && w != st[e] && index(" " also[e] " ", " " w " ") == 0) also[e] = also[e] " " w
}
FNR == 1 { take(); e = w = d = i = s = ""; fn = FILENAME }
{ sub(/\r$/, "") }
/^entry: / { e = substr($0, 8) }
/^what: / { w = substr($0, 7) }
/^date: / { d = substr($0, 7) }
/^into: / { i = substr($0, 7) }
/^sitting: / { s = substr($0, 10) }
END {
  take()
  split("fired held applied cited named broken", ev, " ")
  for (x in seen) {
    out = ""
    for (k = 1; k <= 6; k++) if ((x, ev[k]) in n)
      out = out (out == "" ? "" : "; ") ev[k] " " n[x, ev[k]] "x" (((x, ev[k]) in ls) ? " (" ls[x, ev[k]] ")" : "")
    if (out != "" && (x in fs) && !(x in top)) out = "first seen " fs[x] "; " out   # where an open count starts
    if (x in top) {
      t = (also[x] != "") ? "CLASH: " st[x] " and" also[x] : st[x]
      t = t " (" top[x] ")"
      if (st[x] == "merged" && into[x] != "" && also[x] == "") t = t " into " into[x]
      out = out (out == "" ? "" : "; ") t
    }
    if (out == "") continue
    key = x; sub(/[0-9].*/, "", key); num = substr(x, length(key) + 1); sub(/[^0-9].*/, "", num); if (num == "") num = 0
    printf "%s\t%s\t%s\t%s: %s\n", key, num, x, x, out
  }
}' "$@" | sort -t "$tab" -k1,1 -k2,2n -k3,3 | cut -f4-
# END allostatik-build-index
