#!/bin/sh
# Rebuild, verify, and bundle. Shared path flags are resolved in the caller's directory.
set -eu
here=$(CDPATH='' cd -P "$(dirname "$0")" && pwd)
python3 -B "$here/brief.py" "$@"
python3 -B "$here/check.py" "$@"
python3 -B "$here/package.py" "$@"
