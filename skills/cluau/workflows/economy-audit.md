# Workflow: economy audit

Use for prices, rewards, progression speed, inflation, "players get rich too fast" or "nobody buys X".

1. **Map currencies:** every currency and item that acts like money — sources (earn rate per minute at the start,
   midgame and endgame) and sinks (upgrades, cosmetics, rerolls, fees). A source without a sink inflates; a sink
   nobody uses is dead content.
2. **Pacing:** build the upgrade table as JSON → `python3 scripts/economy_sim.py economy.json` → fix SLOW_START,
   GRIND_WALL, SPIKE, TRIVIAL, UNREACHABLE (game-design.md §3–4). Real players are 1.5–3× slower than the sim;
   compare with funnel data when the game is live (analytics-telemetry.md).
3. **Multipliers:** list every multiplier (passes, pets, rebirths, boosts, events, friends) and how they stack.
   Additive within a group, multiplicative across groups at most; cap or diminish stacking; run the sim with
   the max-stack case so it doesn't trivialise content.
4. **Exploits** (sharp-edges.md CX-01/02/05, CX-36–40): client-sent amounts, check-then-deduct races,
   NaN/negative/huge amounts, trade dupes, AFK farming, receipt replays, rejoin loops for daily rewards.
5. **Policy:** paid random items (exact odds, the policy-restricted path, paid shop refreshes count),
   paid-item trading (`IsPaidItemTradingAllowed`), regional pricing for gifting, no pay-to-skip pain
   (monetization-policy.md §4, §7–8).
6. **Telemetry check:** every source and sink sends an economy event through TelemetryService, so the next audit
   uses real numbers.

**Done when:** the sim shows no flags at normal and max-stack multipliers, every exploit row has a server-side
check, and every paid path passes the policy list.

**Output:** currency map, sim table with flags (before/after), multiplier table, exploit list, prioritised
changes with the metric each should move.
