# Workflow: debug an error

Use for an Output error, a warning, "nothing happens", or behaviour that differs between Studio and live.

1. **Get the facts:** exact Output text with the path:line (red = error, orange = warning), when it happens
   (join, respawn, after N minutes, only for the second player), Studio vs live, which device. Ask for the
   message and the script if missing — don't guess blind.
2. **Classify** with debugging-testing.md §1–2: nil index (the value before the dot is nil), infinite yield
   (`WaitForChild` on a wrong path or a streamed-out part), wrong container (LocalScript in Workspace,
   Script in ReplicatedStorage), deprecated API (run the linter), permission (`HttpService`, API services,
   ownership), streaming (CX-48), `ResetOnSpawn` UI, yield inside a callback that must not yield.
3. **Studio vs live** (debugging-testing.md §3): API access, DataStores in Studio, Player Emulator,
   `Player.Presence` during pre-roll ads (CL120/CL121), real latency and device performance.
4. **One hypothesis at a time.** Read the failing line, print the value before the dot, check the replication
   boundary (architecture.md §2) — a client can't see ServerStorage, a server can't see PlayerGui changes.
5. **Reproduce:** with Studio MCP `start_stop_play` → reproduce → `get_console_output` (studio-mcp.md §3);
   otherwise give the user a numbered reproduction checklist (which play mode, how many players, which steps).
6. **Fix the cause, not the symptom.** No blanket `pcall` around code that shouldn't fail, no `task.wait(1)`
   "to let it load" — wait for the actual signal. Explain the cause in 1–2 sentences.
7. **Look around:** list other real bugs seen nearby (security, leaks, deprecated APIs) briefly; run
   `scripts/luau_lint.py` on the touched files.
8. **Regression guard:** a guard clause, a Lune spec for pure logic (tests/luau pattern), or a lint rule if the
   bug class can recur.

**Done when:** the reproduction steps no longer produce the error, the fix is explained, and the linter is clean
on the changed files. If you couldn't reproduce it, say so and say what evidence the fix rests on.
