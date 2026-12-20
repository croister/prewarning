#!/bin/sh
# Start an installed PreWarning in a virtual display and check that it keeps
# running and writes its files to the home directory.
#
# Usage: smoke_test.sh <install dir> <command> [args...]
# Needs xvfb-run. Used by CI in clean containers, which run as root, so a
# write into the install directory would not fail; it is checked instead.
set -eu

RUN_SECONDS=20
install_dir="$1"
shift

export HOME="$(mktemp -d)"
stamp="$HOME/start-stamp"
touch "$stamp"
sleep 1
unset XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME

status=0
xvfb-run -a timeout "$RUN_SECONDS" "$@" > "$HOME/output.txt" 2>&1 || status=$?

echo "--- output"
tail -n 40 "$HOME/output.txt"
log="$HOME/.local/state/prewarning/logs/prewarning.log"
if [ -f "$log" ]; then
  echo "--- log"
  tail -n 40 "$log"
fi

# timeout exits with 124 when it had to stop the still running application.
if [ "$status" -ne 124 ]; then
  echo "FAIL: PreWarning exited with status $status within ${RUN_SECONDS}s"
  exit 1
fi

for path in \
  "$HOME/.config/prewarning/prewarning.ini" \
  "$HOME/.config/prewarning/logging.yaml" \
  "$HOME/.local/share/prewarning/sounds/ding.mp3" \
  "$log"; do
  if [ ! -f "$path" ]; then
    echo "FAIL: $path was not created"
    exit 1
  fi
done

changed="$(find "$install_dir" -newer "$stamp" -print)"
if [ -n "$changed" ]; then
  echo "FAIL: files were written inside $install_dir:"
  echo "$changed"
  exit 1
fi

echo "OK: PreWarning ran for ${RUN_SECONDS}s and wrote its files to the home directory"
