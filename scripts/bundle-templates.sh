#!/usr/bin/env bash
# bundle-templates.sh — copy the canonical templates into the installer
# packages before publishing. The bundled copies are PUBLISH ARTIFACTS, not
# source: they're gitignored, and this script (re)creates them so the npm and
# pip packages carry a real, current fallback for offline installs.
#
# Run from anywhere in the repo:  scripts/bundle-templates.sh
# Then publish per installers/README.md.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/templates/project-boilerplate"
LANES_SRC="$ROOT/templates/lanes"
NPM_T="$ROOT/installers/npm/templates"
PIP_T="$ROOT/installers/pip/src/allostatik/templates"
NPM_DEST="$NPM_T/project-boilerplate"
PIP_DEST="$PIP_T/project-boilerplate"

[ -d "$SRC/allostatik" ] || { echo "error: $SRC not found — run from the allostatik repo" >&2; exit 1; }
[ -d "$LANES_SRC/allostatik" ] || { echo "error: $LANES_SRC not found — run from the allostatik repo" >&2; exit 1; }

rm -rf "$NPM_DEST" "$PIP_DEST" "$NPM_T/lanes" "$PIP_T/lanes"
mkdir -p "$NPM_T" "$PIP_T"
cp -R "$SRC" "$NPM_DEST"
cp -R "$SRC" "$PIP_DEST"
# The files a project gets only when it turns lanes on ride along beside the boilerplate, so
# the walkthrough has a second copy of lanes.sh to compare with the one it shows. They are
# carried, never placed: every installer copies project-boilerplate and nothing else.
cp -R "$LANES_SRC" "$NPM_T/lanes"
cp -R "$LANES_SRC" "$PIP_T/lanes"
# The upgrade path rides along (second channel for UPGRADING.md's cross-check):
for doc in UPGRADING.md CHANGELOG.md CONVERTING.md; do
  cp "$ROOT/$doc" "$NPM_T/$doc"
  cp "$ROOT/$doc" "$PIP_T/$doc"
done
# So does the lanes walkthrough. It is carried when it is here and named when it is not, so a
# tree that has no LANES.md yet still bundles, and a stale copy never rides in its place.
rm -f "$NPM_T/LANES.md" "$PIP_T/LANES.md"
if [ -f "$ROOT/LANES.md" ]; then
  cp "$ROOT/LANES.md" "$NPM_T/LANES.md"
  cp "$ROOT/LANES.md" "$PIP_T/LANES.md"
  LANES_DOC="LANES.md → both, beside UPGRADING.md"
else
  LANES_DOC="WARNING: no LANES.md at the repository root, so neither package carries the lanes walkthrough"
fi
# The licence text rides too: neither package root holds one in source, and a
# published package that carries no LICENSE ships its terms by reference only.
cp "$ROOT/LICENSE" "$ROOT/installers/npm/LICENSE"
cp "$ROOT/LICENSE" "$ROOT/installers/pip/LICENSE"
# Litter a working tree gathers and a package must not carry: Finder's files, and the cache
# Python leaves beside a script it ran (templates/lanes/ may hold one).
find "$ROOT/installers" -name '.DS_Store' -delete
find "$NPM_T" "$PIP_T" -type d -name '__pycache__' -prune -exec rm -rf {} +

count() { find "$1" -type f | wc -l | tr -d ' '; }
echo "bundled: templates/project-boilerplate →"
echo "  installers/npm/templates/  ($(count "$NPM_DEST") files)"
echo "  installers/pip/src/allostatik/templates/  ($(count "$PIP_DEST") files)"
echo "bundled: templates/lanes → the same two folders, carried and never placed"
echo "  installers/npm/templates/lanes/  ($(count "$NPM_T/lanes") files)"
echo "  installers/pip/src/allostatik/templates/lanes/  ($(count "$PIP_T/lanes") files)"
echo "  $LANES_DOC"
echo "  LICENSE → installers/npm/ and installers/pip/"
echo "Next: see installers/README.md 'Releasing' for the publish steps."
