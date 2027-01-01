#!/bin/sh
# BEGIN allostatik-lanes v0.6.1 sha256:7135bea1a206
# lanes.sh — the lane steps. Several sessions work one
# project at once, each in its own lane, and none waits on another's close. A lane is a branch,
# lane/NAME, and a file, allostatik/lanes/NAME.md, that only that lane writes.
#
#   claim LANE SITTING          Hold LANE for SITTING (LANE-N, as alpha-1; the session lane's
#                               are s<N>, as s12): put the session on lane/LANE and commit a
#                               "claimed" line naming the parent's commit it began from. Refuses a
#                               lane another sitting holds, naming it; the holder's own name
#                               anywhere but where its folder is, naming resume; a lane whose ended
#                               sitting's folder is still in place; a sitting number below the
#                               lane's next; and a session whose branch holds uncommitted changes
#                               or commits not on the remote, naming them. Where LANE's last pull
#                               request was merged by squash or rebase, it first pulls main into
#                               the lane, which repairs it, and says so; so does reopen.
#
# No step moves a main checkout's branch. Run in one, claim, reopen, resume and
# child make the session's own folder, .claude/worktrees/SITTING, on the lane's branch, and work
# there; release works in a short-lived folder it removes. A session then works in its folder. Run in
# a folder of its own (a linked worktree), every step works in place, as before.
#   next LANE                   The name of LANE's next sitting; refused while LANE is held.
#   resume LANE SITTING.N       On the user's say-so, continue SITTING, which still holds LANE, in
#                               a new conversation after its own ended unfinished: commit
#                               "resumed SITTING.N". Its entries keep SITTING's name.
#                               Run in the main checkout where SITTING's folder is, it writes there.
#   end LANE SITTING            Commit an "ended" line: SITTING's work on LANE is finished. Refuses
#                               until its log entry, log/SITTING-outcomes.md, is committed.
#   reopen LANE SITTING         Hold LANE again for SITTING, the sitting that last ended on it, when
#                               work goes on after its close: commit "claimed SITTING ... reopened".
#                               The close then runs again (Part 1 close step 5). Run in the main
#                               checkout where SITTING's folder is still in place, it writes there.
#   release LANE WHO REASON     Free a held lane whose session can't end it (it died, or the
#                               work moved surfaces): commit "released SITTING by WHO: REASON".
#   list                        The lanes in flight, pushed and not merged into main: who holds
#                               each and since when, or that an ended one waits on its merge, any
#                               lane still held though the work it pushed is merged, any
#                               "Question for" line its file holds, any
#                               merge or push its last close left owed, and the files each changed;
#                               a lane merged by squash or rebase is named as that, with no files. Workers too, on task/ID or worktree-ID,
#                               until merged into their parent.
#   check LANE                  The end check, run after pulling the parent; check session is the
#                               session lane's. Refuses a lane
#                               behind its parent, or one that changed an entry already written,
#                               wrote an old record file beside the entry folders,
#                               wrote the ledger, wrote another lane's file, or holds a plan.md
#                               that lost a change git's own merge keeps, naming each. On
#                               a pass, lists the entries and plan.md changes that arrived from
#                               other lanes since this one began, never its own.
#   child PARENT CHILD SITTING  Start lane CHILD from PARENT's pushed work, so a session that
#                               finds PARENT held need not wait for it.
#   merge CHILD                 Merge a finished child into its parent's branch, after the end
#                               check, while the parent may still be held. Run in the child's own
#                               folder; where the parent's sitting has its branch in a folder of its
#                               own, the merge is that sitting's to run, and the step says so.
#
# It reads what the session last fetched (origin/*) and pushes nothing: the session pushes, at
# once where it can and at its close where it can't. It commits only the lane file, so
# nothing else the session has staged goes in with it. In a copy whose origin follows only some
# branches, as git clone --single-branch or --depth 1 makes, or whose lanes, or origin's branches,
# have their history cut short, no step runs: it says so, and names the command that mends the copy.
#
# A lane file, as the steps write it:
#   name: alpha
#   parent: main
#
#   claimed alpha-1 2026-12-01 16:40 1a2b3c4
#   ended alpha-1 2026-12-01 17:10
# Its last claimed, ended or released line is the lane's state, and claimed means held. A lane
# writes its own changes to shared files such as plan.md. In a project with lanes every
# session works in a lane, the everyday one in the session lane, lane/session, whose sittings keep
# s<N>; no session works on main, and no lane writes the ledger, which stands frozen.
#
# Exit 0 pass, 1 refused, 2 usage, or a step that could not run here: a git that stopped before it
# answered is never read as no branch, no file or nothing changed. So no git call goes straight
# into a pipe, whose exit is its last command's, and every $( ) whose answer decides something is
# followed by || exit or || dead. Shell and git only, so it runs in any project.

A=allostatik
CE="$A/scripts/check-entries.sh"
MAIN=main
SL=session                         # the session lane, the everyday sessions' lane
TAB=$(printf '\t')
g() { git --no-optional-locks -c safe.bareRepository=explicit -c core.quotePath=false "$@"; }   # never by the config of a repository committed as plain files (git 2.38 on)
echo() { printf '%s\n' "$*"; }   # sh's own turns a \n in a file's text into a new line, which would read as this script's
usage() { echo "usage: sh $A/scripts/lanes.sh claim LANE SITTING | next LANE | resume LANE SITTING.N | end LANE SITTING | reopen LANE SITTING | release LANE WHO REASON | list | check LANE | child PARENT CHILD SITTING | merge CHILD" >&2; exit 2; }
die() { echo "$*" >&2; exit 1; }
un_run() { echo "$*" >&2; exit 2; }
dead() { un_run "lanes: un-runnable, not passed: git $1 stopped before it could answer. Run the step again"; }
asks() {   # a question git answers with its exit: 0 yes, 1 no, and any other is no answer at all
  g "$@" >/dev/null; gx=$?
  [ $gx -le 1 ] || dead "$1"
  return $gx
}
now() { date '+%Y-%m-%d %H:%M'; }
# One byte that is no text where this runs, an e-acute from an old editor in a UTF-8 shell say, stops macOS's awk, sed,
# grep and cut partway, and half a reading passed for a whole one: the end check missed plan.md text a merge had lost,
# and next named a sitting already used. So they read by bytes. What they look for is ASCII, and is the same read so.
awk() { LC_ALL=C command awk "$@"; }
sed() { LC_ALL=C command sed "$@"; }
grep() { LC_ALL=C command grep "$@"; }
tr() { LC_ALL=C command tr "$@"; }
cut() { LC_ALL=C command cut "$@"; }
# as_here PROGRAM ARGUMENT... < INPUT: for the few that count characters, order lines, or look for a blank, which some
# places hold a no-break space to be. It reads as this shell's locale does, and by bytes only where that stopped.
as_here() (
  i=$(cat) || exit
  o=$(echo "$i" | command "$@" 2>/dev/null) || o=$(echo "$i" | LC_ALL=C command "$@") || exit
  [ -z "$o" ] || echo "$o"
)

top=$(g rev-parse --show-toplevel 2>/dev/null) || { echo "lanes: not inside a git repository" >&2; exit 2; }
cd "$top" || exit 2
# Every path below is read from the repository's top folder. A project kept in a folder inside its
# repository would have its lane files written beside that folder, and its sittings counted from one.
[ -f "$A/scripts/lanes.sh" ] || { echo "lanes: no $A/scripts/lanes.sh at the top of this repository, $top. Lanes need the project at its repository's top folder: this one sits in a folder inside it, or lanes are not on here. Nothing changed" >&2; exit 2; }

