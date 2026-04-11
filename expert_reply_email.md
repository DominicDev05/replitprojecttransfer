# Reply Email: Concerns About Leaving Profits on the Table

**To:** Expert Advisor  
**From:** Development Team  
**Date:** April 11, 2026  
**Subject:** RE: Two Critical Issues — Great feedback, but worried about capping upside  

---

## Thank You

Your feedback is excellent — especially the distribution pressure idea for AI scores and the backend guard rejecting 72/65/70. Those are battle-tested solutions and we'll implement them exactly as described.

However, we have one significant concern we need your input on before implementing the TP changes.

---

## Our Core Worry: The Power Law Problem

Memecoin trading follows a **power law distribution**. Most of the total profit comes from a small number of massive winners. Here's what our actual data shows:

**From our 8 trades:**

| Token | Peak ROI | Final ROI | TP Mode (proposed) |
|-------|----------|-----------|-------------------|
| Tortellini | +109% | +78% | Would be SWING → exit at +45% |
| Kai Ken | +20% | +10.6% | SCALP → exit at +20% ✅ |
| HOPPY | +5% | -3.4% | SCALP → still a loss |
| CLOD | 0% | -36.7% | SCALP → still a loss |
| MMIWG2S | +21% | -5.2% | SCALP → exit at +20% ✅ |
| Happy Horse | 0% | -31.9% | SCALP → still a loss |
| Low-Key | +31% | -23.7% | SCALP → exit at +30% ✅ |
| IRyS | +5% | -24.5% | SCALP → still a loss |

**The concern:** Under your proposed SCALP mode (full exit at +30%), Tortellini would have been sold for +30% instead of the +78% we actually captured. That one trade's extra +48% is what saved the entire batch from being a net loss.

If we look at the math:
- **Current system total:** Tortellini (+78%) carried everything. Without it, we're deep negative.
- **With aggressive SCALP on everything:** We'd capture +30% on Tortellini, +20% on Kai Ken, +20% on MMIWG2S, +30% on Low-Key — that's +100% across 4 trades. But losses on the other 4 total roughly -96%. Barely breakeven.
- **The real scenario:** Tortellini was the kind of token that pumps 100%+. If the AI correctly identified it as a RUNNER or SWING (not a SCALP), we'd keep most of that profit AND still exit the weak ones early.

**The fundamental question:** Is the AI good enough to correctly classify which tokens will be SCALP vs SWING vs RUNNER? Because if it gets this wrong:
- Classifying a runner as SCALP → leaves 70%+ profit on the table
- Classifying a scalp as RUNNER → holds a dying token waiting for a pump that never comes

Both errors are expensive. And given that we JUST discovered the AI was outputting identical scores for every token, we're not confident it can make this distinction reliably from day one.

---

## What We Think the Right Approach Is

We agree with your TP modes concept 100%. But we want to **phase it in carefully** to avoid the scenario where we fix the loss problem but create a "missed profits" problem.

### Phase 1: Fix What's Broken (Week 1)

1. **AI score anchoring fix** — your A + C + distribution + backend guard. No debate, this is critical.
2. **Keep the current TP ladder** but add your **Momentum Decay Exit** — this is brilliant and low-risk. If volume drops 30%+ and price stalls after a pump, force exit 50%. This catches the exact pattern that killed Low-Key and IRyS without capping upside on real runners.
3. **Cluster sell-check at 40%** with your refinement (require 2+ wallets selling in short window).

### Phase 2: Introduce TP Modes Gradually (Week 2, after data)

Once the AI is producing varied scores (confirmed by 24-48 hours of data), THEN introduce TP modes. But with one critical modification:

**Don't use SCALP as a full exit at +30%.** Instead:

**SCALP (conservative):**
- +10% → sell 30%
- +20% → sell 40%
- +30% → sell 20% (NOT full exit)
- Trailing stop at -10% from peak on remaining 10%

This way, if a "SCALP" token actually runs to +80%, we still have 10% of the position riding it. That 10% moon bag won't make us rich, but it prevents the psychological pain of watching a token you fully exited go 5x.

**SWING stays as you proposed** — it's well-balanced.

**RUNNER stays as you proposed** — with your breakeven-after-TP1 and trailing-after-TP2 additions.

### Phase 3: Calibrate Based on Results (Week 3+)

