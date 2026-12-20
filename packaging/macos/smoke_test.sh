#!/bin/sh
# Start PreWarning.app and check that it keeps running, writes its files to
# ~/Library and writes nothing inside the bundle.
#
# Usage: smoke_test.sh <path to PreWarning.app>
# Used by CI on macOS runners.
set -eu

RUN_SECONDS=20
# Must match scripts/package_macos.py and utils/app_dirs.py.
EXECUTABLE_NAME="prewarning"
DATA_DIR_NAME="PreWarning"

app="$1"
executable="$app/Contents/MacOS/$EXECUTABLE_NAME"

fail() {
  echo "FAIL: $1"
  exit 1
}

[ -x "$executable" ] || fail "$executable is missing or not executable"
codesign --verify --deep --strict "$app" || fail "the code signature of $app is invalid"

export HOME="$(mktemp -d)"
support="$HOME/Library/Application Support/$DATA_DIR_NAME"
logs="$HOME/Library/Logs/$DATA_DIR_NAME"
stamp="$HOME/start-stamp"
touch "$stamp"
sleep 1

"$executable" > "$HOME/output.txt" 2>&1 &
pid=$!
sleep "$RUN_SECONDS"
running=yes
kill -0 "$pid" 2>/dev/null || running=no
kill "$pid" 2>/dev/null || true
wait "$pid" 2>/dev/null || true

echo "--- output"
tail -n 40 "$HOME/output.txt"
if [ -f "$logs/prewarning.log" ]; then
  echo "--- log"
  tail -n 40 "$logs/prewarning.log"
fi

[ "$running" = yes ] || fail "PreWarning exited within ${RUN_SECONDS}s"

for path in \
  "$support/prewarning.ini" \
  "$support/logging.yaml" \
  "$support/sounds/ding.mp3" \
  "$logs/prewarning.log"; do
  [ -f "$path" ] || fail "$path was not created"
done

changed="$(find "$app" -newer "$stamp" -print)"
[ -z "$changed" ] || fail "files were written inside $app: $changed"

echo "OK: PreWarning ran for ${RUN_SECONDS}s and wrote its files to ~/Library"