# --- names and refs ------------------------------------------------------------------------
name_ok() {   # one line of lower-case words and digits joined by hyphens
  case "$1" in *"
"*) return 1 ;; esac
  printf '%s\n' "$1" | grep -Eqx '[a-z0-9]+(-[a-z0-9]+)*'
}
sitting_ok() {   # $2 is $1-N, or s<N> on the session lane
  if [ "$1" = "$SL" ]; then printf '%s\n' "$2" | grep -Eqx 's[0-9]+'; return; fi
  case "$2" in "$1"-*) printf '%s\n' "${2#"$1"-}" | grep -Eqx '[0-9]+' ;; *) return 1 ;; esac
}
sitting_of() { if [ "$1" = "$SL" ]; then echo "s$2"; else echo "$1-$2"; fi; }   # lane $1's sitting number $2
sitting_number() { if [ "$1" = "$SL" ]; then echo "${2#s}"; else echo "${2#"$1"-}"; fi; }   # its inverse
need_sitting() { sitting_ok "$1" "$2" || { echo "lanes: a sitting of $1 is $(sitting_of "$1" N), as $(sitting_of "$1" 1); got '$2'" >&2; exit 2; }; }
one_line() { case "$1" in *"
"*|"") usage ;; esac; }
lf() { echo "$A/lanes/$1.md"; }
has() { asks rev-parse -q --verify "$1^{commit}"; }
there() { asks rev-parse -q --verify "$1:$2"; }             # commit $1 holds a file at path $2
file_at() { ! there "$1" "$2" || g show "$1:$2" || dead show; }   # that file, or nothing where there is none
rev() {   # the commit $1 names, or nothing where there is none, as before a first commit
  rv=$(g rev-parse -q --verify "$1"); gx=$?
  [ $gx -le 1 ] || dead rev-parse
  echo "$rv"
}
anc() { asks merge-base --is-ancestor "$1" "$2"; }          # $1 is in $2's history
branch() {   # the branch this folder is on, or nothing on a detached HEAD
  bn=$(g symbolic-ref -q --short HEAD); gx=$?
  [ $gx -le 1 ] || dead symbolic-ref
  echo "$bn"
}
on_lane() { here=$(branch) || exit; here=${here:-a detached HEAD}; [ "$here" = "lane/$1" ]; }   # and $here, for the message
state_of() { grep -E '^(claimed|resumed|ended|released) ' | tail -n 1; }   # reads a lane file
parent_of() { sed -n 's/^parent: //p' | head -n 1; }                # reads a lane file
held_by() {   # a resumed line, "resumed alpha-1.2", holds for its sitting, alpha-1
  case "$1" in
    "claimed "*) echo "$1" | cut -d' ' -f2 ;;
    "resumed "*) echo "$1" | cut -d' ' -f2 | sed 's/\.[0-9]*$//' ;;
  esac
}
in_main() {   # a main checkout, no session's own folder
  own=$(g rev-parse --git-dir) && all=$(g rev-parse --git-common-dir) || dead rev-parse
  [ "$own" = "$all" ]
}
merging() { mh=$(g rev-parse --git-path MERGE_HEAD) || dead rev-parse; [ -e "$mh" ]; }
held_in() {   # the folder that has branch $1 checked out, if any
  wl=$(g worktree list --porcelain) || dead worktree
  printf '%s\n' "$wl" | awk -v B="branch refs/heads/$1" '/^worktree / { p = substr($0, 10) } $0 == B { print p }'
}
parent_commit() {   # $1 lane, $2 its file's text: its parent's commit as last fetched, short
  pp=$(printf '%s\n' "$2" | parent_of); [ -n "$pp" ] || pp=$MAIN
  pp=$(parent_ref "$pp")
  ! has "$pp" || g rev-parse -q --short --verify "$pp^{commit}" || dead rev-parse
}
hdr() { awk 'NR == 1 && $0 == "---" { h = 1; next } h && $0 == "---" { exit } h'; }   # a task file's header

# The tasks in this folder whose parent is lane $1 and whose state is claimed or review: workers a
# lane may not end or merge without (releasing one is the user's call).
live_workers() {
  for tf in "$A"/tasks/*.md; do
    [ -f "$tf" ] || continue
    th=$(hdr < "$tf")
    printf '%s\n' "$th" | grep -qx "parent: $1" || continue
    printf '%s\n' "$th" | grep -Eqx 'state: (claimed|review)' || continue
    tn=${tf##*/}; echo "${tn%.md}"
  done
}
worker_msg() {   # $1 lane, $2 its live workers
  echo "lane/$1 still has a live worker: $(echo $2). Merge it into lane/$1 (verify it, git merge --no-ff <the commit you verified>, mark its task done), or bring its release to the user, whose call it is"
}

parent_ref() { if [ "$1" = "$MAIN" ]; then echo "refs/remotes/origin/$MAIN"; else echo "refs/remotes/origin/lane/$1"; fi; }

# The newest view of lane $1's branch this session has: its own when that holds origin's, else
# origin's. Empty when neither exists, or when it is already merged into main: a lane claimed
# again after its pull request merged starts fresh from main.
lane_ref() {
  lo="refs/heads/lane/$1"; re="refs/remotes/origin/lane/$1"; r=""
  if has "$lo" && { ! has "$re" || anc "$re" "$lo"; }; then r=$lo
  elif has "$re"; then r=$re; fi
  if [ -n "$r" ] && has "refs/remotes/origin/$MAIN" && anc "$r" "refs/remotes/origin/$MAIN"; then r=""; fi
  echo "$r"
}

# Lane $1's file as the newest view has it, falling back to main's copy.
lane_text() {
  r=$(lane_ref "$1") || exit
  [ -n "$r" ] || r="refs/remotes/origin/$MAIN"
  file_at "$r" "$(lf "$1")"
}

# Lane $1's work is in main and its commits are not: main holds the lane's file as
# ref $2 has it, though $2 is not in main's history, nor main in $2's. Only a lane writes its file,
# so its pull request was merged by squash or rebase. Caught here, in the project, so that nothing
# rests on a setting at the remote.
squashed() {
  om="refs/remotes/origin/$MAIN"
  has "$om" && has "$2" && there "$2" "$(lf "$1")" || return 1
  anc "$2" "$om" && return 1
  anc "$om" "$2" && return 1
  sa=$(rev "$om:$(lf "$1")") && sb=$(rev "$2:$(lf "$1")") || exit
  [ "$sa" = "$sb" ]
}

# Repair the squashed lane $1, here on its branch, before step $2 writes its line: pull main in. The
# lane then holds main, its push is an ordinary one, and its next pull request shows only new work.
# Pulled after the line instead, main clashes on the lane's own file (measured).
rejoin() {
  why="lane/$1's last pull request was merged by squash or rebase, so $MAIN holds its work without its commits"
  if g merge -q --no-edit -m "lanes: $1 rejoins $MAIN after a squash or rebase merge" "refs/remotes/origin/$MAIN" >/dev/null 2>&1; then
    echo "$2: $why. Pulled $MAIN into lane/$1 to repair it: its next pull request shows only new work, and its earlier commits sit in history twice. Merge that one with a merge commit."
    return 0
  fi
  die "$2: $why, and $MAIN has since changed the same lines. The pull of $MAIN that repairs it stopped on a clash, in $(pwd):
$(g diff --name-only --diff-filter=U | sed 's/^/    /')
Bring each to the user, settle it there, commit, and run the $2 again there."
}

# A merge left unfinished on the lane, as a repair that clashed leaves one: step $2 waits for it.
no_merge_open() {
  ! merging ||
    die "$2: a merge into lane/$1 is not finished here. Settle each clash and commit, or git merge --abort; then $2 again"
}

# Put the session on lane/$1 holding $2's work: the local branch, made or fast-forwarded.
to_lane() {
  if in_main && ! on_lane "$1"; then
    die "lanes: this step would move the main checkout to lane/$1; a step works in a session's own folder there"
  fi
  on_lane "$1" || nothing_left "lane/$1"
  if has "refs/heads/lane/$1"; then
    on_lane "$1" || g checkout -q "lane/$1" || die "lanes: could not switch to lane/$1"
    [ "$2" = "refs/heads/lane/$1" ] || g merge -q --ff-only "$2" ||
      die "lanes: lane/$1 here and ${2#refs/remotes/} have both moved; merge them first"
  else
    g checkout -q -b "lane/$1" "$2" || die "lanes: could not make lane/$1 from ${2#refs/remotes/}"
  fi
}

# Append line $2 to lane $1's file and commit that file alone, with message $3.
own_file() {   # git carries links: one at a lane's file, or its folder, would have a step write outside the project
  [ ! -L "$1" ] && [ ! -L "$A/lanes" ] || die "lanes: $1 is a link, or its folder is, and a lane file is the project's own, so none was written. Take the link out, and any folder this step made (git worktree list), then run it again"
}
trail() {
  f=$(lf "$1"); own_file "$f"
  if [ -s "$f" ] && [ -n "$(tail -c 1 "$f")" ]; then echo >> "$f"; fi
  printf '%s\n' "$2" >> "$f"
  g add -- "$f" && g commit -q -m "$3" -- "$f" || die "lanes: could not commit $f"
}

new_file() {   # $1 lane, $2 parent
  own_file "$(lf "$1")"
  mkdir -p "$A/lanes" && printf 'name: %s\nparent: %s\n\n' "$1" "$2" > "$(lf "$1")"
}

