# Monetization & Platform Policy

> Last verified: 2026-12-27 against Roblox/creator-docs @ c8bbcdb (docs snapshot 2026-12-26). Re-verify with `tools/verify_api_refs.py`.

Cluau builds monetization that is **correct** (never loses or duplicates purchases), **compliant** (Roblox Terms, Community Standards, regional laws via PolicyService), and **fair** (no manipulative dark patterns). Fair monetization also retains players better.

## Contents
1. Product types
2. Developer products — ProcessReceipt
3. Game passes
4. Paid random items (loot boxes)
5. Subscriptions, Roblox Plus, private servers
6. Ads, rewarded video, external links
7. Dark patterns to refuse
8. Pricing guidance
9. Testing purchases

---

## 1. Product types

| Type | Bought | Use for | Grant on |
|---|---|---|---|
| Game Pass | once | permanent perks (VIP, 2× coins, extra slot) | join (ownership check) + purchase finished event |
| Developer Product | repeatable | currency packs, boosts, revives, skips | `ProcessReceipt` |
| Subscription | monthly | ongoing benefits | `MarketplaceService:GetUserSubscriptionStatusAsync` / `UserSubscriptionStatusChanged` |
| Avatar items / UGC | Marketplace | cosmetics outside game | – |
| Private servers | monthly | small groups | configured in Creator Dashboard |

## 2. Developer products — ProcessReceipt

Rules (all mandatory):

1. Assign `MarketplaceService.ProcessReceipt` **exactly once**, in **one server script**. Assigning it again replaces the previous handler.
2. Look up the player by `receiptInfo.PlayerId`. If not in server → `NotProcessedYet` (Roblox will retry when they rejoin).
3. Wait for the player's data to be loaded (bounded); if it isn't → `NotProcessedYet`.
4. **Idempotency**: if `receiptInfo.PurchaseId` is already recorded in the player's data → `PurchaseGranted` (already given).
5. Grant the product via a handler table keyed by `ProductId`. If the handler errors → `NotProcessedYet`.
6. Record `PurchaseId` in the **same session-locked profile** as the grant, then save immediately (yielding inside `ProcessReceipt` is allowed). Return `PurchaseGranted` only when that save succeeded. If it failed, return `NotProcessedYet`: the grant and receipt id are still together in the live profile, and when Roblox retries, the idempotency check in step 4 returns `PurchaseGranted` without granting twice. If the session was lost entirely, both the grant and the record are gone, so the retry correctly grants again.
7. Never grant from client calls like `PromptProductPurchaseFinished` — that event is informational only.
8. **Roblox sells listed developer products outside your game** (home page, search, after Robux purchases) and **audits ProcessReceipt continuously** — products whose handling fails are removed from those surfaces. The callback also fires on join, has no timeout, and the same purchase can be processed on two servers at once (the session lock + recorded PurchaseId makes that safe). If no callback is set, receipts are auto-acknowledged and lost.
9. Block purchase prompts while a player's data failed to load. Read prices with `GetProductInfoAsync` (hard-coded prices break price optimization, which needs ~60k transactions / 30 days). From **2027-01-21** `GetProductInfoAsync` no longer returns `ProductId` for game passes and assets — key passes by their pass id (developer products and `receiptInfo.ProductId` are unaffected).

Template: `templates/server/MonetizationService.luau`.

## 3. Game passes

- On join: `MarketplaceService:UserOwnsGamePassAsync(player.UserId, passId)` in `pcall` (retry once), cache result in a session table/attribute.
- On purchase in-game: `MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(player, passId, wasPurchased) ... end)` on the server → grant if `wasPurchased`.
- Perks must be applied server-side (e.g. coin multiplier read by the server when awarding coins).
- Gifting a pass isn't possible; design gift flows with developer products.
- Prompt from the client with `MarketplaceService:PromptGamePassPurchase(player, passId)` after an explicit button press.

## 4. Paid random items

Applies to any random reward obtainable directly or indirectly with Robux (eggs/crates/spins bought with Robux or Robux-purchased currency).

