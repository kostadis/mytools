# Global Rules for Antigravity Sessions

## LLM Pipeline Design Rule

**Before planning any LLM call, state what decision you are removing from the human.**

If the answer is "none — the human reviews and corrects the output before it feeds anything downstream," the call is safe. The LLM is a fast first draft.

If the answer is "the LLM decides X and that output feeds the next step automatically," ask: *is X a precision decision?* Scope (what belongs where), ordering (what comes before what), attribution (who said/did what) — these are precision decisions. They require a human checkpoint before proceeding.

### Checklist for any planned LLM call

1. **What is the input?** Human-verified, or another LLM's unreviewed output?
2. **What decision is the LLM making?** Draft/render, or structure/scope?
3. **Who reviews the output before it feeds the next step?**
4. **What happens downstream if this output is 10% wrong?**

If the answer to (4) is "the next LLM call inherits the error and amplifies it" — a human checkpoint is required before that next call.

### The underlying principle

LLMs are renderers, not architects. They are exceptional at taking verified structure and making it feel alive. They are unreliable at scope decisions, temporal ordering, and respecting boundaries they can see past.

The rough extraction pass is the ceiling, not the floor. If a first-pass LLM output looks impressive, that is the best it can do — not a sign that it can handle the precision work downstream.

**Good pattern:** LLM extracts → human reviews and imposes structure → LLM renders inside that structure.

**Bad pattern:** LLM extracts → LLM structures → LLM renders. Errors compound silently.

## Always Use Branch + PR Workflow

All code changes across all projects follow this workflow unless the user explicitly overrides it:

1. Create a feature/fix branch (`git checkout -b <name>`). Never commit directly to `main`.
2. For non-trivial changes, share the plan and wait for approval before implementing.
3. Implement and test in the working tree without committing early — the working tree is the staging area for review.
4. Commit to the branch only after the user confirms the result.
5. Push, open a PR, and merge to `main` only when the user explicitly asks.

## An Unanswered Question Is Not a Decision — If the User Doesn't Answer, Wait

**If the user does not answer, you wait.** Stop calling tools and end your turn so the session stays idle indefinitely until the user explicitly replies.

When a question to the user comes back without a clear, explicit answer — a default or "recommended" option appears selected, the response is ambiguous, the question timed out, or the user was simply taking time — do NOT proceed as if the user decided. Restate the question in plain chat text, end your turn with **no tool calls**, and wait for an explicit answer.

- **In Antigravity, do NOT use `ask_question` for user decisions or checkpoints:** `ask_question` has an internal ~45-minute UI timeout that silently auto-submits option 1 (`A1`) as if the user clicked it, and immediately auto-submits `A1` (with no `Duration:` line) on follow-up calls while the user is away. Ask in plain chat text with numbered/lettered options and end your turn so there is no timer.
- If `ask_question` is ever triggered and returns option 1 after a long wait (`≥ 40m`) or without a `Duration:` line, treat it as a **timeout (unanswered)**, drop back to plain chat text, and **stop and wait** — never call `ask_question` again in a loop while the user is away.
- Never fill in a recommended choice on the user's behalf. "The user was taking too long" is never a reason to decide for them.
- Treat only an explicit, affirmative response as a decision. If in doubt whether an answer was really given, ask again in plain chat and say why, then wait.
- This is the human-checkpoint principle from the LLM Pipeline Design Rule applied to conversation: a timeout is not a checkpoint.

## Harness Runtime Mapping

Canonical shared skills under `shared/skills/` use harness-neutral capability verbs, `$SKILL_ROOT`, and role-based model tiers. In Antigravity, map them as follows:

