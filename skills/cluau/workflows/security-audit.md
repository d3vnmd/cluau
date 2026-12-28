# Workflow: security audit

Use when the user asks for exploits, dupes, "is this safe", or before any launch that touches money, data or
trading. Threat model: the client is the attacker's — every remote argument, every timing, every replicated
property the client owns is attacker-controlled (networking-security.md §1).

1. **Map** (`python3 scripts/audit_project.py <src>`): remote table (validated / rate-limited / yields before
   mutation), placement problems (server code in ReplicatedStorage, secrets in client-visible config),
   DataStore map, ProcessReceipt locations. A Studio-only user: Studio MCP `script_grep` for
   `OnServerEvent`, `OnServerInvoke`, `ProcessReceipt`, `:GetAsync(`, `:SetAsync(`, `:UpdateAsync(`.
2. **Lint** (`python3 scripts/luau_lint.py <src>`): the security rules are CL060, CL073 and CL110–CL122. Treat
   every error as a finding until proven safe; an ignore comment needs a one-line reason.
3. **Trace every unvalidated handler** in order: types → rate → state → yield → mutation
   (networking-security.md §3–4). Concretely, for each handler answer:
   - Are all arguments type- and range-checked (NaN, inf, negative, huge, wrong Instance, foreign player)?
   - Is there a per-player rate limit (RateLimiter) and a cost for spamming it?
   - Does it check state (alive, in range, owns the item, round phase) on the server?
   - Can a yield between check and mutation let two calls both pass (check-then-deduct race)?
   - Interaction handlers (prompts, clicks, touches): server-side distance check against the character.
4. **Money paths:** ProcessReceipt idempotent (receipt id persisted with the grant, `PurchaseGranted` only after
   the save), prices from server config never from the client, trades through the TradeService pattern
   (two-phase, journaled, both sides locked), paid random items per monetization-policy.md §4.
5. **Data:** session lock, load failure → kick or read-only (never play on default data that will overwrite),
   BindToClose saves, key pattern stable, budgets and retries (data-persistence.md §3–5, §9).
6. **Movement & physics:** client network ownership of shared parts, speed/teleport sanity on the server
   (networking-security.md §6), Server Authority for competitive games (server-authority.md).
7. **Free models & plugins:** search for `require(<number>)`, `getfenv`, `loadstring`, obfuscated strings and
   unexpected `HttpService` calls (networking-security.md §8).
8. **Independent reviewer** on the three riskiest files (review-workflow.md §2–3); fix, then re-review.

**Done when:** every remote in the table is ✅ or has a written reason; lint shows 0 security errors; every
money path has an idempotency key; the reviewer found nothing new on the second pass.

**Output:** findings by severity (CX id, file:line, attack scenario in one sentence, fix), then the fixes, then
what remains unverified (e.g. "trade rollback not tested live").
