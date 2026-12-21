#!/usr/bin/env bash
set -euo pipefail

root=$(mktemp -d "${TMPDIR:-/tmp}/codex-links-test-XXXX")
trap 'rm -rf "$root"' EXIT
repo=$root/repo
shared=$root/shared
codex_home=$root/codex_home
live=$codex_home/skills
mkdir -p "$repo/skills/alpha" "$repo/skills/beta" "$shared/gamma" "$live"
ln -s "$shared/gamma" "$repo/skills/gamma"
ln -s "$root/nonexistent/target" "$repo/skills/dangling"
printf 'repo rules\n' > "$repo/AGENTS.md"

run() {
  REPO_CODEX=$repo CODEX_HOME=$codex_home bash "$(dirname "$0")/../codex-links.sh" "$@"
}

# Missing links (dir skill, dir-symlink skill, and AGENTS.md) are reported and --apply creates them.
if run >"$root/out" 2>&1; then exit 1; fi
grep -q '^missing  alpha$' "$root/out"
grep -q '^missing  gamma$' "$root/out"
grep -q '^missing  AGENTS.md$' "$root/out"
if grep -q 'dangling' "$root/out"; then
  echo "unexpectedly managed dangling symlink" >&2
  exit 1
fi
run --apply >/dev/null
run >/dev/null
test "$(readlink -f "$live/alpha")" = "$(readlink -f "$repo/skills/alpha")"
test "$(readlink -f "$live/gamma")" = "$(readlink -f "$shared/gamma")"
test "$(readlink -f "$codex_home/AGENTS.md")" = "$(readlink -f "$repo/AGENTS.md")"
test ! -e "$live/dangling"
test ! -L "$live/dangling"

# A wrong skill symlink is repaired.
unlink "$live/alpha"
ln -s "$repo/skills/beta" "$live/alpha"
if run >"$root/out" 2>&1; then exit 1; fi
grep -q '^wrong    alpha$' "$root/out"
run --apply >/dev/null
test "$(readlink -f "$live/alpha")" = "$(readlink -f "$repo/skills/alpha")"

# A wrong AGENTS.md symlink is repaired.
unlink "$codex_home/AGENTS.md"
ln -s "$repo/skills/alpha" "$codex_home/AGENTS.md"
if run >"$root/out" 2>&1; then exit 1; fi
grep -q '^wrong    AGENTS.md$' "$root/out"
run --apply >/dev/null
test "$(readlink -f "$codex_home/AGENTS.md")" = "$(readlink -f "$repo/AGENTS.md")"

# A real directory is preserved and keeps the run drifted.
unlink "$live/beta"
mkdir "$live/beta"
touch "$live/beta/keep-me"
if run --apply >"$root/out" 2>&1; then exit 1; fi
grep -q 'refusing: .*beta is a real file or directory' "$root/out"
test -f "$live/beta/keep-me"

# Restore beta so we can test real AGENTS.md protection independently.
rm -rf "$live/beta"
run --apply >/dev/null

# A real AGENTS.md file is preserved byte-for-byte and keeps the run drifted.
unlink "$codex_home/AGENTS.md"
printf 'keep-live-spark\n' > "$codex_home/AGENTS.md"
if run --apply >"$root/out" 2>&1; then exit 1; fi
grep -q 'refusing: .*AGENTS.md is a real file or directory' "$root/out"
test "$(cat "$codex_home/AGENTS.md")" = "keep-live-spark"

# CODEX_SKILLS_HOME override still works without touching CODEX_HOME/AGENTS.md.
custom_live=$root/custom_live
mkdir -p "$custom_live"
REPO_CODEX=$repo CODEX_HOME=$root/other_home CODEX_SKILLS_HOME=$custom_live bash "$(dirname "$0")/../codex-links.sh" --apply >/dev/null
test "$(readlink -f "$custom_live/gamma")" = "$(readlink -f "$shared/gamma")"
test ! -e "$root/other_home/AGENTS.md"
test ! -L "$root/other_home/AGENTS.md"

echo "codex-links tests passed"