# A lane's name is words. No hyphen-separated part of it may be digits, or s or d and digits: a
# sitting is LANE-N and an entry's file name starts with its sitting, so lane alpha-1-docs would
# read as sitting alpha-1's, and lane s12-docs as session s12's. A taken name gets a
# word instead, as alpha-docs rather than alpha-2. The main branch's name is no lane's.
fresh_name() {
  if printf '%s\n' "$1" | tr '-' '\n' | grep -Eq '^[sd]?[0-9]'; then
    echo "lanes: '$1' has a part that starts with digits, or s or d and digits, which reads as a sitting or an entry's handle; a taken name gets a word instead, as alpha-docs rather than alpha-2" >&2; exit 2
  fi
  [ "$1" != "$MAIN" ] || { echo "lanes: no lane is named $MAIN, the main branch's name" >&2; exit 2; }
  [ "$1" != "$SL" ] || { echo "lanes: $SL is the session lane's name, a lane of its own under $MAIN; a new lane or a child takes another" >&2; exit 2; }
}

# A switch of branch carries uncommitted changes with it and leaves unpushed commits behind, both
# without a word (measured). So every switch a step makes comes through here first, and
# refuses, naming them. Commits a lane branch holds are not left behind: they are that lane's work
# in flight, which a child's merge carries into its parent. $1 the branch being switched to.
nothing_left() {
  rs=$(g remote) || dead remote
  printf '%s\n' "$rs" | grep -qx origin ||
    die "lanes: this repository has no remote named origin, and a lane reaches $MAIN only by a pull request on it"
  here=$(branch) || exit; here=${here:-a detached HEAD}
  u=$(g status --porcelain --untracked-files=normal) || dead status
  u=$(printf '%s\n' "$u" | cut -c4-)
  [ -z "$u" ] || die "lanes: $here has uncommitted changes, which the switch to $1 would carry along:
$u
Commit and push them, or set them aside, then run it again"
  c=$(g log --format='%h %s' HEAD --not --remotes=origin --branches='lane/*') || dead log
  [ -z "$c" ] || die "lanes: $here has commits on no lane and not on the remote, which the switch to $1 would leave behind:
$c
Push them, then run it again"
}

# plan.md is written a paragraph to a line, so two sessions changing one paragraph clash at the
# pull, and a session that settles the clash keeping only its own side drops the other's change
# without a word (measured). The guard is git's own merge (after four readers
# broke a word-by-word judge). Every merge on the branch not yet on its parent must hold what git's
# merge of its two sides writes, wherever git merges cleanly. And the branch must hold, word for
# word, every line its parent added since the branch began, and bring back none it removed: a second
# pull, a later edit and a rebase are read there, since a rebase leaves no merge to judge. (That
# second check compares lines, not a re-merge, which git can line up differently near blank or
# repeated lines: measured.) Where both sides changed one paragraph, or the branch undid what
# arrived, the guard asks: the session brings the user both sides, and the yes is a trailer on a
# commit of the branch, under the name of whoever gave it,
#   Plan-approved: <key> <name>: "<their words>"
# keyed to the branch's text where it differs, so a later change to it asks again. Any name that
# is not empty and holds no colon is read, so a line with no name on it is not a yes. Nor is a line
# whose name or words still stand in angle brackets: that is the line the guard shows, copied, and
# no one's yes.

plan_at() { file_at "$1" "$A/plan.md" > "$2"; }   # plan_at REV FILE

merged_at() {   # merged_at A B FILE: plan.md as git's own merge of A and B writes it, clashes marked
  mt=$(g -c merge.conflictStyle=merge merge-tree --write-tree --no-messages --allow-unrelated-histories "$1" "$2" 2>/dev/null); gx=$?
  [ $gx -le 1 ] || dead merge-tree   # 1 is a clash, which it marks
  plan_at "$(printf '%s\n' "$mt" | head -n 1)" "$3"
}

key() {   # the first 12 hex characters of $1's sha256, by whichever tool this machine has
  k=$(printf '%s' "$1" | sha256sum 2>/dev/null | cut -c1-12)
  printf '%s\n' "$k" | grep -Eqx '[0-9a-f]{12}' || k=$(printf '%s' "$1" | shasum -a 256 2>/dev/null | cut -c1-12)
  printf '%s\n' "$k"
}
flat() { tr '\n' ' ' < "$1" | as_here cut -c1-120; }
lines() { as_here sed '/^[[:space:]]*$/d' < "$1"; }                    # the file's non-blank lines

# Compares the branch's plan.md, $2, with $3, git's merge or the parent's copy, and adds to $out
# each differing part whose text the user has not approved, keyed by the branch's lines there, or by
# the lines it lacks. With $4 and $5, files of lines, only parts holding a line of $4 on $3's side
# or of $5 on the branch's side count. $1 names the comparison. Reads $approved and $d; adds to
# $seen and $keys, since both comparisons can name one paragraph.
judge_plan() {
  rm -f "$d"/hk.*
  hn=$(diff -U0 "$2" "$3" | awk -v D="$d/hk" 'NR > 2 {
      if ($0 ~ /^@@/) { n++; next }
      side = substr($0, 1, 1); t = substr($0, 2)
      if (t ~ /^(<<<<<<<|=======|>>>>>>>)( |$)/ || t ~ /^[ \t]*$/) next
      if (side == "-") print t > (D "." n ".h"); else if (side == "+") print t > (D "." n ".r")
    } END { print n + 0 }') || un_run "check: un-runnable, not passed: awk could not read how plan.md differs"
  i=0
  while [ "$i" -lt "$hn" ]; do
    i=$((i + 1)); hf="$d/hk.$i.h"; rf="$d/hk.$i.r"; ks=""
    [ -f "$hf" ] || : > "$hf"; [ -f "$rf" ] || : > "$rf"
    if [ -n "$4" ]; then
      grep -qxF -f "$4" "$rf" 2>/dev/null || grep -qxF -f "$5" "$hf" 2>/dev/null || continue
    fi
    if [ -s "$hf" ]; then while IFS= read -r l; do ks="$ks $(key "$l")"; done < "$hf"
    elif [ -s "$rf" ]; then while IFS= read -r l; do ks="$ks $(key "drop:$l")"; done < "$rf"
    else continue; fi
    new=""
    for k in $ks; do
      printf '%s\n' "$approved" | grep -qx "$k" && continue
      case " $seen " in *" $k "*) ;; *) new="$new $k" ;; esac
    done
    [ -n "$new" ] || continue
    seen="$seen $new"; keys="$keys $new"
    here="(nothing)"; [ -s "$hf" ] && here=$(flat "$hf")
    there="(nothing)"; [ -s "$rf" ] && there=$(flat "$rf")
    out="$out
plan.md, $1: here \"$here\"; $6 \"$there\""
  done
  rm -f "$d"/hk.*
}

# Where git's merge marks a clash with one side empty, one side removed the paragraph and the other
# changed it. judge_plan reads nothing there: the marker lines are dropped, and the text kept is in
# both files. A removal is a change too, so where the branch kept the changed text the guard asks,
# keyed by that text. $1 names the merge, $2 is the branch's plan.md there, $3 git's merge.
judge_one_sided() {
  rm -f "$d"/os.*
  on=$(awk -v D="$d/os" '
      /^<<<<<<<( |$)/ { side = 1; na = 0; nb = 0; next }
      side == 1 && /^=======( |$)/ { side = 2; next }
      side == 2 && /^>>>>>>>( |$)/ {
        side = 0
        if ((na > 0) != (nb > 0)) {
          k++
          for (i = 1; i <= na; i++) print A[i] > (D "." k)
          for (i = 1; i <= nb; i++) print B[i] > (D "." k)
          close(D "." k)
        }
        next
      }
      side == 1 && $0 !~ /^[ \t]*$/ { A[++na] = $0; next }
      side == 2 && $0 !~ /^[ \t]*$/ { B[++nb] = $0; next }
      END { print k + 0 }' "$3") || un_run "check: un-runnable, not passed: awk could not read git's merge of plan.md"
  i=0
  while [ "$i" -lt "$on" ]; do
    i=$((i + 1)); of="$d/os.$i"; ks=""; all=1
    while IFS= read -r l; do
      grep -qxF -e "$l" "$2" || all=0
      ks="$ks $(key "$l")"
    done < "$of"
    [ "$all" = 1 ] || continue          # the branch did not keep that text: judge_plan reads it
    new=""
    for k in $ks; do
      printf '%s\n' "$approved" | grep -qx "$k" && continue
      case " $seen " in *" $k "*) ;; *) new="$new $k" ;; esac
    done
    [ -n "$new" ] || continue
    seen="$seen $new"; keys="$keys $new"
    out="$out
