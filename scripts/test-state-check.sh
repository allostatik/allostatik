#!/bin/sh
# test-state-check.sh — the cases two fresh readers broke the clean-start reads with (s127),
# plus the plain ones, a branch that is only behind (s164), and the lanes reading, which a project
# without lanes.sh never meets (s172), run against
# templates/project-boilerplate/allostatik/scripts/state-check.sh.
# Every case builds its own repositories under a temp dir and asserts the verdict line and
# the exit status. POSIX sh; needs git and a sha256 tool. Run: sh scripts/test-state-check.sh
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SH=${SH:-sh}
SC=${STATE_CHECK:-$ROOT/templates/project-boilerplate/allostatik/scripts/state-check.sh}
BASE=$(mktemp -d); trap 'rm -rf "$BASE"' EXIT INT TERM HUP
export HOME=$BASE/home GIT_CONFIG_NOSYSTEM=1; unset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT; mkdir -p "$HOME"   # hermetic: no system, user or environment git config
git config --global user.name T; git config --global user.email t@example.invalid
git config --global init.defaultBranch main; git config --global commit.gpgsign false
git config --global protocol.file.allow always
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok    %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$*"; }

mk() {  # mk <name> [branch]: $BASE/<name>/remote.git + $BASE/<name>/proj — one commit, tag v1, all pushed
  d=$BASE/$1; mkdir -p "$d"; git init -q --bare "$d/remote.git"
  git clone -q "$d/remote.git" "$d/proj" 2>/dev/null
  ( cd "$d/proj" && git checkout -q -b "${2:-main}" && mkdir allostatik && printf '# wf\n' > allostatik/workflow.md \
    && echo a > a.txt && git add -A && git commit -q -m init && git push -q -u origin "${2:-main}" \
    && git tag -a v1 -m v1 && git push -q origin v1 ) 2>/dev/null
}
table() {  # table <proj> <row>...   each row "path|storage"; writes Part 2's § Repositories
  p=$1; shift
  { printf '# Workflow\n\nbody\n\n## Repositories\n\nprose\n\n| Repository | Storage | Why a session writes here |\n|---|---|---|\n'
    for r in "$@"; do printf '| `%s` | `%s` | why |\n' "${r%%|*}" "${r#*|}"; done
    printf '\n## Next section\n\n| not | a | row |\n'; } > "$p/allostatik/workflow.md"
}
settle() { ( cd "$1" && git add -A && git commit -q -m settle && git push -q origin HEAD ) 2>/dev/null; }
# expect <case> <project> <exit> <pattern> [pattern...]: every pattern must match the output
expect() {
  c=$1; p=$2; want=$3; shift 3
  out=$($SH "$SC" "$p" 2>&1); got=$?
  fails=''
  [ "$got" -eq "$want" ] || fails="exit $got, wanted $want"
  for pat in "$@"; do printf '%s\n' "$out" | grep -q -- "$pat" || fails="${fails:+$fails; }no match for: $pat"; done
  if [ -z "$fails" ]; then ok "$c"; else bad "$c — $fails"; printf '%s\n' "$out" | sed 's/^/        | /'; fi
}
# never <case> <project> <pattern>: nothing in the output matches, in any letter case. The output is
# read without this run's own folder, whose name the test did not choose and may hold the word.
BASEP=$(cd "$BASE" && pwd -P)
never() {
  out=$($SH "$SC" "$2" 2>&1 | A="$BASE" B="$BASEP" awk '
    BEGIN { a = ENVIRON["A"]; b = ENVIRON["B"]; if (length(a) < length(b)) { t = a; a = b; b = t } }
    { while ((i = index($0, a)) > 0) $0 = substr($0, 1, i - 1) substr($0, i + length(a))
      while ((i = index($0, b)) > 0) $0 = substr($0, 1, i - 1) substr($0, i + length(b))
      print }')
  if printf '%s\n' "$out" | grep -qi -- "$3"; then bad "$1 — a match for: $3"; printf '%s\n' "$out" | sed 's/^/        | /'; else ok "$1"; fi
}
# lanes_on <proj>: lanes are on where a project holds allostatik/scripts/lanes.sh. The check reads that
# the file is there and never runs it, so an empty script stands in for the real one.
lanes_on() { mkdir -p "$1/allostatik/scripts" && printf '#!/bin/sh\n' > "$1/allostatik/scripts/lanes.sh" && settle "$1"; }
# claim_x <proj> <folder>: a folder of its own on lane/x, whose lane file ends on a claim by the sitting x-1,
# as lanes.sh claim leaves it; not pushed
claim_x() {
  ( cd "$1" && git worktree add -q "$2" -b lane/x 2>/dev/null && cd "$2" && mkdir -p allostatik/lanes \
    && printf 'name: x\nparent: main\n\nclaimed x-1 2026-12-01 10:00 abc1234\n' > allostatik/lanes/x.md \
    && git add -A && git commit -q -m 'lanes: x-1 claims x' )
}

echo "state-check.sh: $SC"

# ---- the plain cases
mk clean; P=$BASE/clean/proj
expect "clean, pushed, no Repositories section: the project itself as remote origin" "$P" 0 '^OK      '
table "$P" "$P|remote origin"; settle "$P"
expect "clean, listed by absolute path" "$P" 0 "^OK      $P\$"
table "$P" "this project (the folder holding \`allostatik/\`)|remote origin"; settle "$P"
expect "a non-path first cell names the project" "$P" 0 '^OK      this project'
table "$P" "$P|remote origin" "$BASE/clean|remote origin"; settle "$P"
expect "a listed path that is not a repository is BLOCKED, not dirty" "$P" 2 '^BLOCKED .*/clean: could not read: remote: exit 128'

mk untracked; P=$BASE/untracked/proj; echo x > "$P/new.txt"
expect "an untracked file is dirt" "$P" 1 '^DIRTY .*1 uncommitted path(s)'

mk unpushed; P=$BASE/unpushed/proj; ( cd "$P" && echo b >> a.txt && git commit -q -am more )
expect "an unpushed commit: the branch is not at the push URL as the same object" "$P" 1 '^DIRTY .*not at .*remote.git as the same object: main'

mk untagged; P=$BASE/untagged/proj; ( cd "$P" && git tag -a v2 -m v2 )
expect "a tag the remote does not have is named, never judged: pushing one is the user's yes (0.6.0)" "$P" 0 '^OK .*tags not at .*remote.git: v2$'
( cd "$P" && git tag -a v3 -m v3 && echo b >> a.txt && git commit -q -am more )
expect "beside a commit that is not pushed, which still is judged" "$P" 1 '^DIRTY .*not at .*remote.git as the same object: main; tags not at .*remote.git: v2, v3$'
( cd "$P" && git push -q origin main v2 v3 2>/dev/null && git tag -f v2 >/dev/null 2>&1 )
expect "and one that differs from the remote's still is, too" "$P" 1 '^DIRTY .*as the same object: v2$'

mk detached; P=$BASE/detached/proj; ( cd "$P" && git checkout -q --detach )
expect "a detached HEAD" "$P" 1 '^DIRTY .*HEAD is detached'

mk stashed; P=$BASE/stashed/proj; ( cd "$P" && echo s >> a.txt && git stash -q )
expect "a real stash" "$P" 1 '^DIRTY .*a stash ref exists'

mk linked; P=$BASE/linked/proj; ( cd "$P" && git worktree add -q "$BASE/linked/wt" -b side 2>/dev/null )
expect "a linked worktree: two non-bare worktrees" "$P" 1 '^DIRTY .*2 non-bare worktree(s), expected 1'

# ---- storage, read against git
mk noremote; P=$BASE/noremote/proj; ( cd "$P" && git remote remove origin )
expect "declared remote origin, git lists nothing" "$P" 1 '^DIRTY .*declared `remote origin` but git remote lists nothing'
table "$P" "$P|local-only"; ( cd "$P" && git add -A && git commit -q -m t )
expect "local-only with no remote passes and says so" "$P" 0 '^OK .*local-only'
mk localonly; P=$BASE/localonly/proj; table "$P" "$P|local-only"; settle "$P"
expect "declared local-only, git lists a remote" "$P" 1 '^DIRTY .*declared `local-only` but git remote lists origin'
mk prefix; P=$BASE/prefix/proj; ( cd "$P" && git remote rename origin origin2 )
expect "declared remote origin, git lists only origin2: membership is by whole name" "$P" 1 '^DIRTY .*declared `remote origin` but git remote lists origin2'
mk badvalue; P=$BASE/badvalue/proj; table "$P" "$P|cloud"; settle "$P"
expect "a storage value of neither form fails" "$P" 1 "^DIRTY .*storage value 'cloud' is neither"

# ---- the readers' breaks
mk f1; P=$BASE/f1/proj; ( cd "$P" && git rev-parse HEAD > .git/MERGE_HEAD )
expect "F1: a merge left open on a clean tree" "$P" 1 '^DIRTY .*half-done operation: MERGE_HEAD'

mk f2; P=$BASE/f2/proj; ( cd "$P" && git update-index --assume-unchanged a.txt && echo hidden >> a.txt )
expect "F2: an edit under assume-unchanged is printed, not judged" "$P" 0 '^OK .*1 path(s) under hide bits: a.txt'

mk sub; mk f3; P=$BASE/f3/proj
( cd "$P" && git submodule add -q "$BASE/sub/remote.git" sub >/dev/null 2>&1 && git commit -q -m sub && git push -q origin main 2>/dev/null \
  && git config submodule.sub.ignore all && echo dirt >> sub/a.txt )
expect "F3: submodule dirt under ignore = all" "$P" 1 '^DIRTY .*1 uncommitted path(s)'

mk f5; P=$BASE/f5/proj; ( cd "$P" && git update-ref refs/stash HEAD )
expect "F5: a stash ref with no reflog" "$P" 1 '^DIRTY .*a stash ref exists'

mk f7; P=$BASE/f7/proj; git init -q --bare "$BASE/f7/elsewhere.git"
( cd "$P" && git remote set-url --push origin "$BASE/f7/elsewhere.git" )
expect "F7: the push URL differs from the fetch URL, and is empty" "$P" 1 '^DIRTY .*not at .*elsewhere.git as the same object: main; tags not at .*elsewhere.git: v1$'

mk f8; P=$BASE/f8/proj; ( cd "$P" && git remote set-url --push origin "$BASE/f8/no-such-repo.git" )
expect "F8: a dead push URL is BLOCKED (exit 128), never dirty" "$P" 2 '^BLOCKED .*could not read: ls-remote .*no-such-repo.git: exit 128'
out=$(sh "$SC" "$P" 2>&1); printf '%s\n' "$out" | grep -q 'DIRTY' && bad "F8: a dead URL was reported as dirt" || ok "F8: no DIRTY word on the blocked line"

mk f10; P=$BASE/f10/proj; git init -q --bare "$BASE/f10/other.git"
( cd "$P" && git remote add other "$BASE/f10/other.git" )
expect "F10 / B3-1: two remotes; the declared name is one of them" "$P" 0 '^OK      '

mk b11; P=$BASE/b11/proj; git init -q --bare "$BASE/b11/second.git"
( cd "$P" && git remote set-url --push origin "$BASE/b11/remote.git" && git remote set-url --add --push origin "$BASE/b11/second.git" )
expect "B1-1: two push URLs; the second lacks every ref" "$P" 1 '^DIRTY .*not at .*second.git as the same object: main; tags not at .*second.git: v1$'
( cd "$P" && git push -q "$BASE/b11/second.git" main v1 2>/dev/null )
expect "B1-1: both push URLs populated" "$P" 0 '^OK      '

mk b12; P=$BASE/b12/proj; ( cd "$P" && git config core.trustctime false )
expect "B1-2: a stat-trust setting is printed beside the verdict" "$P" 0 '^OK .*stat-trust settings: core.trustctime false'

mk b21; git clone -q --bare "$BASE/b21/remote.git" "$BASE/b21/main.git" 2>/dev/null
( cd "$BASE/b21/main.git" && git worktree add -q "$BASE/b21/wt" main 2>/dev/null )
expect "B2-1: a bare main repository plus one worktree is one non-bare worktree" "$BASE/b21/wt" 0 '^OK      '

mk b32; P=$BASE/b32/proj; ( cd "$P" && git branch v1 && git push -q origin refs/heads/v1 2>/dev/null )
expect "B3-2: a branch and a tag sharing a short name pair by full ref name" "$P" 0 '^OK      '
( cd "$P" && git commit -q --allow-empty -m e && git push -q origin main 2>/dev/null && git update-ref refs/heads/v1 HEAD )
expect "B3-2: the branch moved, the tag did not — only the branch is named" "$P" 1 '^DIRTY .*as the same object: v1$'

# ---- several repositories, the implicit project row, the path map
mk multi; P=$BASE/multi/proj; mk other; echo x > "$BASE/other/proj/new.txt"
table "$P" "$BASE/other/proj|remote origin"
out=$(sh "$SC" "$P" 2>&1); got=$?
if [ "$got" -eq 1 ] && printf '%s\n' "$out" | sed -n 1p | grep -q "^DIRTY   $P: 1 uncommitted" \
   && printf '%s\n' "$out" | sed -n 2p | grep -q '^DIRTY .*other/proj: 1 uncommitted'; then
  ok "the project itself is checked first when its row is missing; one line per repository"
else bad "implicit project row (exit $got)"; printf '%s\n' "$out" | sed 's/^/        | /'; fi
settle "$P"
table "$P" "$BASE/other/proj|remote origin" "$BASE/clean|remote origin"; settle "$P"
out=$(sh "$SC" "$P" 2>&1); got=$?
[ "$got" -eq 1 ] && ok "exit 1 when one line is DIRTY and another BLOCKED" || { bad "exit precedence: got $got"; printf '%s\n' "$out" | sed 's/^/        | /'; }

mk mapped; mkdir -p "$BASE/real"; mv "$BASE/mapped/proj" "$BASE/real/p1"
mk host; P=$BASE/host/proj; table "$P" "~/Projects/p1|remote origin"; settle "$P"
out=$(ALLOSTATIK_PATH_MAP="~/Projects=$BASE/real" sh "$SC" "$P" 2>&1); got=$?
if [ "$got" -eq 0 ] && printf '%s\n' "$out" | grep -q '^OK      ~/Projects/p1$'; then ok "ALLOSTATIK_PATH_MAP rewrites a leading prefix; the line keeps the path as stated"
else bad "path map (exit $got)"; printf '%s\n' "$out" | sed 's/^/        | /'; fi
out=$(sh "$SC" "$P" 2>&1); got=$?
[ "$got" -eq 2 ] && printf '%s\n' "$out" | grep -q '^BLOCKED ~/Projects/p1: could not read' && ok "without the map, ~ expands against HOME and the missing path is BLOCKED" || bad "unmapped ~ path (exit $got)"

# ---- no lanes: a project without allostatik/scripts/lanes.sh is read as 0.3.16 read it, and hears no word about lanes (s172)
mk two; P=$BASE/two/proj; ( cd "$P" && git worktree add -q "$BASE/two/wt" -b side 2>/dev/null && git push -q origin side 2>/dev/null )
expect "no lanes: a second folder is counted, in the words 0.3.16 shipped, and nothing more is said" "$P" 1 '^DIRTY .*2 non-bare worktree(s), expected 1$'
never  "no lanes: a second folder brings no word about a lane or a claim" "$P" 'lane\|claim\|held by'

mk own; P=$BASE/own/proj; ( cd "$P" && git checkout -q -b side )
expect "no lanes: the folder's own branch, holding nothing of its own, is not excused" "$P" 1 '^DIRTY .*not at .*remote.git as the same object: side$'
never  "no lanes: its own branch brings no word about a lane or a claim" "$P" 'lane\|claim\|held by'

mk named; P=$BASE/named/proj
( cd "$P" && git checkout -q -b lane/x && mkdir -p allostatik/lanes \
  && printf 'name: x\nparent: main\n\nclaimed x-1 2026-12-01 10:00 abc1234\n' > allostatik/lanes/x.md \
  && git add -A && git commit -q -m 'a lane file' && git checkout -q -b task/a main && mkdir -p allostatik/tasks \
  && printf '%s\n' '---' 'id: a' 'title: A task.' 'state: claimed' '---' > allostatik/tasks/a.md \
  && git add -A && git commit -q -m 'a task file' && git checkout -q main )
expect "no lanes: branches named like a lane and like a task are branches like any other" "$P" 1 '^DIRTY .*not at .*remote.git as the same object: lane/x, task/a$'
never  "no lanes: no claim is read from the files those branches hold" "$P" 'held by\|task a, claimed'

# ---- a branch that is only behind its remote copy is named as behind, in every project (s164)
mk behind; P=$BASE/behind/proj; git clone -q "$BASE/behind/remote.git" "$BASE/behind/second" 2>/dev/null
( cd "$BASE/behind/second" && echo b >> a.txt && git commit -q -am more && git push -q origin main ) 2>/dev/null
expect "only behind, not yet fetched: the remote's commit is not here, so the branch is named as before" "$P" 1 '^DIRTY .*not at .*remote.git as the same object: main$'
( cd "$P" && git fetch -q origin ) 2>/dev/null
expect "only behind, fetched, the folder on it: DIRTY, named as behind and by how much" "$P" 1 '^DIRTY .*behind .*remote.git: main by 1$'

mk behind2; P=$BASE/behind2/proj; ( cd "$P" && git branch other && git push -q origin other ) 2>/dev/null
git clone -q "$BASE/behind2/remote.git" "$BASE/behind2/second" 2>/dev/null
( cd "$BASE/behind2/second" && git checkout -q other && echo b >> a.txt && git commit -q -am more && git push -q origin other ) 2>/dev/null
( cd "$P" && git fetch -q origin ) 2>/dev/null
expect "only behind, fetched, a branch the folder is not on: printed, never judged" "$P" 0 '^OK .*other is behind .*remote.git by 1, unused here$'

mk moved; P=$BASE/moved/proj; git clone -q "$BASE/moved/remote.git" "$BASE/moved/second" 2>/dev/null
( cd "$BASE/moved/second" && echo b >> a.txt && git commit -q -am more && git push -q origin main && git tag -f v1 >/dev/null && git push -q -f origin v1 ) 2>/dev/null
( cd "$P" && { git fetch -q origin; git merge -q --ff-only origin/main; } ) >/dev/null 2>&1
expect "a tag is never only behind: one moved on the remote is DIRTY, as 0.3.16 read it" "$P" 1 '^DIRTY .*not at .*remote.git as the same object: v1$'

# ---- lanes on: the project holds allostatik/scripts/lanes.sh (s162 to s172)
mk held; P=$BASE/held/proj; lanes_on "$P"; claim_x "$P" "$BASE/held/wt"
expect "lanes on: a folder with a claim behind it is not dirt, and is named with its holder" "$P" 0 '^OK .*lane x, held by x-1, in worktree .*/held/wt' 'lane x, held by x-1, not at .*remote.git yet'
echo x > "$BASE/held/wt/new.txt"
expect "lanes on: what a held folder has not committed is its work in flight, printed, never judged" "$P" 0 '^OK .*/held/wt: 1 uncommitted path(s), work in flight of lane x, held by x-1'
table "$P" "$BASE/two/proj|remote origin"; settle "$P"
expect "lanes are asked of each repository read: a listed one without lanes.sh is still counted" "$P" 1 '^OK .*/held/proj: .*lane x, held by x-1' '^DIRTY .*/two/proj: 2 non-bare worktree(s), expected 1$'

mk stray; P=$BASE/stray/proj; lanes_on "$P"; ( cd "$P" && git worktree add -q "$BASE/stray/wt" -b side 2>/dev/null && git push -q origin side 2>/dev/null )
expect "lanes on: a folder with no claim behind it is dirt, and the line says which" "$P" 1 "^DIRTY .*/stray/wt, on side, has no lane's claim behind it\$"

mk fresh; P=$BASE/fresh/proj; lanes_on "$P"; ( cd "$P" && git checkout -q -b side )
expect "lanes on: the folder's own branch, holding nothing of its own, is a session not yet in a lane" "$P" 0 '^OK .*on side, a session not yet in a lane'

# ---- text that is someone else's: a repository can come from anyone (0.5.1)
mk bare; P=$BASE/bare/proj; M=$BASE/bare/ran
git init -q --bare "$P/docs/sample"; rm -rf "$P/docs/sample/hooks"; touch "$P/docs/sample/objects/.keep" "$P/docs/sample/refs/.keep"
printf '[core]\n\trepositoryformatversion = 0\n\tbare = true\n\tsshCommand = "touch %s; false"\n[remote "origin"]\n\turl = ssh://example.invalid/x\n' "$M" > "$P/docs/sample/config"
table "$P" './docs/sample|remote origin' './docs/sample/refs|remote origin'; settle "$P"
expect "a bare repository committed as plain files, and a folder in it, are never read" "$P" 2 '^OK .*/bare/proj' '^BLOCKED ./docs/sample: could not read: a repository with no .git' '^BLOCKED ./docs/sample/refs: '
mkdir -p "$P/web/head"; echo x > "$P/web/head/k"; ( cd "$P" && git add -A && git commit -q -m head && git push -q ) >/dev/null 2>&1; ln -s "$P/web" "$BASE/bare/web"
expect "a folder named head, which a Mac finds as HEAD, makes no repository of the one that holds it (F3)" "$P/web" 0 '^OK '
[ ! -e "$M" ] && ok "and the command its config names did not run" || bad "the bare repository's config ran a command"
mk token; P=$BASE/token/proj; git -C "$P" remote set-url origin "https://user:FAKE-TOKEN-1@127.0.0.1:1/x.git"
expect "a remote that cannot be read is named" "$P" 2 '^BLOCKED .*ls-remote https://127.0.0.1:1/x.git'
never "without the token its URL carries" "$P" 'FAKE-TOKEN'
mk token2; P=$BASE/token2/proj; git -C "$P" config "url.$BASE/token2/remote.git.insteadOf" "https://FAKE-TOKEN-2@host.invalid/x.git"
echo b >> "$P/a.txt"; git -C "$P" commit -q -am more
expect "a branch not yet pushed is named as before" "$P" 1 '^DIRTY .*not at .* as the same object: main'
mk oddname; P=$BASE/oddname/proj; lanes_on "$P"; git -C "$P" branch 'task/x;touch${IFS}MARKER'; git -C "$P" branch task/plain
expect "a finished branch is named, with its command only where its name is plain" "$P" 0 'task/plain holds nothing not on origin already: delete it with git branch -d task/plain' 'MARKER holds nothing not on origin already: delete it'
never "and an odd name is put in no command" "$P" 'git branch -d task/x'
mk forged; P=$BASE/forged/proj; lanes_on "$P"; claim_x "$P" "$BASE/forged/wt"
( cd "$BASE/forged/wt" && printf 'claimed x-1\\nOK\\0040forged 2026-01-01 10:00\n' >> allostatik/lanes/x.md && git commit -q -am forge ) 2>/dev/null
expect "a \\n in a lane file stays on its line" "$P" 0 '^OK .*held by x-1.nOK.0040forged, in worktree'
never "and starts none of its own" "$P" '^OK forged'

# ---- the file itself
if command -v sha256sum >/dev/null 2>&1; then SUM="sha256sum"; else SUM="shasum -a 256"; fi
stamp=$(sed -n '2s/.*sha256:\([0-9a-f]\{12\}\).*/\1/p' "$SC")
body=$(awk 'NR == 2 { s = 1; next } /^# END allostatik-state-check$/ { s = 0 } s' "$SC" | sed 's/\r$//' | $SUM | cut -c1-12)
[ "$stamp" = "$body" ] && ok "the BEGIN stamp matches the body hash ($body)" || bad "stamp $stamp != body hash $body — edited without scripts/stamp-regions.py --write"
[ "$(sed -n '1p' "$SC")" = "#!/bin/sh" ] && ok "line 1 is the sh shebang, line 2 the BEGIN marker" || bad "line 1 is not #!/bin/sh"
[ "$(tail -n 1 "$SC")" = "# END allostatik-state-check" ] && ok "the END marker is the last line" || bad "last line is not the END marker"
sh -n "$SC" && ok "parses under sh" || bad "does not parse under sh"
grep -n 'python\|perl\|node\|ruby' "$SC" | grep -v '^[0-9]*:#' >/dev/null && bad "calls something other than shell and git" || ok "shell and git only — no other runtime named"

echo "passed: $PASS  failed: $FAIL"
[ "$FAIL" -eq 0 ]
