# Workflow: implement a feature

1. **Inspect first.** Read the existing structure and conventions (Studio MCP `search_game_tree` /
   `script_grep`, or the files the user shared). Follow them unless unsafe. Scale the change to the risk — a small
   fix gets a small diff, not a framework.
2. **Plan (≤ 5 bullets):** server vs client, remotes (intent names, not "SetCoins"), data fields and their
   defaults, failure modes (leave mid-action, spam, streaming, respawn, shutdown, two servers). One
   ownership-map row for every new piece of state (architecture.md).
3. **Sharp edges:** scan `references/sharp-edges.md` rows for the touched areas (data, remotes, UI, physics,
   monetization); note the CX ids you must handle.
4. **Write** complete code; prefer adapting a template (SKILL.md §10). Pure logic → a separate module with no
   Instances or yields so it can be unit-tested (tests/luau pattern). `--!strict` on every file.
5. **Verify:**
   - `scripts/luau_lint.py` on the changed files (0 errors; warnings explained).
   - `scripts/audit_project.py` when remotes changed (the new remote is ✅ validated and rate-limited).
   - Type check if the user has a Rojo project: `rojo sourcemap -o sourcemap.json` then
     `luau-lsp analyze --sourcemap=sourcemap.json --definitions=<globalTypes.d.luau> src`.
   - Independent reviewer for remotes, data, purchases or trades (review-workflow.md §1).
   - Studio MCP verify loop if connected (studio-mcp.md §3); otherwise a test plan the user can run.
6. **Report:** files and exact locations, setup steps (Explorer paths, attributes, Config ids), test plan
   (Server & Clients with 2 players, phone, gamepad), what was actually checked, known limitations.

**Done when:** lint is clean, the plan's failure modes each have a line of code or a test that handles them,
and the report separates "verified" from "should work".