plan.md, $1: here \"$(flat "$of")\"; the other side removed this paragraph"
  done
  rm -f "$d"/os.*
}

# The guard on branch $1 (named for messages) against its parent $2 ($3 in words), from $4, the
# commit the branch began from. Adds refusals to $out, then one line saying how to record the user's
# yes; sets $arrived_plan to the parent's lines added since $4, which a passing check has kept or
# the user has approved.
guard_plan() {
  d=$(mktemp -d) || die "check: no temporary folder"
  trap 'rm -rf "$d"' EXIT
  # The two lines dropped first: a name, then words, still in angle brackets.
  lg=$(g log --format=%B HEAD --not "$2") && ms=$(g rev-list --merges HEAD --not "$2") || dead log
  approved=$(printf '%s\n' "$lg" | as_here sed -n \
    -e '/^Plan-approved: [0-9a-f]\{12\} <[^<>:]*>[[:space:]]*: "/d' \
    -e '/^Plan-approved: [0-9a-f]\{12\} [^:]*: "[[:space:]]*<[^<>]*>[[:space:]]*"[[:space:]]*$/d' \
    -e 's/^Plan-approved: \([0-9a-f]\{12\}\) [^:[:space:]][^:]*: ".*[^ ].*"[[:space:]]*$/\1/p')
  seen=""; keys=""; arrived_plan=""
  for m in $ms; do
    ps=$(g rev-list --parents -n 1 "$m") || dead rev-list
    if [ "$(printf '%s\n' "$ps" | wc -w)" -gt 3 ]; then
      out="$out
plan.md: merge $(g rev-parse --short "$m") on $1 is an octopus merge, of more than two branches, which the guard cannot judge; merge one branch at a time"
      continue
    fi
    merged_at "$m^1" "$m^2" "$d/r"; plan_at "$m" "$d/m"
    judge_plan "merge $(g rev-parse --short "$m") on $1" "$d/m" "$d/r" "" "" "git's merge"
    judge_one_sided "merge $(g rev-parse --short "$m") on $1" "$d/m" "$d/r"
  done
  if anc "$4" "$2"; then
    plan_at HEAD "$d/h"; plan_at "$4" "$d/s"; plan_at "$2" "$d/x"
    lines "$d/x" | grep -vxF -f "$d/s" > "$d/added"          # what the parent added since $4
    lines "$d/s" | grep -vxF -f "$d/x" > "$d/removed"        # and what it removed
    grep -vxF -f "$d/h" "$d/added" > "$d/lost"                # added, and not here
    : > "$d/back"                                             # lines the branch added after
    cs=$(g rev-list --no-merges --ancestry-path "$2..HEAD") || dead rev-list
    for c in $cs; do                                          # the parent's work arrived
      df=$(g diff --no-ext-diff --no-color -U0 "$c^" "$c" -- "$A/plan.md") || dead diff
      printf '%s\n' "$df" | sed -n '/^+++ /d; s/^+//p' >> "$d/back"
    done
    grep -xF -f "$d/back" "$d/removed" | grep -xF -f "$d/h" > "$d/kept"   # removed, and brought back
    if [ -s "$d/lost" ] || [ -s "$d/kept" ]; then
      judge_plan "$1 against $3's changes since $(g rev-parse --short "$4")" "$d/h" "$d/x" "$d/lost" "$d/kept" "$3's"
    fi
    arrived_plan=$(cat "$d/added")
  else
    out="$out
$3 no longer holds $(g rev-parse --short "$4"), where $1 began: fetch, and if it was rewritten, bring it to the user"
  fi
  if [ -n "$keys" ]; then
    rec="git commit --allow-empty -m 'plan.md: approved'"
    for k in $keys; do rec="$rec -m 'Plan-approved: $k <name>: \"<their words>\"'"; done
    out="$out
plan.md: bring each part above to the user. Fix it, or on the user's yes record it, with the approver's name in place of <name> and their words in place of <their words>: $rec"
  fi
  rm -rf "$d"
}

# The two loops below run inside check's $( ). They are functions because bash 3.2, which is
# macOS's sh, cannot parse a case statement written inside $( ).

# Reads "status<TAB>path" lines of lane $1's own changes and prints a refusal for each file it
# may not write. $2 its own lanes, $3 their sittings, $4 its lane file.
judge() {
  while IFS="$TAB" read -r s path; do
    case "$path" in
      "$A/session-ledger.md")
        echo "the ledger: $path. In a project with lanes it stands frozen and no lane writes it, the session lane included; a lane keeps its trail in $4" ;;
      "$A/lanes/"*.md)
        n=${path#"$A/lanes/"}; n=${n%.md}
        printf '%s\n' "$2" | grep -qxF "$n" || echo "another lane's file: $path" ;;
      "$A/decisions/"*|"$A/observations/"*|"$A/changes/"*|"$A/log/"*)
        [ "$s" = A ] || continue
        b=${path##*/}; mine=0
        for x in $3; do case "$b" in "$x"-*) mine=1 ;; esac; done
        [ $mine = 1 ] || echo "not this lane's to write: $path is named for no sitting of $1" ;;
    esac
  done
}

drop_sitting() {   # passes paths through, less those whose file name starts with sitting $1
  while IFS= read -r q; do
    case "${q##*/}" in "$1"-*) ;; *) printf '%s\n' "$q" ;; esac
  done
}

