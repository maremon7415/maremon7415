#!/usr/bin/env bash
# Refresh the profile art and push it (stands in for the Actions workflow while the account's Actions are locked).
# With no contribution today it pushes even when nothing changed, to keep the streak.
set -euo pipefail
cd "$(dirname "$0")/.."

today=$(date +%F)
count=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); from build_art import fetch_days; print({d['date']: d['count'] for d in fetch_days()}.get('$today', 0))")
git pull --rebase --autostash --quiet
make --no-print-directory art >/dev/null
git add -- '*.svg' projects data   # generated files only, never half-done README edits
if [ "$count" -gt 0 ] && [ "${1:-}" != "--force" ] && git diff --cached --quiet; then
  echo "$today: art unchanged, nothing to push"
  exit 0
fi
git commit --quiet --allow-empty -m "chore: refresh profile art"
git push --quiet
echo "$today: pushed $(git rev-parse --short HEAD)"
