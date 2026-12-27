#!/usr/bin/env bash
set -euo pipefail

# In a function so bash reads it all first: the pull below can replace this file.
main() {
  : "${PROBE_PRIVATE_DIR:?PROBE_PRIVATE_DIR is unset}"
  if [ ! -f "$PROBE_PRIVATE_DIR/BASKET.md" ]; then
    echo "run-distinguish: no BASKET.md in $PROBE_PRIVATE_DIR" >&2
    exit 1
  fi

  mkdir -p "$PROBE_PRIVATE_DIR/runs"
  exec >>"$PROBE_PRIVATE_DIR/runs/distinguish.log" 2>&1
  echo "── run-distinguish $(date -Iseconds) ──"

  cd "$(dirname "$(readlink -f "$0")")/../.."
  if [ "$(git rev-parse --abbrev-ref HEAD)" != main ]; then
    echo "run-distinguish: checkout is not on main" >&2
    exit 1
  fi
  git pull --ff-only origin main

  # Grant no git add, commit or push. Agent is needed for the prompt's verify pass.
  claude -p "/distinguish" \
    --add-dir "$PROBE_PRIVATE_DIR" \
    --allowedTools "Read,Write,Edit,Glob,Grep,Agent,Bash(printenv *),Bash(test *),Bash(date *),Bash(python3 *),Bash(git log *),Bash(git rev-parse *),Bash(grep *),Bash(sha256sum *),Bash(sh *)"
}

main "$@"
exit
