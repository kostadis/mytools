#!/usr/bin/env bash
set -euo pipefail

root=$(mktemp -d "${TMPDIR:-/tmp}/antigravity-links-test-XXXX")
trap 'rm -rf "$root"' EXIT
repo=$root/repo
live=$root/live
mkdir -p "$repo/skills/alpha" "$repo/agents" "$live"
printf '# Rules\n' >"$repo/AGENTS.md"
printf '{"mcpServers":{}}\n' >"$repo/mcp_config.json"
# Mirror a fresh Antigravity install where mcp_config.json starts 0 bytes.
: >"$live/mcp_config.json"

run() {
  REPO_ANTIGRAVITY=$repo AGY_CONFIG_HOME=$live bash "$(dirname "$0")/../antigravity-links.sh" "$@"
}

# Missing links and empty mcp_config.json are reported and --apply fixes them.
if run >"$root/out" 2>&1; then exit 1; fi
grep -q '^missing  AGENTS.md$' "$root/out"
grep -q '^missing  skills$' "$root/out"
grep -q '^missing  agents$' "$root/out"
grep -q '^empty    mcp_config.json' "$root/out"
run --apply >/dev/null
run >/dev/null
test "$(readlink -f "$live/AGENTS.md")" = "$(readlink -f "$repo/AGENTS.md")"
test "$(readlink -f "$live/skills")" = "$(readlink -f "$repo/skills")"
test "$(readlink -f "$live/agents")" = "$(readlink -f "$repo/agents")"
test -f "$live/mcp_config.json"
test ! -L "$live/mcp_config.json"
cmp -s "$live/mcp_config.json" "$repo/mcp_config.json"

# Existing per-machine mcp_config.json is never overwritten.
printf '{"mcpServers":{"local":{"command":"demo"}}}\n' >"$live/mcp_config.json"
run --apply >/dev/null
grep -q '"demo"' "$live/mcp_config.json"

# A wrong symlink is repaired.
unlink "$live/skills"
ln -s "$repo/agents" "$live/skills"
if run >"$root/out" 2>&1; then exit 1; fi
grep -q '^wrong    skills$' "$root/out"
run --apply >/dev/null
test "$(readlink -f "$live/skills")" = "$(readlink -f "$repo/skills")"

# A real directory is preserved and keeps the run drifted.
unlink "$live/agents"
mkdir "$live/agents"
touch "$live/agents/keep-me.md"
if run --apply >"$root/out" 2>&1; then exit 1; fi
grep -q 'refusing: .*agents is a real file or directory' "$root/out"
test -f "$live/agents/keep-me.md"

echo "antigravity-links tests passed"