# --- the steps -----------------------------------------------------------------------------
claim() {
  [ $# -eq 2 ] && name_ok "$1" || usage; [ "$1" = "$SL" ] || fresh_name "$1"; need_sitting "$1" "$2"
  txt=$(lane_text "$1") || exit
  st=$(printf '%s\n' "$txt" | state_of); h=$(held_by "$st")
  if [ "$h" != "$2" ] && printf '%s\n' "$txt" | grep -q "^claimed $2 "; then
    die "claim: $2 has sat on $1 already, and a sitting number is used once; the next is $(sitting_of "$1" "$(next_sitting "$1" "$txt")")"
  fi
  if [ -n "$h" ] && [ "$h" != "$2" ]; then
    die "claim: $1 is held by $h ($(echo "$st" | cut -d' ' -f3-)). Its own session ends it, or the user releases it; meanwhile claim a lane of its own, or start a child: lanes.sh child $1 CHILD SITTING"
  fi
  if [ "$h" != "$2" ]; then   # a sitting number goes up: below the next is one used, here or in the ledger
    nx=$(next_sitting "$1" "$txt") || exit
    [ "$(sitting_number "$1" "$2")" -ge "$nx" ] ||
      die "claim: $2 is below $1's next sitting, $(sitting_of "$1" "$nx") (lanes.sh next $1); a sitting number goes up and is used once"
  fi
  from=$(branch) || exit
  # The holder's own name is the same session coming back only where its folder is: in the main
  # checkout that made it, or in the folder itself. Anywhere else it is someone else, and the
  # holder's name is the likeliest guess, since list prints it. Refused before
  # anything is switched, made or written.
  if [ "$h" = "$2" ]; then
    w=$(held_in "lane/$1") || exit
    if in_main && [ -n "$w" ]; then
      die "claim: $2 already holds $1, in its own folder $w. If this session made that claim, work there, by path. If it did not, another session holds $1 under that name: claim a lane of its own, named for its work, or start a child from this one's pushed work, lanes.sh child $1 CHILD SITTING. Nothing changed"
    fi
    if ! in_main && [ "$from" = "lane/$1" ]; then echo "claim: $2 already holds $1, and this is its folder, on lane/$1: work here"; return 0; fi
    die "claim: $2 holds $1 already ($(echo "$st" | cut -d' ' -f3-)), and its folder is not here, so this is read as another session, not $2 coming back. Nothing changed. If this conversation picks up $2's work after its own ended unfinished, run lanes.sh resume $1 $2.N on the user's say-so; otherwise claim a lane of its own, or start a child: lanes.sh child $1 CHILD SITTING"
  fi
  r=$(lane_ref "$1") && pc=$(parent_commit "$1" "$txt") || exit
  folder=""
  if in_main; then
    [ "$from" != "lane/$1" ] ||
      die "claim: this main checkout is itself on lane/$1, switched there by hand, and a claim makes the sitting's folder from $MAIN. Switch back, git switch $MAIN, and claim again. Nothing changed"
    w=$(held_in "lane/$1") || exit   # not held, and its branch still in a folder: an ended sitting's, left in place
    [ -z "$w" ] || die "claim: lane/$1 is still checked out in $w, the folder of a sitting that is over, and a branch is in one folder at a time. Check it holds nothing you want, remove it with git worktree remove $w, and claim again. Nothing changed"
    make_folder "$1" "$2" "$r"; from=""; folder=1
  elif [ -n "$r" ]; then to_lane "$1" "$r"
  else
    base="refs/remotes/origin/$MAIN"; has "$base" || die "claim: no origin/$MAIN here; fetch first"
    nothing_left "lane/$1"
    g checkout -q --no-track -B "lane/$1" "$base" || die "claim: could not make lane/$1"
  fi
  no_merge_open "$1" claim
  if [ -n "$r" ] && squashed "$1" "$r"; then rejoin "$1" claim; fi
  [ -f "$(lf "$1")" ] || new_file "$1" "$MAIN"
  trail "$1" "claimed $2 $(now)${pc:+ $pc}" "lanes: $2 claims $1"
  if [ -n "$folder" ]; then
    echo "claimed $1 for $2, on lane/$1, in the session's own folder: $wt"
    echo "Work in that folder by path from now on (full paths, git -C, a subshell for scripts); the session stays where it is. Push lane/$1 so other sessions see the claim."
  else
    echo "claimed $1 for $2, on lane/$1. Push lane/$1 so other sessions see the claim."
  fi
  # The branch a surface started the session on (claude -w makes worktree-NAME) is left behind by
  # the switch, and every later clean start reads it as work not on the remote. It goes, when every
  # commit on it is already on main.
  case "$from" in
    ""|"$MAIN"|lane/*|task/*) ;;
    *) if has "refs/remotes/origin/$MAIN" && anc "refs/heads/$from" "refs/remotes/origin/$MAIN"; then
         g branch -q -D "$from" && echo "removed branch $from, which held nothing not on $MAIN"
       fi ;;
  esac
}

next_sitting() {   # $1 lane, $2 its file's text: one more than the highest sitting number used
  if [ "$1" = "$SL" ]; then   # and, for the session lane, than the frozen ledger's newest session
    old=$(file_at "refs/remotes/origin/$MAIN" "$A/session-ledger.md") || exit
    { printf '%s\n' "$2" | sed -n 's/^claimed s\([0-9]*\) .*/\1/p'
      { printf '%s\n' "$old"; cat "$A/session-ledger.md" 2>/dev/null; } |
        awk '{ sub(/\r$/, "") } ($1 == "OPENED" || $1 == "REOPENED" || $1 == "CLOSED") && $2 ~ /^s[0-9]/ {
          n = substr($2, 2); sub(/[^0-9].*$/, "", n); print n }'   # a name with a dot counts by its whole number, as ledger.sh next counts it
    } | sort -n | tail -n 1 | awk '{ print $1 + 1 } END { if (NR == 0) print 1 }'
    return
  fi
  printf '%s\n' "$2" | sed -n "s/^claimed $1-\([0-9]*\) .*/\1/p" | sort -n | tail -n 1 | awk '{ print $1 + 1 } END { if (NR == 0) print 1 }'
}

# The session's own folder: sessions that start in one shared folder each work in
# a worktree of their own, made at the claim, so a claim never moves the branch under another
# session. Made in the main checkout, left as it was, at .claude/worktrees/$2 on lane/$1, from $3,
# lane_ref's view, or main; with $4, a new branch from $3, as a child starts. Sets $wt and moves
# this script there. A new lane is made with --no-track, here and in claim and child: made from
# origin/main or its parent's branch it would track that branch, and a bare `git push` could put
# its work there with no pull request (seen in a real run).
make_folder() {
  in_main || die "lanes: a session's own folder is made from the main checkout"
  wt="$top/.claude/worktrees/$2"
  [ ! -e "$wt" ] || die "lanes: $wt already exists; work there, or remove it with git worktree remove"
  asks check-ignore -q ".claude/worktrees/$2/" ||
    die "lanes: .claude/worktrees/ is not in .gitignore, so a session's own folder would read as uncommitted work in the main checkout, and no step moves the main checkout instead. Add the line .claude/worktrees/ to .gitignore through a lane, then run the step again"
  if [ -n "${4:-}" ]; then
    g worktree add -q --no-track -B "lane/$1" "$wt" "$3" || die "lanes: could not make $wt on lane/$1"
  elif [ -n "$3" ] && has "refs/heads/lane/$1"; then
    g worktree add -q "$wt" "lane/$1" ||
      die "lanes: could not make $wt on lane/$1; git worktree list shows whether another folder has it"
    if [ "$3" != "refs/heads/lane/$1" ]; then
      ( cd "$wt" && g merge -q --ff-only "$3" ) ||
        die "lanes: lane/$1 here and ${3#refs/remotes/} have both moved; merge them first"
    fi
  elif [ -n "$3" ]; then
    g worktree add -q -b "lane/$1" "$wt" "$3" || die "lanes: could not make $wt on lane/$1"
  else
    has "refs/remotes/origin/$MAIN" || die "claim: no origin/$MAIN here; fetch first"
    g worktree add -q --no-track -B "lane/$1" "$wt" "refs/remotes/origin/$MAIN" ||
      die "lanes: could not make $wt on lane/$1; git worktree list shows whether another folder has it"
  fi
  cd "$wt" || die "lanes: could not move to $wt"
}

next_lane() {
  [ $# -eq 1 ] && name_ok "$1" || usage
  txt=$(lane_text "$1") || exit
  st=$(printf '%s\n' "$txt" | state_of); h=$(held_by "$st")
  [ -z "$h" ] || die "next: $1 is held by $h ($(echo "$st" | cut -d' ' -f3-)); claim a lane of its own, or a child of $1"
  nx=$(next_sitting "$1" "$txt") || exit
  sitting_of "$1" "$nx"
}

# Work after a close is ordinary: the sitting that last ended holds its lane again with a
# second claimed line, marked reopened, which every reader of a claim already reads as held.
reopen() {
  [ $# -eq 2 ] && name_ok "$1" || usage; need_sitting "$1" "$2"
  txt=$(lane_text "$1") || exit
  st=$(printf '%s\n' "$txt" | state_of)
  case "$st" in "ended $2 "*) ;; *) die "reopen: $2 is not the sitting that last ended on $1 (its file's last line: ${st:-none})" ;; esac
  r=$(lane_ref "$1") && pc=$(parent_commit "$1" "$txt") || exit
  folder=""
  if in_main; then
    w=$(held_in "lane/$1") || exit
    if [ -n "$w" ]; then   # the ended sitting's folder is still here: write there, and leave the main checkout alone
      cd "$w" || die "reopen: could not reach $w, $2's own folder"
      [ -n "$r" ] || r="refs/remotes/origin/$MAIN"; to_lane "$1" "$r"; wt=$w
    else make_folder "$1" "$2" "$r"; fi
    folder=1
  else [ -n "$r" ] || r="refs/remotes/origin/$MAIN"; to_lane "$1" "$r"; fi
  no_merge_open "$1" reopen
  if squashed "$1" "$r"; then rejoin "$1" reopen; fi
  trail "$1" "claimed $2 $(now)${pc:+ $pc} reopened" "lanes: $2 reopens $1"
  echo "reopened $1 for $2, on lane/$1${folder:+, in its own folder $wt}: its close runs again (Part 1 close step 5).${folder:+ Work in that folder by path; the session stays where it is.} Push lane/$1."
}

