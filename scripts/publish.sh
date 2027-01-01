#!/usr/bin/env bash
# Create the GitHub repo and push this checkout. Requires the GitHub CLI (gh)
# and an authenticated account (`gh auth login`). Default visibility: private.
set -euo pipefail

visibility="${1:-private}"
case "$visibility" in
  public|private) ;;
  *) echo "usage: $0 [public|private]" >&2; exit 2 ;;
esac

if ! command -v gh >/dev/null 2>&1; then
  echo "GitHub CLI not found. Install it, then run: gh auth login" >&2
  exit 1
fi

if ! gh auth status >/dev/null 2>&1; then
  echo "Not authenticated. Run: gh auth login" >&2
  exit 1
fi

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git init
fi

branch="$(git branch --show-current || true)"
if [ -z "$branch" ]; then
  git checkout -b main
fi

if [ -n "$(git status --porcelain)" ]; then
  echo "Committing changes..."
  git add -A
  git commit -m "Initial Agent-Astral snapshot"
fi

gh repo create Agent-Astral --"$visibility" --source=. --remote=origin --push