# Analytics & Telemetry — Measure Before You Tune

> Last verified: 2026-12-27 against Roblox/creator-docs @ c8bbcdb (production/analytics/*, docs snapshot 2026-12-26).
> Code: `templates/server/TelemetryService.luau` + `templates/shared/TelemetryLogic.luau` (Lune-tested).

Big studios don't argue about whether the shop is "too expensive" — they read the funnel. Instrument the core
loop **before launch**, so the first weekend of players tells you where they quit.

## Contents
1. What the platform already gives you (don't rebuild it)
2. Limits that silently break dashboards
3. What to instrument (by question)
4. Naming and custom fields
5. Release workflow
6. Mistakes AI-written analytics makes

## 1. Already built in — use these, don't write a client-error remote

| Need | Where | Notes |
|---|---|---|
| Server **and client** errors with stack traces | Creator Hub → Monitoring → **Error Report** | Filter by version ("New errors since"), platform, OS; **rules** ignore/group noise (≤ 100 regex/exact rules) |
| One player's logs, FPS, memory, crash/exit reason | Monitoring → **Observability → Sessions** | Filter by funnel/custom events, "Has bug report", memory capacity; 5-min batches |
| Server logs and history | Observability → **Server Management** | Print `game.ServerRegion` (IATA code, server only) at startup to tie incidents to a datacenter |
| Retention, engagement, monetization, acquisition | Analytics dashboards | Automatic; no code |
| Who your players are, A/B segments | `AnalyticsService:GetPlayerSegmentsAsync(player)` | Server |

A custom `RemoteEvent` for client errors duplicates Error Report **and** gives exploiters a remote to spam.

## 2. Limits (per game, reset daily)

| Limit | Value | When exceeded |
|---|---|---|
| Requests | **120 + 20 × CCU per minute** (all servers) | throttled — batch with `value` (send "10 kills", not 10 events) |
| Custom event names | **100** | new names refused |
| Funnels / steps per funnel | **10 / 100** | refused |
| Economy currencies | **10** | refused — one currency "XP" + a class field, not `WarriorXP`, `MageXP` |
| Transaction types / item SKUs | 20 / 100 | grouped into "Other" |
| Custom-field values (3 fields combined) | 8,000 | grouped into "Other" |
| Where | **server only, published games only** | Studio and client calls do nothing |

`TelemetryLogic.budget` refuses or "Other"-maps names past these limits on one server and warns once — the
warning means a name is being built from data.

## 3. What to instrument (one question per event)

| Question | Event | Example |
|---|---|---|
| Where do new players quit? | `Onboarding(step, name)` — 5–10 steps, **after** the player completes each | 1 Spawned → 2 Moved → 3 First coin → 4 First upgrade → 5 Opened shop → 6 First purchase |
| Does the shop convert? | Recurring funnel `ShopCheckout`: Opened → Viewed item → Pressed buy → Purchased | session id per visit (`FunnelStart`) |
| Is the economy inflating? | `Economy` Source on every earn, Sink on every spend, with `endingBalance` | sources ≫ sinks for a week = prices will feel cheap, then progression dies |
| Which level is the wall? | `Progression` Start/Complete/Fail per level | fail rate > 60 % on one level = difficulty spike |
| Is feature X used? | `Custom("PetEquipped", 1, fields("Rarity - Epic"))` | one name + fields, never one name per pet |
| Did the update help? | Compare funnels and Error Report before/after a place version | ship one change at a time |

Genre starters: **obby** — Progression per stage, Custom "Skip used"; **simulator** — Economy (all
currencies), Onboarding to first rebirth; **tycoon** — funnel per droppers/upgrades; **round-based** —
recurring funnel per round (Joined → Survived 60 s → Won), Custom "Round length" bucketed;
**tower defense** — Progression per wave, Custom "Tower placed" + tower field.

## 4. Naming and custom fields

- Event names are dashboard labels: short, stable, PascalCase or "Two Words". **Never** concatenate ids,
  player names, timestamps or numbers (`"Level" .. n` → use Progression or a field). `TelemetryLogic.validName`
  rejects 4+ digit runs and odd characters.
- Up to 3 custom fields (`Enum.AnalyticsCustomFieldKeys.CustomField01/02/03.Name`), **string values only**.
  Bucket numbers (`TelemetryLogic.bucket(seconds, {0, 30, 60, 120})` → "30-59") to stay under 8,000 values.
  Prefixing values ("Class - Warrior") helps when reading charts later.
- Prefer `Enum.AnalyticsEconomyTransactionType` names: IAP, Shop, Gameplay, ContextualPurchase, TimedReward,
  Onboarding. `itemSku` is optional ("N/A" when omitted) — pass your stable item id, not the display name.
- Journeys (`LogJourneyEvent`) need a configuration published in Creator Hub first; names must match it exactly.

## 5. Release workflow (studio habit)

1. Before publishing: decide which chart will prove the change worked.
2. Publish → watch **Error Report** with "New errors since <version>" for 30–60 minutes.
3. Next day: compare the funnel step you changed against the previous version.
4. Weekly: economy sources vs sinks; top 5 errors; worst-converting funnel step.

## 6. Mistakes AI-written analytics makes

- Calling `AnalyticsService` from a LocalScript (does nothing) or testing in Studio and concluding "it's broken".
- Using the deprecated `FireCustomEvent` / `FireInGameEconomyEvent` / `FirePlayerProgressionEvent` (lint CL2xx).
- One event name per item/enemy/level → the 100-name limit is gone in a day.
- Logging every frame/hit → throttled; batch with `value`.
- Onboarding steps logged when the step **starts** instead of when it is completed.
- Step 1 logged on `PlayerAdded`: mobile players watching a pre-roll ad (Dec 2026) and players who quit during loading show up as FTUE drop-off. Log "Spawned" from `PresenceGate.WhenReady` (Connected + character).
- `endingBalance` before the change instead of after.
- Analytics calls without `pcall` that can throw inside gameplay code.
