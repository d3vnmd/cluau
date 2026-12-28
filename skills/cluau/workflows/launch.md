# Workflow: launch or big update

1. **Quality gates:** lint 0 errors, audit_project table reviewed, independent review on money/data paths, unit
   tests (pure modules) green, strict type check clean if the project uses Rojo (`luau-lsp analyze` with the
   project sourcemap).
2. **Playtests:** Server & Clients (2–3 players) — join, leave mid-action, rejoin, purchase, trade, respawn;
   real low-end Android; gamepad-only pass; 30-minute soak watching memory. **Join flow:** Player Emulator →
   Show Preroll Ad — no round, timer, tutorial or damage until `Player.Presence` is Connected (lint CL120/CL121).
3. **Data safety:** Open Cloud snapshot before schema changes; key pattern unchanged; BindToClose verified;
   rollback plan.
4. **Monetization compliance:** ProcessReceipt idempotent and audited-safe, odds disclosed, PolicyService paths,
   no dark patterns (monetization-policy.md). Paid shop refreshes count as paid random items; ad rewards only for
   13+ in their own campaign.
5. **Store page:** icon ≥ 512², 2+ thumbnails 1920×1080 (personalization), honest title/description, content
   questionnaire, localization on (polish-qa-launch.md §9).
6. **Live-ops ready:** ConfigService defaults safe, events and restocks scheduled (LiveOpsService), analytics
   instrumented through TelemetryService: onboarding funnel (5–10 completed steps), shop funnel, every currency
   source/sink, progression per level (analytics-telemetry.md §3). Decide which chart proves the launch worked.
6b. **Text & compliance sweep:** every player-editable text surface goes through PlayerTextService (filter +
   60 s/player/surface); no `Motor6D`/`C0` code on R15 avatars (lint CL026, Avatar Joint Upgrade 2027-02-18);
   `luau_lint.py` shows no CL024/CL025 datatype aliases.
7. **Ship:** publish to staging → smoke test → production (Open Cloud CI or manual) → watch **Error Report**
   ("New errors since <version>") and Observability sessions for the first hours; soft-shutdown plan for hotfixes.

**Done when:** every gate above has a result written down (pass, or a known issue with an owner and a date),
and the rollback plan was rehearsed once in staging.
