#!/usr/bin/env python3
"""List every line of the three shipped scripts that looks like it could write, delete,
reach the network, run git or run built-up code.

UPGRADING.md's table "What each script can do" is our statement, as the publisher, of what
the scripts can do, and a script the project does not have yet is approved on that table
rather than by reading it. This list is what keeps the table honest: test-installers.sh
compares it with scripts/script-capabilities.txt, the reviewed copy, and fails on any new
or changed line. The pattern over-matches on purpose (an awk comparison reads as a
redirect); a false line costs a reviewer a glance, a missed one is the real risk.

When the test fails: read each new line, update UPGRADING.md's table if what a script can
do has changed, then refresh the reviewed copy:
    python3 scripts/script-capabilities.py > scripts/script-capabilities.txt
"""
import pathlib, re, sys

SCRIPTS = ("state-check.sh", "build-index.sh", "check-entries.sh")
PAT = re.compile(r"""(?<![\w-])(rm|rmdir|unlink|shred|mv|cp|ln|mkdir|touch|mktemp|tee|dd|truncate|install|chmod|chown|xargs|eval|exec|source|curl|wget|nc|ssh|scp|rsync|git|g|run)(?![\w-])
 |-delete\b|sed\s+-i|perl\s+-i|https?://|>>?\s*(?!&|=)[^\s=]|(?<![\w-])\.\s+["$/]|(?<![\w-])(sh|bash|zsh|python3?|perl|node)\s+-c\b""", re.X)


def lines(root):
    d = pathlib.Path(root) / "templates/project-boilerplate/allostatik/scripts"
    out = []
    for name in SCRIPTS:
        for line in (d / name).read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and PAT.search(s):
                out.append(f"{name}: {s}")
    return sorted(out)


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent
    print("\n".join(lines(root)))