resume() {
  [ $# -eq 2 ] && name_ok "$1" || usage
  base=${2%.*}; m=${2##*.}
  case "$2" in *.*) ;; *) die "resume: a resumed sitting is SITTING.N, as $(sitting_of "$1" 1).1; got '$2'" ;; esac
  need_sitting "$1" "$base"; printf '%s\n' "$m" | grep -Eqx '[0-9]+' || die "resume: a resumed sitting is SITTING.N, as $(sitting_of "$1" 1).1; got '$2'"
  txt=$(lane_text "$1") || exit
  st=$(printf '%s\n' "$txt" | state_of); h=$(held_by "$st")
  [ -n "$h" ] || die "resume: $1 is not held (${st:-no lane file}); claim it as a new sitting, $(sitting_of "$1" "$(next_sitting "$1" "$txt")")"
  [ "$h" = "$base" ] || die "resume: $1 is held by $h, not $base; resume $h, or the user releases it"
  nx=$(printf '%s\n' "$txt" | sed -n "s/^resumed $base\.\([0-9]*\) .*/\1/p" | sort -n | tail -n 1 | awk '{ print $1 + 1 } END { if (NR == 0) print 1 }')
  [ "$m" = "$nx" ] || die "resume: the next conversation of $base is $base.$nx"
  r=$(lane_ref "$1") || exit
  where=""
  if in_main; then
    w=$(held_in "lane/$1") || exit
    if [ -n "$w" ]; then   # the sitting's folder is here: write there, and leave the main checkout alone
      cd "$w" || die "resume: could not reach $w, $base's own folder"
      [ -n "$r" ] || r="refs/remotes/origin/$MAIN"; to_lane "$1" "$r"; wt=$w
    else make_folder "$1" "$base" "$r"; fi
    where=", in its own folder $wt. Work in that folder by path; the session stays where it is"
  else [ -n "$r" ] || r="refs/remotes/origin/$MAIN"; to_lane "$1" "$r"; fi
  trail "$1" "resumed $2 $(now)" "lanes: $2 resumes $base on $1"
  echo "resumed $base on $1 as $2, on lane/$1$where. Its entries keep the name $base. Push lane/$1."
}