Track the "missed profit" metric:
- For every trade, calculate: what would final ROI have been if we held vs what we actually captured
- If we're consistently leaving >50% of potential profit on the table → loosen TPs
- If we're consistently giving back >50% of peak profit → tighten TPs

This data-driven approach avoids guessing about the right thresholds.

---

## Specific Questions on Your Proposals

### 1. Momentum Decay Exit — Love It, But Need Details

You said:
> If volume drops 30%+ AND price stalls after pump → FORCE EXIT 50%

Questions:
- **What timeframe for the 30% volume drop?** Compared to what baseline — the 5-minute average during the pump? The 15-minute average? The volume at entry?
- **What counts as "price stalls"?** Is it a percentage range (e.g., price moves <2% in 10 minutes)? Or a candle pattern (3+ flat candles)?
- **Force exit 50% of what?** 50% of the current remaining position? Or 50% of the original position?
- **Should this trigger be different per TP mode?** For SCALP tokens, maybe exit 70% on momentum decay. For RUNNER tokens, maybe only exit 30% (give it more room to consolidate).

This is the feature we're most excited about because it addresses the exact failure pattern without capping upside. We want to get the implementation right.

### 2. Re-Entry Logic — Good Idea, But Timing Concerns

You suggested allowing re-entry if a token reclaims support with volume. We already have a re-entry cooldown system in place. Questions:
- **What's the minimum cooldown?** Currently we block re-entry for a set period. Should we shorten it for tokens that reclaim support?
- **Position size on re-entry?** You said "smaller size" — what percentage of the original? 50%? 25%?
- **How do we avoid catching falling knives?** A dead cat bounce looks a lot like a support reclaim with volume. What distinguishes them?

### 3. Mode Distribution Enforcement

You suggested:
> SCALP 40-60%, SWING 30-50%, RUNNER <20%

**Concern:** Shouldn't mode distribution be driven by MARKET CONDITIONS, not enforced ratios? In a hot market, maybe 40% of tokens genuinely deserve RUNNER mode. In a cold market, maybe 80% should be SCALP. Forcing artificial distribution means the AI is sometimes labeling tokens incorrectly just to meet a quota.

**Counter-proposal:** Instead of distribution enforcement, use **mode-specific minimum score thresholds:**
- SCALP: any token with Quality ≥ 55 qualifies
- SWING: requires Quality ≥ 65 AND multi-timeframe alignment
- RUNNER: requires Quality ≥ 80 AND volume trend bullish AND social engagement high

This naturally produces the distribution you described (most tokens can't hit 80+ quality) without forcing the AI to mislabel.

### 4. Top Holder Dominance Check

You suggested:
> Top 3 wallets > 30% → heavy penalty or block

We already have holder concentration checks with age-aware thresholds:
- Standard: top3 > 45% → BLOCK
- Young tokens (<2h): top3 > 60% → BLOCK (relaxed because early tokens are naturally concentrated)

Your proposed 30% threshold is significantly stricter than our current 45%. This would block a LOT of early-stage Pump.fun tokens where the creator and first 2 buyers naturally hold 30%+. 

**Question:** Do you mean 30% as an additional PENALTY threshold (not a block)? Or do you genuinely think we should block at top3 > 30%? If so, should this apply equally to young tokens?

---

## Summary of What We Plan to Implement

**Immediate (this week):**
1. AI score anchoring fix (A + C + distribution pressure + backend 72/65/70 guard)
2. Momentum Decay Exit (pending your answers on timeframe/thresholds)
3. Cluster sell-check at 40% with 2+ wallets selling requirement

**After 24-48 hours of data:**
4. TP modes (SCALP with 10% moon bag, SWING, RUNNER)
5. Mode selection via AI with score-based thresholds (not distribution quotas)
6. Mode distribution monitoring in hourly report

**After 1 week of data:**
7. Re-entry logic (if the data supports it)
8. Calibrate all thresholds based on "missed profit" vs "given-back profit" metrics

---

## The Bottom Line

We're 100% aligned on the direction. The concern is purely about **implementation order and aggression level**. We don't want to fix the "holding losers too long" problem by creating a "selling winners too early" problem. The Momentum Decay Exit is the cleanest solution because it targets the exact failure pattern (volume dies + price stalls) without arbitrarily capping upside on tokens that are still running strong.

Looking forward to your thoughts on the questions above — especially the Momentum Decay Exit details and the mode distribution approach.

---

*Awaiting your response.*