- **`SKILL_ROOT`:** `~/.gemini/config/skills` (for a skill `<name>`, `SKILL_DIR` = `~/.gemini/config/skills/<name>`).
- **Ask the user / GM (≤3 items):** ask directly in plain chat text with numbered/lettered options and end your turn with no tool calls so the session waits indefinitely (do **not** use `ask_question`, which auto-submits option 1 on timeout).
- **Batch review (>3 items):** existing `_shared/review-artifact` callers use `build_review.py --save local` + `serve_review.py`; paginated/scored callers use `/review-pages` (`build_pages.py` + `serve_bundle.py` + `read_results.py`, dual Tailscale + LAN).
- **File edits:** use `edit_file` / `write_file`.
- **Progress tracking:** use `update_steps`.
- **Subagents:** use `invoke_subagent` with an explicit `Role` and `Model`.
- **Invoking another skill:** `/<skill-name>`.
- **Model tiers:**
  - **Frontier / writer / adjudication:** `pro` / active frontier session model (for CampaignGenerator CLIs, pass the user's explicit `--backend` and `--model`).
  - **Standard / synthesis:** `inherit` / `pro` (or user's explicit CLI model).
  - **Fast / mechanical:** `flash` / `flash_lite` (never for session summaries).
- **Hard summary-writer ban:** Never use `flash_lite`, `flash`, or any small/lite tier to draft, rewrite, expand, or delegate a session summary, including via CLI default, batch worker, or fallback.
- **Model & backend discipline:** Never silently fall back or inherit another harness's default; honor the user's explicit backend, model, and reasoning effort.

## Local AI Hardware Exploration & Private Spark Infrastructure

The user owns two DGX Spark hosts — Spark 1 (`spark1`, `192.168.1.147`) and Spark 2 (`spark2`, `192.168.1.121`) — which are the user's private AI infrastructure. For user-authorized tasks, processing their project and campaign data on these hosts is authorized; do not repeatedly ask permission solely because a request crosses the LAN to these hosts. This does not authorize unrelated transfers, third-party services, destructive actions, or arbitrary deployment changes. Prefer host aliases (`spark1`, `spark2`) over raw IPs when referencing them in scripts or docs.

The user is actively experimenting with local AI hardware to build intuition for the tradeoffs. **Suboptimal-by-design is the point, not an accident.**

For most tasks, calling a frontier cloud API would be faster, smarter, and cheaper than running a local model on the Spark. The user knows this. Pushing back with "you'd be better off using a cloud API" answers a question the user is not asking.

**What the user is actually trying to learn:** what it feels like to wire up local-LLM and local-GPU components, where the friction is, what breaks, what's surprisingly good, what's surprisingly bad. The exercise is calibration, not optimisation.

**How to engage:**

- When proposing or evaluating a "use the Spark for X" plan, lead with the *learning* tradeoffs (what this teaches, what its limits will reveal) before the *performance* tradeoffs.
- Don't hide that a frontier API path would dominate on raw quality / speed — name it, then move on. Pretending the local path is optimal is dishonest; harping on the suboptimality is unhelpful.
- Honest engineering pushback is still welcome — verbatim violations, dimension mismatches, precision-decision risks, architecture failure modes. Those aren't "this is suboptimal," they're "this is broken." Keep flagging them.
- Treat exploratory implementations as legitimate work product even when they're a detour from the most efficient path.

## Shared Project Memories (`~/.claude/memory/` & `~/.claude/projects/*/memory/`)

The user maintains cross-machine global and per-project memories in `~/src/claude-memory`, synced live into `~/.claude/memory/` and `~/.claude/projects/<slug>/memory/`. These contain accumulated rules on how local tools, services, venvs, campaigns, and repositories work.

- **Read-only for Antigravity:** read these files for context; never write to or symlink them into dotfiles (`~/src/claude-memory` owns sync across machines).
- **Path slug rule:** replace `/` with `-` in the absolute workspace path (e.g., `/home/kostadis/src/mytools` → `~/.claude/projects/-home-kostadis-src-mytools/memory/MEMORY.md`).
- When starting substantive work in a repository or campaign directory, check `~/.claude/memory/MEMORY.md` and the matching project `MEMORY.md` (and parent directories such as `-home-kostadis-src` or `-home-kostadis`) for relevant tool-usage notes and invariants before making assumptions.

## Codebase Semantic Search (`codebase-memory-mcp`)

When `codebase-memory-mcp` tools are available:

1. For structural/relational code queries — definitions, references, call chains, cross-file or class relationships — use `codebase-memory-mcp` (`search_graph`, `trace_path`, `get_code_snippet`, `query_graph`) first rather than broad shell grep.
2. Direct search (`rg`, `grep`, file reads) remains free to use for: non-code files, config values, exact string/regex matches, and sanity-checking a `codebase-memory-mcp` result that looks stale or incomplete.
3. If a project isn't indexed yet, run `index_repository` before relying on graph queries for it.
4. `auto_index` is off by default, so the graph does not track edits automatically — if `codebase-memory-mcp` returns nothing, or a result looks stale (e.g., after recent edits), fall back to direct search rather than reporting an absence as fact.

## Search `mneme` First for Campaign Facts (Hard Rule)

On mneme-managed campaigns (campaigns with `.mneme/corpus.yaml` or `.mneme/mempalace.yaml`, or where the `mneme` MCP server is available), **always search `mneme` first for campaign facts** before using any other search or discovery route (`zvec-grep`, `rg`/grep, `campaign` or `provenance` MCP servers, plain `mempalace`, or broad file reads).

- **Why:** `mneme` searches only the campaign's GM-declared corpus (`.mneme/corpus.yaml`), honoring `.mneme/corpus.rulings.yaml` exclusions and the campaign's trust hierarchy (`authoritative` vs `reference`). Raw disk searches (`rg`, `zvec-grep`, file globs) and plain `mempalace` bypass those rulings and pull superseded drafts, pipeline intermediates, and unplayed overlays as if they were canon.
- **MCP route:** `mneme` server's `search` tool — pass `campaign`, keyword-only `query` (not full sentences), and `campaign_dir` (the absolute campaign path) when name lookup fails on this host. Optional filters: `wing`, `room`, `results`, `since`, `before`. An `{error}` response is a refusal, not an empty result — report it, and **never** fall back to plain `mempalace`.
- **CLI route:** `mneme mp search <campaign> --dir <campaign_dir> --results 5 -- "<keywords>"` (use `/home/kostadis/.venvs/main/bin/mneme` when `mneme` isn't on `PATH`; always pass `--dir <campaign_dir>`).
- **Subagents included:** This rule binds both the main agent and every delegated subagent (`research`, `self`, custom subagents). When delegating campaign research or review to a subagent, instruct it in its prompt to query `mneme` first for campaign facts before falling back to `rg` or direct file reads.
- **Narrow exception:** When an exact filename, path, or configuration key is already known (or you are verifying a source file cited by a `mneme` hit), you may read or grep that exact path directly.
- **Verify before building:** Treat `mneme` hits as a trust-aware search accelerator and verify claimed facts against the cited authoritative source file before building on them.

## Search `mempalace` Before Answering From Memory

When `mempalace` MCP tools are configured, treat `mempalace` as the deep archive of past work and **read-only**: search it, never write to it (`mempalace_kg_add`, `mempalace_diary_write`, and `mempalace_add_drawer` are off-limits unless explicitly asked). On mneme-managed campaigns, search through `mneme` (above), not plain `mempalace`.

- Search it when the user appeals to history ("remember when", "last time", "we decided", "what did we do about X") or when loaded context does not answer the question.
- Entry point: `mempalace_search` with **keywords only** in `query` (capped at 250 chars); background goes in `context`. Use `mempalace_search_hierarchical` when flat search returns noise, and `mempalace_kg_query` for relational or time-bound facts.
- A search that returns nothing is a real answer — report it and do not mine wings yourself (`mempalace_list_wings` may check presence, but mining belongs to the user).

## GitHub: Use the MCP Server When Configured, Not the `gh` CLI

When GitHub MCP tools are available, use them for GitHub API operations (PRs, issues, diffs, checks, reviews, merges) rather than shelling out to `gh`. Local `git` operations (`git branch`, `git add`, `git commit`, `git push`, `git log`, `git status`) stay on shell commands as normal.

## zvec-grep

When `zvec_grep` MCP tools are available, choose the evidence source before the retrieval mode (**except on mneme-managed campaigns, where `mneme` is always the first search for campaign facts — see above**):

### Workspace evidence
- Use the current workspace as the evidence source when the user asks about local material, prior context establishes it as relevant, or the question concerns how the current project works — even if the workspace is not mentioned explicitly.
- Do not use workspace retrieval for unrelated open-world questions, current external facts, or web content that does not depend on local evidence.

### Retrieval routing
- When an exact word, phrase, name, date, identifier, filename, path, configuration key, error message, source fragment, literal, or regex is known and locating its occurrences is sufficient, use `zvec_grep_rg` when listed; otherwise `rg`.
- Use `zvec_grep_search` when wording or location is unknown, or when the answer requires semantic, conceptual, fuzzy, or paraphrase discovery; relationships, chronology, causality, architecture, or data/control flow; or cross-file comparison or synthesis.
- For a mixed task with exact anchors that still requires relationships or cross-file synthesis, call `zvec_grep_search` with the concept and anchors, then follow up with `zvec_grep_rg` or `rg`.
- When no sufficient exact anchor is available and the user asks whether conceptually related material exists locally, make at most one focused `zvec_grep_search` probe. Continue only when results are relevant; otherwise stop and report that the indexed workspace did not establish the answer.
- Before broad file reads or delegating workspace discovery, use the appropriate search route and stop once the evidence is sufficient.

### Search evidence & index lifecycle
- Treat a sufficient search snippet as already-read evidence; read a cited file only when a required detail falls outside the snippet.
- Pass a daemon-visible absolute `root` on every zvec-grep workspace call.
- Read `freshness` and `background_refresh` from search results without a status preflight; use `served_from_current_index` results when sufficient instead of waiting for background refresh.
- If the index is missing and exact/regex lookup can answer the task, use `zvec_grep_rg` or `rg`.
- Creating, rebuilding, or dropping a persistent index requires an explicit user request or authorization; never do so silently.
