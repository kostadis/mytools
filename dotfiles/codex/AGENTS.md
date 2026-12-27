# Global Rules for Codex Sessions

## User Private AI Infrastructure

Spark 1 (`spark1`, `192.168.1.147`) and Spark 2 (`spark2`, `192.168.1.121`) are the user's private AI infrastructure. For user-authorized tasks, processing their project and campaign data on these hosts is authorized. Do not repeatedly ask permission solely because a request crosses the LAN to these hosts. This does not authorize unrelated transfers, third-party services, destructive actions, or arbitrary deployment changes.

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

## An Unanswered Question Is Not a Decision — If the User Doesn't Answer, Wait

**If the user does not answer, you wait.** Stop calling tools and end your turn so the session stays idle indefinitely until the user explicitly replies.

When a question to the user comes back without a clear, explicit answer — a default or "recommended" option appears selected, the response is ambiguous, a question widget timed out, or the user was simply taking time — do NOT proceed as if the user decided. Restate the question in plain chat text, end your turn with **no tool calls**, and wait for an explicit answer.

- Never rely on an interactive question tool that auto-submits a default/first choice on timeout; if a question widget times out or returns without unmistakable user input, switch to plain chat text and stop so no timer runs.
- Never fill in a recommended choice on the user's behalf. "The user was taking too long" is never a reason to decide for them.
- Treat only an explicit, affirmative response as a decision. If in doubt whether an answer was really given, ask again in plain chat and say why, then wait.
- This is the human-checkpoint principle from the LLM Pipeline Design Rule applied to conversation: a timeout is not a checkpoint.

## Harness Runtime Mapping

Canonical shared skills under `shared/skills/` use harness-neutral capability verbs, `$SKILL_ROOT`, and role-based model tiers. In Codex, map them as follows:

- **`SKILL_ROOT`:** `~/.codex/skills` (for a skill `<name>`, `SKILL_DIR` = `~/.codex/skills/<name>`).
- **Ask the user / GM (≤3 items):** ask directly in plain chat text with numbered/lettered options and end your turn so the session waits indefinitely (avoid any widget that auto-submits on timeout).
- **Batch review (>3 items):** existing `_shared/review-artifact` callers use `build_review.py --save local` + `serve_review.py`; paginated/scored callers use `$review-pages` (`build_pages.py` + `serve_bundle.py` + `read_results.py`, dual Tailscale + LAN).
- **File edits:** use `apply_patch`.
- **Progress tracking:** use `update_plan`.
- **Subagents:** use Codex subagent delegation with an explicit model.
- **Invoking another skill:** `$<skill-name>`.
- **Model tiers:**
  - **Frontier / writer / adjudication:** Astra (`gpt-6.2-astra` on `codex-cli`).
  - **Standard / synthesis:** user's selected standard Codex model.
  - **Fast / mechanical:** small/fast tier (never for session summaries).
- **Hard summary-writer ban:** Never use a small/lite tier to draft, rewrite, expand, or delegate a session summary, including via CLI default, batch worker, or fallback; require Astra or the user's explicitly selected frontier writer.
- **Model & backend discipline:** Never silently fall back or inherit another harness's default; honor the user's explicit backend, model, and reasoning effort.
