#!/bin/sh
# Run from a new test folder. Pass the output folder as $1. Supply NODE_PATH for playwright-core.
set -eu
: "$1"
S="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
O="$(CDPATH= cd -- "$1" && pwd)"
export O
if [ -e opened ]; then echo 'Choose an empty directory to preserve the original run.' >&2; exit 1; fi
export PYTHONDONTWRITEBYTECODE=1
mkdir -p tmp
export TMPDIR="$PWD/tmp/"
python3 -B "$S/open_archives.py"
python3 -B "$S/install_check.py"
node "$S/browser.cjs"
node "$S/zoom.cjs"
python3 -B "$S/independent.py"
