#!/bin/sh
set -eu
B="${BLENDER_BIN:-blender}"
export TMPDIR="$PWD/tmp" BLENDER_USER_CONFIG="$PWD/tmp/config" BLENDER_USER_DATAFILES="$PWD/tmp/blender" XDG_CACHE_HOME="$PWD/tmp/cache"
mkdir -p "$TMPDIR" "$BLENDER_USER_CONFIG" "$BLENDER_USER_DATAFILES" "$XDG_CACHE_HOME"
script="$1"; shift
exec "$B" --background --factory-startup --offline-mode --disable-autoexec --python-exit-code 1 --python "$script" -- "$@"