- **Show exact odds** for every possible item before purchase, in the purchase UI.
- Call `PolicyService:GetPolicyInfoForPlayerAsync(player)` (server, pcall) and if `ArePaidRandomItemsRestricted` is true → hide/disable paid random purchases for that player (offer direct purchase alternatives or free-currency-only versions).
- Implement weighted randomness on the server with `Random.new()`; publish the same weights the server uses (single source of truth in config).
- **Odds as percentages that add up to 100%.** If rounding makes them miss, round each to at least four places past its first non-zero digit (the docs' own example shows `0.00000596%`) and add "Probabilities are rounded and may not sum to exactly 100%." (Paid random items FAQ, Dec 2026.)
- **Pity systems:** if every purchase changes the next roll's odds, show the updated odds before each purchase; if odds stay fixed until a threshold, disclose how many purchases trigger the change.
- **Odds that change over time** (weekend boosts, events) are allowed only if every rate and condition is shown at the point of purchase.
- **These count as paid random items too:** a chain of paid steps that ends in a "free" random item (the whole chain is one paid random item); a **paid shop refresh/re-roll** (show the pool and odds, or an accessible "Info" view before purchase; for huge uniform pools a tooltip such as "1 of 16,777,216 colors, 0.00000596% each" is enough); keys, re-roll tokens and spin tickets bought with Robux.
- **Every outcome must benefit the player.** No skin for a weapon they don't own, no duplicate that does nothing.
- **Never give a random item as a reward for watching a video ad** — Advertising Standards forbid it even though it's free.
- Unique-drop pools: once a player owns the only copy of an outcome, recompute and show the remaining odds for that player.

```lua
local function rollWeighted(rng: Random, entries: { { id: string, weight: number } }): string
	local total = 0
	for _, entry in entries do
		total += entry.weight
	end
	local roll = rng:NextNumber(0, total)
	local acc = 0
	for _, entry in entries do
		acc += entry.weight
		if roll <= acc then
			return entry.id
		end
	end
	return entries[#entries].id
end
```

## 5. Subscriptions, Roblox Plus, private servers

- **Roblox Plus** (launched 2026-04-30, $4.99/month) replaced new Premium sign-ups. Check `player.HasRobloxSubscription` (not the deprecated `MembershipType`) for small subscriber perks; prompt with `MarketplaceService:PromptRobloxSubscriptionPurchase(player)` only from explicit UI. Roblox funds the subscriber discount on your products (creator share rises to 78% / 88% at 10% / 20% discount) and pays up to 750 Robux per sign-up through your game.
- Engagement-based payouts reward real session quality — never pad sessions artificially.
- Experience subscriptions: Robux subscriptions ≥ 49 R$/month (70% share); local-currency tiers $2.99–$14.99. Check status on join (`GetUserSubscriptionStatusAsync`, pcall) and handle lapsing gracefully.

## 6. Ads, rewarded video, external links

- Use Roblox's official ad products and follow their placement rules. **Rewarded video ads must grant a developer product through ProcessReceipt** (never Robux as the reward). Check `PolicyInfo` fields (`AreAdsAllowed`, `IsSubjectToChinaPolicies`, `IsPaidItemTradingAllowed`) before showing such features; `AllowedExternalLinkReferences` is legacy and always empty.
- `IsPaidItemTradingAllowed == false` → block trading of paid items for that player. Gate gifting/trading value with `MarketplaceService:GetUsersPriceLevelsAsync` (regional prices are 30–100% of the default).
- **Ad rewards are 13+ only** (Ad Integrations guide, Dec 2026). Something is an *ad reward* when all four are yes: (1) it is an ad, (2) the player gets it for interacting (watching, clicking, a branded quest, visiting a branded area, following/sharing outside Roblox), (3) it is free or discounted, (4) it has value the player keeps after the campaign (currency, products, boosts, limited items, maps, UGC, coupons). Register the reward in its **own campaign** with **"Rewarded campaign 13+"** in the name and the rewards box checked before it starts, check eligibility with the Ads Integrations API **when the player interacts**, and give it only to that player. Under-13 players get the all-ages version: purchasable branded items, campaign-only quests, boosts that end with the campaign, leaderboard ranks without prizes.
- **Pre-roll video ads** (rolling out from 2026-12-15 to a small share of mobile players in free-to-play games; no opt-out; Paid Access games excluded; creators get 70% of ad revenue as Earned Robux). They play while the game loads, so `PlayerAdded` fires long before the player can play: gate rounds, timers and tutorials on `Player.Presence` (`templates/server/PresenceGate.luau`, lint CL120/CL121) and test with Player Emulator → **Show Preroll Ad**. Roblox says games that need changes start showing pre-rolls from 2027-02-15.
- **Rewarded Video HUD template** (beta): Roblox ships a drag-in `Single_Ad_Reward` ScreenGui (set `DevProductId` and `PlacementId`). It still grants a developer product, so the receipt rules above apply; restyle it to the game's Theme instead of shipping the stock look.
- Don't link off-platform except to allowed references.
- No fake ad billboards impersonating brands.

## 7. Dark patterns — refuse to build, offer a fair alternative

| Request | Why not | Alternative |
|---|---|---|
| Fake countdown "offer ends in 00:59" that resets | Deceptive | Real limited-time offers with server-time end dates |
| Purchase prompt on join / on death without intent | Pressure, policy risk | Shop button highlight, end-of-round summary with optional offer |
| "FREE" button that opens a Robux prompt | Deceptive | Clear price on every purchase button |
| Hiding the close button / tiny X | Coercive | Equal-weight close/"Not now" |
| Pay-to-skip a wait you made punitive | Exploitative | Reasonable base timers; skips as convenience |
| Unclear real-money value via confusing currency ratios | Obfuscation | Round, consistent bundles; show Robux price |
| Targeting kids with guilt copy ("Your pet is sad, buy food!") | Manipulative | Positive, optional framing |
| Pay-to-win in competitive PvP | Hurts retention | Cosmetics, convenience, side-grades |
| Unfiltered trade chat or off-platform trading | Policy | Server-side trades, filtered text |

## 8. Pricing guidance (starting points; tune with analytics)

- Game passes: 2× currency ~ 199–499 R$, VIP ~ 149–399 R$, small perks 25–99 R$.
- Developer products: currency ladder with bonus on bigger packs (e.g. 49 / 99 / 249 / 499 / 999 R$, bonus +0% / +5% / +10% / +15% / +25%).
- Starter pack (one-time via data flag): high value, 49–99 R$.
- Revive/continue: 15–49 R$, with free alternatives (watch-a-moment, spend soft currency).
- Use Creator Dashboard analytics + price testing tools where available.

## 9. Testing purchases

- In Studio, purchases are simulated (no Robux spent); `ProcessReceipt` still fires — test idempotency by returning `NotProcessedYet` and rejoining.
- Test with the player leaving mid-purchase, data failing to load, and repeat purchases.
- Log purchases (PurchaseId, ProductId, time) server-side to a separate DataStore if you need an audit trail.
