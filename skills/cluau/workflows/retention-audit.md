# Workflow: retention audit

Use for low D1/D7, short sessions, "players leave after 5 minutes" or planning live-ops.

1. **Reconstruct the loop** from the game (playtest or code/config): action → reward → progression →
   reinvestment, at session, daily, weekly and long-term scales (retention-design.md §2).
2. **First-session walkthrough with timestamps** (retention-design.md §4 table): first control, first reward,
   first upgrade, first new mechanic, first "wow", first reason to return. Mark anything later than target.
   Play it on a phone, as a new account, with no friends in the server.
3. **Stall points:** economy_sim walls (economy-audit.md), confusing UI (ui-screen.md squint test), dead ends,
   empty servers (max players, matchmaking), long loads, pre-roll ads before the first reward (`Player.Presence`).
4. **Hook inventory** per time scale; the missing scales are the opportunities (daily is usually the gap). Social
   hooks count double: inviting a friend is the strongest return reason (game-design.md §7).
5. **Data:** funnels through TelemetryService (onboarding 5–10 steps, shop funnel), D1/D7/D30 and session length
   from the Creator Dashboard; plan one Experiment for the biggest stall (analytics-telemetry.md).
6. **Ethics and policy pass:** retention-design.md §6 red lines (no fake timers, no loss-aversion traps, no
   punishing absence) and monetization-policy.md §7.

**Done when:** every first-session milestone has a timestamp and a target, the biggest stall has a measurable
fix with a metric, and nothing in the plan crosses a red line.

**Output:** stall list, missing hooks, 3–5 prioritised changes, each with its expected metric impact and how it
will be measured.
