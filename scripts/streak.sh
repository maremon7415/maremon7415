#!/usr/bin/env bash
# Once a day: refresh the profile art and push it as one commit, which also keeps the contribution streak.
# The timer runs three times each evening; the later runs only act if the earlier ones failed.
# --force refreshes and pushes again on the same day.
set -euo pipefail
cd "$(dirname "$0")/.."

msg="chore: refresh profile art"
today=$(date +%F)
git pull --rebase --autostash --quiet
git push --quiet   # a commit that an earlier run could not push
if [ "${1:-}" != "--force" ] && [ "$(git log -1 --grep="^$msg" --date=format-local:%F --format=%cd)" = "$today" ]; then
  echo "$today: already refreshed"
  exit 0
fi
# token optional, only raises the API rate limit; a failed build must not cost the streak
{ python3 scripts/build_art.py && GITHUB_TOKEN="${GITHUB_TOKEN:-$(gh auth token 2>/dev/null || true)}" python3 scripts/build_sections.py; } >/dev/null \
  || echo "art build failed, committing what is there" >&2
git add -- '*.svg' projects data   # generated files only, never half-done README edits
git commit --quiet --allow-empty -m "$msg"
git push --quiet
echo "$today: pushed $(git rev-parse --short HEAD)"