end_lane() {
  [ $# -eq 2 ] && name_ok "$1" || usage; need_sitting "$1" "$2"
  on_lane "$1" || die "end: this session is on $here, not lane/$1"
  f=$(lf "$1"); [ -f "$f" ] || die "end: no $f"
  st=$(state_of < "$f")
  [ "$(held_by "$st")" = "$2" ] || die "end: $2 does not hold $1 (its file's last line: ${st:-none})"
  # A sitting ends with its log entry committed: the frozen ledger no longer shows a
  # close that wrote none, and the next open reads that entry for where the project stands.
  there HEAD "$A/log/$2-outcomes.md" ||
    die "end: $2 has no log entry committed on lane/$1. Write $A/log/$2-outcomes.md, what happened and where things stand, commit it, and end again"
  lw=$(live_workers "$1"); [ -z "$lw" ] || die "end: $(worker_msg "$1" "$lw")"
  # A lane ends only once its end check passes, as a child's merge asks below: a refusal read past,
  # or lost behind a pipe, then never reaches review. Where the check refuses, its own words are shown.
  co=$( ( check "$1" ) 2>&1 ); c=$?
  [ $c -eq 0 ] || printf '%s\n' "$co" >&2
  [ $c -ne 2 ] || un_run "end: $1's end check could not run, above. Run it again, and end once it passes. Nothing changed"
  [ $c -eq 0 ] || die "end: $1 did not pass its end check, above. Fix what it names, run the check again, and end once it passes. Nothing changed"
  trail "$1" "ended $2 $(now)" "lanes: $2 ends on $1"
  echo "ended $2 on $1. Push lane/$1."
}

release() {
  [ $# -eq 3 ] && name_ok "$1" || usage; one_line "$2"; one_line "$3"
  lr=$(lane_ref "$1") || exit
  r=${lr:-"refs/remotes/origin/$MAIN"}             # merged before its end: main's copy
  txt=$(file_at "$r" "$(lf "$1")") || exit
  st=$(printf '%s\n' "$txt" | state_of); h=$(held_by "$st")
  [ -n "$h" ] || die "release: $1 is not held (its file's last line: ${st:-none})"
  wt=$(held_in "lane/$1") || exit
  [ -z "$wt" ] || on_lane "$1" || die "release: lane/$1 is checked out in the worktree $wt. Check it holds nothing you want (state-check lists its uncommitted files), then git worktree remove $wt (with --force once you are sure: it drops those files), and release again"
  if in_main && ! on_lane "$1"; then   # a short-lived folder, so the main checkout stays
    make_folder "$1" "$1-release" "$lr"
    trail "$1" "released $h by $2: $3" "lanes: $2 releases $1 from $h"
    cd "$top" && g worktree remove "$wt" || die "release: released on lane/$1, but could not remove $wt"
    echo "released $1 from $h, on lane/$1. Push it: git push origin lane/$1"
    return 0
  fi
  to_lane "$1" "$r"
  trail "$1" "released $h by $2: $3" "lanes: $2 releases $1 from $h"
  echo "released $1 from $h, on lane/$1. Push it: git push origin lane/$1"
}

child() {
  [ $# -eq 3 ] && name_ok "$1" && name_ok "$2" && [ "$1" != "$2" ] || usage; fresh_name "$2"; need_sitting "$2" "$3"
  pr=$(parent_ref "$1")
  [ "$1" != "$MAIN" ] && has "$pr" || die "child: $1 has no pushed work to start from (${pr#refs/remotes/})"
  lr=$(lane_ref "$2") || exit
  if [ -n "$lr" ] || there "$pr" "$(lf "$2")" || there "refs/remotes/origin/$MAIN" "$(lf "$2")"; then
    die "child: the name $2 is taken; pick another"
  fi
  pc=$(g rev-parse -q --short --verify "$pr^{commit}") || dead rev-parse
  where=""
  if in_main; then make_folder "$2" "$3" "$pr" fresh; where=", in its own folder $wt"
  else
    nothing_left "lane/$2"
    g checkout -q --no-track -B "lane/$2" "$pr" || die "child: could not make lane/$2"
  fi
  new_file "$2" "$1"
  trail "$2" "claimed $3 $(now)${pc:+ $pc}" "lanes: $3 starts $2, a child of $1"
  echo "started $2 for $3 from ${pr#refs/remotes/}, on lane/$2$where. When it ends: lanes.sh merge $2."
}

# The end check, run after pulling the parent and before every push. The session lane's is check
# session: it is a lane like any other, and its own guard on main went with it.
check() {
  [ $# -eq 1 ] && name_ok "$1" || usage
  gd=$(g rev-parse --git-dir) || dead rev-parse
  [ ! -d "$gd/rebase-merge" ] && [ ! -d "$gd/rebase-apply" ] ||
    die "check: a rebase is in progress here. A lane pulls by merge, never by rebase: git rebase --abort, then git fetch origin && git merge origin/<parent>"
  on_lane "$1" || die "check: this session is on $here, not lane/$1$([ "$here" != "$MAIN" ] || echo "; in a project with lanes no session works on $MAIN: run it in the lane's own folder")"
  f=$(lf "$1"); [ -f "$f" ] || die "check: no $f"
  p=$(parent_of < "$f"); [ -n "$p" ] || p=$MAIN
  pr=$(parent_ref "$p"); has "$pr" || die "check: no ${pr#refs/remotes/} here; fetch first"
  [ -f "$CE" ] || die "check: $CE is missing"
  ! merging ||
    die "check: a merge into lane/$1 is not finished. Settle each clash and commit, or git merge --abort; then check again"
  u=$(g status --porcelain --untracked-files=normal) || dead status
  [ -z "$u" ] || die "check: lane/$1 has uncommitted changes, and the check judges what is committed. Commit them, or set them aside, and check again:
$u"
  # The plan.md guard leans on two tools, and without either it would judge nothing and pass.
  printf '%s\n' "$(key probe)" | grep -Eqx '[0-9a-f]{12}' ||
    un_run "check: un-runnable, not passed: neither sha256sum nor shasum answers here, and the plan.md guard keys each part by its sha256"
  g merge-tree --write-tree HEAD HEAD >/dev/null 2>&1 ||
    un_run "check: un-runnable, not passed: this git cannot run merge-tree --write-tree, which the plan.md guard reads git's own merge with. It needs git 2.38 or newer, and this is $(git --version 2>/dev/null)"
  out=""
  first=$(g rev-list --first-parent HEAD --not "$pr") || dead rev-list
  first=$(printf '%s\n' "$first" | tail -n 1); base=HEAD
  if [ -n "$first" ]; then base=$(rev "$first^") || exit; base=${base:-$first}; fi
  lr="refs/remotes/origin/lane/$1"
  if has "$lr" && ! anc "$lr" HEAD; then
    out="lane/$1 here lacks commits origin/lane/$1 holds. If another session pushed them, merge origin/lane/$1 and check again. If this branch was rebased, amended or reset, the plan.md guard cannot judge what was rewritten: start again from origin/lane/$1 and pull the parent by merge, never by rebase"
  fi
  # The claimed line names the parent's commit the sitting began from. Where that is older
  # than where the history says the lane began, the history was rewritten (a rebase before the claim
  # was pushed), and the guard judges from the claim's commit, as it did from OPENED's.
  ls=$(grep '^claimed ' "$f" | tail -n 1); sit=$(echo "$ls" | cut -d' ' -f2); pcl=$(echo "$ls" | awk '{ print $5 }')
  gb=$base
  if printf '%s\n' "$pcl" | grep -Eqx '[0-9a-f]{4,40}' && has "$pcl" && anc "$pcl" "$pr" && anc "$pcl" "$base"; then gb=$pcl; fi
  if anc "$pr" HEAD; then guard_plan "lane/$1" "$pr" "$p" "$gb"
  else
    out="$out
behind its parent $p: pull ${pr#refs/remotes/} and check again"
  fi
  mb=$(g merge-base "$pr" HEAD); c=$?
  [ $c -le 1 ] || dead merge-base
  [ $c -eq 0 ] || die "check: lane/$1 shares no history with $p"

  wo=$(sh "$CE" written-once "$mb"); c=$?
  [ $c -le 1 ] || un_run "check: un-runnable, not passed: $CE written-once could not run, above"
  # and from where this sitting began, so an earlier sitting's entry not yet merged is written once too
  sc=$(g log -1 --format=%H -G"^claimed $sit " -- "$f") || dead log
  # (one comparison where both start from one commit, so a changed entry is named once)
  scp=""; [ -z "$sc" ] || scp=$(rev "$sc^") || exit
  if [ -n "$scp" ] && [ "$scp" != "$mb" ]; then
    wo2=$(sh "$CE" written-once "$scp"); c2=$?
    [ $c2 -le 1 ] || un_run "check: un-runnable, not passed: $CE written-once could not run, above"
    [ $c2 -eq 0 ] || { wo=$(printf '%s\n%s\n' "$wo" "$wo2" | sed '/^$/d' | as_here sort -u); c=1; }
  fi
  [ $c -eq 0 ] || out="$out
$wo"
  # and the record is still in one shape: an old record file written beside the folders
  sp=$(sh "$CE" shape); c3=$?
  [ $c3 -le 1 ] || un_run "check: un-runnable, not passed: $CE shape could not run: $sp"
  [ $c3 -eq 0 ] || out="$out
$sp"

  # This lane's own lanes: itself and every lane whose parent chain reaches it (merged children).
  own="$1"; grew=1
  while [ $grew = 1 ]; do
    grew=0
    for x in "$A"/lanes/*.md; do
      [ -f "$x" ] || continue
      n=${x##*/}; n=${n%.md}
      printf '%s\n' "$own" | grep -qxF "$n" && continue
      # a lane file that stood where this lane began is read as it stood there, so a lane cannot
      # make another's its own by rewriting its parent line
      if there "$mb" "$x"; then xp=$(file_at "$mb" "$x") || exit; xp=$(printf '%s\n' "$xp" | parent_of); else xp=$(parent_of < "$x"); fi
      if printf '%s\n' "$own" | grep -qxF "$xp"; then own="$own
$n"; grew=1; fi
    done
  done
  sits=$(for n in $own; do grep '^claimed ' "$(lf "$n")" | cut -d' ' -f2; done)

  # What the lane itself changed: its side of the merge base. Changed entries are written-once's.
  ch=$(g diff --name-status --no-renames "$mb" HEAD) || dead diff
  bad=$(printf '%s\n' "$ch" | judge "$1" "$own" "$sits" "$f")
  [ -z "$bad" ] || out="$out
$bad"

  lw=$(live_workers "$1"); [ -z "$lw" ] || out="$out
$(worker_msg "$1" "$lw")"

  out=$(printf '%s\n' "$out" | sed '/^$/d') || un_run "check: un-runnable, not passed: sed could not read what was found"
  if [ -n "$out" ]; then printf '%s\n' "$out"; echo "check $1: refused"; exit 1; fi

  # What arrived: entries present now and absent where this lane began, other than its own.
  set -- "$1" $sits          # this lane's sittings and its merged children's: all its own
  lane=$1; shift
  arr=$(sh "$CE" arrived "$base" "${1:--}") || un_run "check: un-runnable, not passed: $CE arrived could not run, above"
  flight=$(list) || exit     # read before the verdict is said, so nothing after it can stop
  [ $# -gt 0 ] && shift
  for x in "$@"; do
    arr=$(printf '%s\n' "$arr" | drop_sitting "$x")
  done
  arr=$(printf '%s\n' "$arr" | sed '/^$/d')
  echo "check $lane: passed against ${pr#refs/remotes/}, as of the last fetch"
  if [ -n "$arr" ]; then echo "arrived from other lanes since $lane began:"; printf '%s\n' "$arr" | sed 's/^/  /'
  else echo "arrived from other lanes since $lane began: none"; fi
  [ -z "$arrived_plan" ] || { echo "plan.md changes that arrived since $lane began:"; printf '%s\n' "$arrived_plan" | sed 's/^/  /'; }
  printf '%s\n' "$flight"
}

merge_child() {
  [ $# -eq 1 ] && name_ok "$1" || usage
  in_main && die "merge: run it in $1's own folder$(w=$(held_in "lane/$1"); [ -z "$w" ] || echo ", $w"); no step moves the main checkout"
  r=$(lane_ref "$1") || exit
  [ -n "$r" ] || die "merge: $1 has no branch in flight"
  to_lane "$1" "$r"
  f=$(lf "$1"); p=$(parent_of < "$f")
  [ -n "$p" ] && [ "$p" != "$MAIN" ] || die "merge: $1 is not a child lane; a lane reaches $MAIN by pull request"
  st=$(state_of < "$f")
  case "$st" in "ended "*) ;; *) die "merge: $1 is not finished (its file's last line: ${st:-none}); end it first" ;; esac
  ( check "$1" ); c=$?
  [ $c -ne 2 ] || un_run "merge: $1's end check could not run, above. Nothing changed"
  [ $c -eq 0 ] || die "merge: $1 did not pass its end check"
  pr=$(lane_ref "$p") || exit
  [ -n "$pr" ] || die "merge: its parent $p has no branch in flight"
  w=$(held_in "lane/$p") || exit
  [ -z "$w" ] || die "merge: lane/$p is in $w, its sitting's own folder, so the merge is that sitting's: there, run git merge --no-ff lane/$1, then its end check. Nothing changed here"
  to_lane "$p" "$pr"
  if ! g merge -q --no-ff -m "lanes: merge lane/$1 into lane/$p" "lane/$1"; then
    g merge --abort 2>/dev/null
    die "merge: lane/$1 does not merge cleanly into lane/$p; merge abandoned, nothing changed"
  fi
  g checkout -q "lane/$1" || die "merge: merged, but could not switch back to lane/$1"
  echo "merged lane/$1 into lane/$p; back on lane/$1, since $p is not this session's. Push it: git push origin lane/$p"
}

# The branches under $1 whose work is not in main. Git is asked once for all of them, and only these are looked
# at one by one: most of a project's lanes were merged long ago, and asking about each made every open slower as
# they grew. A lane merged by squash is not in main's history, so it is still among them.
unmerged() {
  if has "refs/remotes/origin/$MAIN"; then g for-each-ref --no-merged="refs/remotes/origin/$MAIN" --format='%(refname)' "$1"
  else g for-each-ref --format='%(refname)' "$1"; fi || dead for-each-ref
}
changed_files() {   # the files $2 changed since it left $1, as list shows them. Where $1 is not here, or shares no history with $2, git says so and none show
  cf=$(g diff --name-only "$1...$2") || ! { has "$1" && asks merge-base "$1" "$2"; } || dead diff
  [ -z "$cf" ] || printf '%s\n' "$cf" | sed 's/^/    /'
}

# The lanes a sitting still holds though the work it pushed is merged, as after the first of several pull requests in
# one sitting: a claim on one is refused, and no branch of it is left for list to go by. Main's copy of every lane
# file is read in one call. $LREFS holds the branches list reads one by one, whose own copy of the file is the newer.
held_and_merged() {
  LC_ALL=C; export LC_ALL        # by bytes: an awk can stop at one that is no UTF-8. It is run in $( ), so this goes no further
  om="refs/remotes/origin/$MAIN"
  has "$om" || return 0
  hl=$(g grep -aE --full-name --no-line-number --no-column --no-color \
    -e '^(claimed|resumed|ended|released) ' -e '^[[:space:]>*-]*Question for ' "$om" -- "$A/lanes/"); gx=$?
  [ $gx -le 1 ] || dead grep   # 1 is no such line
  printf '%s\n' "$hl" | awk -v P="$om:$A/lanes/" -v M="$MAIN" '
    BEGIN { k = split(ENVIRON["LREFS"], z, "\n"); for (j = 1; j <= k; j++) { sub(/.*\/lane\//, "", z[j]); skip[z[j]] = 1 } }
    index($0, P) == 1 && (i = index($0, ".md:")) {
      n = substr($0, length(P) + 1, i - length(P) - 1); t = substr($0, i + 4)
      if (n !~ /^[a-z0-9-]+$/ || n in skip) next
      if (!(n in st)) { st[n] = ""; q[n] = ""; name[++c] = n }
      if (t ~ /^(claimed|resumed|ended|released) /) st[n] = t; else { sub(/^[ \t>*-]*/, "", t); q[n] = q[n] "  " t "\n" }
    }
    END { for (j = 1; j <= c; j++) if (st[name[j]] ~ /^(claimed|resumed) /) {
      split(st[name[j]], w, " "); if (w[1] == "resumed") sub(/\.[0-9]*$/, "", w[2])
      printf "%s: held by %s since %s %s; the work it pushed is merged into %s\n%s", name[j], w[2], w[3], w[4], M, q[name[j]] } }'
}

questions() {   # the lines of $1, a lane's or a task's file, that ask the user something
  case "$1" in *"Question for "*) ;; *) return 0 ;; esac
  printf '%s\n' "$1" | as_here sed -n '/^[[:space:]>*-]*Question for /{ s/^[[:space:]>*-]*/  /; p; }'
}

list() {
  [ $# -eq 0 ] || usage
  lrefs=$(unmerged refs/remotes/origin/lane/) && wrefs=$(unmerged refs/remotes/origin/) || exit
  export LREFS="$lrefs"; held=$(held_and_merged) || exit
  echo "lanes in flight (pushed, not merged into $MAIN), as of the last fetch:"
  n=0
  for ref in $lrefs; do
    name=${ref#refs/remotes/origin/lane/}
    text=$(file_at "$ref" "$(lf "$name")") || exit
    p=$(printf '%s\n' "$text" | parent_of); [ -n "$p" ] || p=$MAIN
    pr=$(parent_ref "$p")
    st=$(printf '%s\n' "$text" | state_of); h=$(held_by "$st")
    if [ "$p" != "$MAIN" ] && has "$pr" && anc "$ref" "$pr"; then   # merged into its parent
      [ -z "$h" ] || { echo "$name: held by $h since $(echo "$st" | cut -d' ' -f3,4); the work it pushed is merged into $p"; n=$((n + 1))
        questions "$text"; }
      continue
    fi
    if [ -n "$h" ]; then
      age=$(g log -1 --format=%cr -G"^claimed $h " "$ref" -- "$(lf "$name")") || dead log
      desc="held by $h since $(echo "$st" | cut -d' ' -f3,4)${age:+ ($age)}"
    elif [ -n "$st" ]; then desc="not held: $st"
    else desc="no lane file"; fi
    [ "$p" = "$MAIN" ] || desc="$desc; a child of $p"
    if squashed "$name" "$ref"; then   # its work is in main: no files to show, and no merge owed
      echo "$name: $desc; merged by squash or rebase, so $MAIN holds its work without its commits: its next claim repairs it"
      questions "$text"
      n=$((n + 1)); continue
    fi
    # ended, pushed and not merged: it waits on its merge. Read from the lane's state, so no line
    # says it and none needs clearing after the merge.
    case "$st" in "ended "*) desc="$desc; waits on its merge into $p" ;; esac
    echo "$name: $desc"
    questions "$text"
    # a merge or push its last sitting's close left owed, which the next open brings to the user first
    printf '%s\n' "$text" | awk '/^(claimed|resumed) / { o = "" } /^(MERGE|PUSH)-OWED / { o = o "  " $0 "\n" } END { printf "%s", o }'
    has "$pr" || pr="refs/remotes/origin/$MAIN"
    changed_files "$pr" "$ref"
    n=$((n + 1))
  done
  [ -z "$held" ] || { printf '%s\n' "$held"; n=$((n + 1)); }
  # Workers are lanes too: a pushed task/ID branch, or worktree-ID where a task file
  # with that id exists, not yet merged into its parent. Its lane file is its task file.
  for ref in $wrefs; do
    case "$ref" in
      refs/remotes/origin/task/*) id=${ref#refs/remotes/origin/task/} ;;
      refs/remotes/origin/worktree-*) id=${ref#refs/remotes/origin/worktree-} ;;
      *) continue ;;
    esac
    there "$ref" "$A/tasks/$id.md" || continue
    text=$(file_at "$ref" "$A/tasks/$id.md") || exit
    th=$(printf '%s\n' "$text" | hdr)
    p=$(printf '%s\n' "$th" | parent_of); [ -n "$p" ] || p=$MAIN
    pr=$(parent_ref "$p")
    [ "$p" != "$MAIN" ] && has "$pr" && anc "$ref" "$pr" && continue   # merged into its parent
    st=$(printf '%s\n' "$th" | sed -n 's/^state: //p' | head -n 1)
    desc="a worker on ${ref#refs/remotes/origin/}, ${st:-no state}"
    [ "$p" = "$MAIN" ] || desc="$desc; a child of $p"
    echo "$id: $desc"
    questions "$text"
    has "$pr" || pr="refs/remotes/origin/$MAIN"
    changed_files "$pr" "$ref"
    n=$((n + 1))
  done
  [ $n -gt 0 ] || echo "  none"
}

# A copy made by git clone --single-branch, or by --depth 1, which implies it, follows main alone: every fetch
# passes the other sessions' lanes by without a word, and a lane one of them holds would read here as free.
# A copy whose branches have their history cut short cannot say what is merged. Neither is read as no lane:
# no step runs. Only cut-short commits that origin's branches or a local lane reach count, since no lane is
# read through any other: a branch deleted on origin can leave one that no fetch can deepen once origin has
# dropped it, and the mend prunes, so the deleted branch's own ref no longer reaches it.
# A copy with no origin runs as before: lanes.sh reads lanes from origin alone.
sees_lanes() {
  g config --get remote.origin.url >/dev/null; gx=$?
  [ $gx -ne 1 ] || return 0                       # 1: no origin here
  [ $gx -eq 0 ] || dead config
  fs=$(g config --get-all remote.origin.fetch); gx=$?
  [ $gx -le 1 ] || dead config
  cut=$(g rev-parse --is-shallow-repository) || dead rev-parse
  if [ "$cut" = true ]; then
    sf=$(g rev-parse --git-path shallow) || dead rev-parse
    set -- $(sed 's/^/--contains=/' "$sf" 2>/dev/null)
    cut=false
    if [ $# -gt 0 ]; then
      r=$(g for-each-ref --count=1 --format=x "$@" refs/remotes/origin refs/heads/lane 2>/dev/null) || r=x
      [ -z "$r" ] || cut=true
    fi
  fi
  every=0; printf '%s\n' "$fs" | grep -Eqx '\+?refs/heads/\*:refs/remotes/origin/\*' && every=1
  [ $every -eq 0 ] || [ "$cut" = true ] || return 0
  why=""; mend=""
  [ $every -eq 1 ] || { why="follows only some of origin's branches, so it cannot see every lane, and one another session holds could read here as free"
    mend="git remote set-branches --add origin '*' && "; }
  if [ "$cut" = true ]; then why="${why:+$why; and it }has its history cut short, so it cannot say what is merged"; mend="${mend}git fetch --prune --unshallow origin"
  else mend="${mend}git fetch origin"; fi
  un_run "lanes: this copy $why. Nothing changed. Mend the copy, then run the step again: $mend"
}
case "${1:-}" in claim|next|resume|end|reopen|release|list|check|child|merge) sees_lanes ;; esac

case "${1:-}" in
  claim) shift; claim "$@" ;;
  next) shift; next_lane "$@" ;;
  resume) shift; resume "$@" ;;
  end) shift; end_lane "$@" ;;
  reopen) shift; reopen "$@" ;;
  release) shift; release "$@" ;;
  list) shift; list "$@" ;;
  check) shift; check "$@" ;;
  child) shift; child "$@" ;;
  merge) shift; merge_child "$@" ;;
  *) usage ;;
esac
# END allostatik-lanes
