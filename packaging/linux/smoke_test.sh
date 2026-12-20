#!/bin/sh
# Start PreWarning in a virtual display and check that it keeps running and
# writes its files where it should.
#
# Usage: smoke_test.sh [--portable] <app dir> <command> [args...]
#
# An installed copy must write to the home directory and nothing inside the
# app dir. A portable copy (--portable, the zip) must write its logs and state
# next to the app and nothing to the home directory.
#
# Needs xvfb-run. Used by CI in clean containers, which run as root, so a
# write into the app dir would not fail; it is checked instead.
set -eu

RUN_SECONDS=20
# Must match utils/app_dirs.py and the PyInstaller layout.
APP_DIR_NAME="prewarning"
RESOURCES_DIR_NAME="_internal"

portable=no
if [ "${1:-}" = "--portable" ]; then
  portable=yes
  shift
fi
app_dir="$1"
shift

work="$(mktemp -d)"
export HOME="$(mktemp -d)"
unset XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME
stamp="$work/start-stamp"
touch "$stamp"
sleep 1

if [ "$portable" = yes ]; then
  resources="$app_dir/$RESOURCES_DIR_NAME"
  config_dir="$resources/config"
  sounds_dir="$resources/sounds"
  log="$resources/logs/prewarning.log"
  data_dir="$resources/data"
else
  config_dir="$HOME/.config/$APP_DIR_NAME"
  sounds_dir="$HOME/.local/share/$APP_DIR_NAME/sounds"
  log="$HOME/.local/state/$APP_DIR_NAME/logs/prewarning.log"
  data_dir="$HOME/.local/state/$APP_DIR_NAME"
fi

fail() {
  echo "FAIL: $1"
  exit 1
}

status=0
xvfb-run -a timeout "$RUN_SECONDS" "$@" > "$work/output.txt" 2>&1 || status=$?

echo "--- output"
tail -n 40 "$work/output.txt"
if [ -f "$log" ]; then
  echo "--- log"
  tail -n 40 "$log"
fi

# timeout exits with 124 when it had to stop the still running application.
[ "$status" -eq 124 ] || fail "PreWarning exited with status $status within ${RUN_SECONDS}s"

for path in "$config_dir/prewarning.ini" "$config_dir/logging.yaml" "$sounds_dir/ding.mp3" "$log"; do
  [ -f "$path" ] || fail "$path was not created"
done
[ -d "$data_dir" ] || fail "$data_dir was not created"
[ -n "$(find "$log" -newer "$stamp")" ] || fail "$log was not written by this run"

if [ "$portable" = yes ]; then
  for path in "$HOME/.config/$APP_DIR_NAME" "$HOME/.local/share/$APP_DIR_NAME" "$HOME/.local/state/$APP_DIR_NAME"; do
    [ ! -e "$path" ] || fail "the portable copy wrote to $path"
  done
  echo "OK: PreWarning ran for ${RUN_SECONDS}s and wrote its files next to the application"
else
  changed="$(find "$app_dir" -newer "$stamp" -print)"
  [ -z "$changed" ] || fail "files were written inside $app_dir: $changed"
  echo "OK: PreWarning ran for ${RUN_SECONDS}s and wrote its files to the home directory"
fi
