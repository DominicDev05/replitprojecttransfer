# Email: System Analysis & Proposed Solutions

**To:** Expert Advisor  
**From:** Development Team  
**Date:** April 11, 2026  
**Subject:** Two Critical Issues — AI Scoring Bug + Take Profit Strategy Gap — Analysis & Proposed Solutions  

---

## Summary

After deploying the hybrid cluster detection fix (security gate now passes tokens), the bot has produced its first batch of real signals. We analyzed 8 trades and found **two major problems** that need your evaluation:

1. **The AI agent is outputting identical scores for every token** (Quality=72, Timing=65) — it's copying the example values from the prompt instead of analyzing each token independently.

2. **The TP strategy bleeds profits on tokens that pump 10-40%** — the current TP ladder is designed for 60%+ runners but most Pump.fun tokens only give 15-40% moves before reversing.

Additionally, two of the trades (Kai Ken, Happy Horse) appear to be cluster-based rug pulls that the security gate allowed through — so the new hybrid thresholds may need minor tuning.

---

## PROBLEM 1: AI Agent Outputting Identical Scores

### Current Behavior (confirmed from 8 signals)

Every single signal shows:
```
Quality: 72/100 (B) | Timing: 65/100 (B)
Size: HALF | R/R: favorable
```

And nearly identical reasoning text:
> "The token shows strong liquidity and social engagement, with a favorable risk/reward setup for entry now."

### Root Cause

The system prompt in `ai_prompt_templates.py` includes an example JSON output with hardcoded values:
```json
{
  "token_quality": { "score": 72, "grade": "B", ... },
  "entry_timing": { "score": 65, "grade": "B", ... },
  "decision": "BUY",
  "confidence": 70,
  "position_size": "HALF"
}
```

GPT-4o-mini is **anchoring** on the example values. This is a well-known LLM behavior — when you show a concrete example in the prompt, smaller models (especially 4o-mini) tend to reproduce those exact values rather than deriving their own. The model sees "72" and "65" as the "expected" output and adjusts minimally, if at all.

### Impact

- **No differentiation between tokens.** A strong breakout at support (Tortellini) gets the same score as a random mid-chart entry with no pattern (CLOD). The AI is not actually analyzing — it's rubber-stamping.
- **Position sizing is broken.** FULL/HALF/QUARTER sizing depends on score ranges, but every token gets HALF because the scores always land in the same range.
- **The entire AI investment (~$27/month in API costs) delivers zero value** if every evaluation returns the same answer.

### Proposed Solution: Remove Example Anchoring

**Option A — Replace numeric example with descriptive placeholders:**
```json
{
  "token_quality": { "score": "<YOUR_SCORE_0_TO_100>", "grade": "<A/B/C/D>", ... },
  "entry_timing": { "score": "<YOUR_SCORE_0_TO_100>", ... }
}
```
This breaks the anchoring pattern while keeping the structure clear. GPT-4o-mini is good at following JSON schemas even without concrete examples.

**Option B — Use multiple diverse examples (few-shot):**
Provide 3 examples with very different scores (e.g., BUY at 85/78, WAIT at 62/42, SKIP at 38/25) so the model understands the full scoring range. This is more token-expensive but produces better calibration.

**Option C — Add explicit anti-anchoring instruction:**
Add to the system prompt: "Do NOT use the example values (72, 65, 70) as defaults. Derive your scores independently from the data. Scores of exactly 72, 65, or 70 will be flagged as invalid."

**My recommendation:** Combine A + C. Replace the example with placeholders AND add the anti-anchoring instruction. This is the lowest-risk fix with the highest expected impact. Option B can be added later for further calibration.

**Expected impact:** HIGH. This should produce genuinely varied scores, which means:
- Some tokens score 80+ (strong entries, FULL position)
- Some tokens score 45-54 (marginal, get SKIPped)
- Position sizing becomes meaningful
- The 10-signal-per-day target becomes quality-filtered instead of "first 10 that pass security"

**Realistic assessment:** This fix alone won't make the AI a great analyst overnight, but it unlocks the ability for the scores to MEAN something. Without this fix, every other optimization (mode selection, TP strategy, etc.) is built on top of meaningless data.

---

## PROBLEM 2: Take Profit Strategy Bleeds Profits on 10-40% Pumps

### Current TP Architecture

The system has three modes, assigned at entry based on token health signals:

| Mode | TP1 | TP2 | TP3 | TP4 | TP5 (Full Exit) |
|------|-----|-----|-----|-----|-----------------|
| A (Weak) | +25% | +40% | +65% | +90% | +130% |
| B (Standard) | +30% | +55% | +85% | +130% | +180% |
| C (Runners) | +40% | +80% | +130% | +200% | +300% |

There's also a **Universal +20% TP** that sells 30% of any position at +20% ROI regardless of mode.

### The Problem (from real trades)

**Pattern we're seeing:** Token pumps 20-40%, bot takes the +20% universal TP (sells 30%), then the token reverses. The remaining 70% of the position rides all the way down through the stop-loss, resulting in a net loss despite the partial TP.

**Concrete examples:**

| Token | Peak ROI | TPs Hit | Final ROI | Net Result |
|-------|----------|---------|-----------|------------|
| Tortellini | +109% | 4/5 | +78% | WIN (great) |
| Kai Ken | +20% | 1/5 | +10.6% | Small win (rug) |
| HOPPY | ~+5% | 0/5 | -3.4% | Loss |
| CLOD | ~0% | 0/5 | -36.7% | Big loss |
| MMIWG2S | +21% | 1/5 | -5.2% | Slight loss |
| Happy Horse | ~0% | 0/5 | -31.9% | Big loss (rug) |
| Low-Key | +31% | 1/5 | -23.7% | Loss |
| IRyS | ~+5% | 0/5 | -24.5% | Loss |

**The math problem:** Tortellini was excellent (+78% final). But 5 out of 8 trades were losses. The TP ladder only works when tokens pump 60%+. Most Pump.fun tokens pump 15-40% and reverse. The current system captures the small +20% TP on 30% of the position, then gives back more on the remaining 70%.

### What's Happening Structurally

The mode assignment (`_classify_stop_mode`) is **reactive, not predictive**. It classifies based on what happens AFTER entry (TP taken → MODE_C, weakness signals → MODE_A). But by the time MODE classification happens, the damage is already done — you're either already in profit or already losing.

The user's idea is to choose the TP mode BEFORE entry, based on what the AI thinks the token will do. This is a fundamentally different approach and I think it's correct.

### Proposed Solution: AI-Selected TP Modes at Entry

**Core concept:** At entry time, the AI agent classifies the token's expected behavior into one of several TP profiles. The exit system then uses that profile from the start, rather than waiting for reactive signals.

**Proposed TP Profiles:**

**SCALP Mode** (for quick 10-30% pumps)
- Entry signal: consolidation breakout, low momentum, choppy higher timeframes
- TP ladder: +10% sell 25%, +20% sell 35%, +30% sell 100%
- Stop: -12% hard stop
- Goal: Get in, take profit fast, get out. No "let it run" philosophy.
- Expected outcome: Many small wins (10-30%), very few large losses

**SWING Mode** (for standard 20-60% moves)
- Entry signal: healthy trend, building volume, clear support structure
- TP ladder: +20% sell 30%, +40% sell 25%, +60% sell 100%
- Stop: -18% hard stop, trails -15% from peak after TP1
- Goal: Capture the meat of the move. Exit at first sign of exhaustion.
- Expected outcome: Medium wins (20-60%), moderate losses capped at -18%

**RUNNER Mode** (for tokens with breakout potential 60%+)
- Entry signal: massive volume, strong trend alignment across all timeframes, high holder growth
- TP ladder: +30% sell 20%, +60% sell 15%, +100% sell 15%, +150% sell 15%, +200%+ sell 100%
- Stop: -15% initially, moves to breakeven after TP1, trails -10% from peak after TP2
- Goal: Let winners run. Only assigned to the strongest setups.
- Expected outcome: Occasional big wins (100%+), moderate losses on failed breakouts

**How the AI chooses:**
Add a new field to the AI output schema: `"tp_mode": "SCALP" | "SWING" | "RUNNER"` with explicit selection criteria in the prompt:
- SCALP: choppy/bearish higher TFs, low volume trend, resistance nearby, low social
- SWING: mixed TFs, moderate momentum, clear support/resistance range
- RUNNER: all TFs bullish or neutral, strong volume, high social, holder growth

**Expected impact:** MEDIUM-HIGH, but ONLY if Problem 1 (score anchoring) is fixed first. Without varied AI scores, the mode selection will also be generic.

**Realistic assessment:** This is the right direction, but it requires careful calibration. The risk is that the AI might anchor on one mode (e.g., always pick SWING). To prevent this:
1. Fix the score anchoring first (Problem 1)
2. Provide distinct examples for each mode in the prompt
3. Track mode distribution in the hourly report — if >80% of signals get the same mode, the prompt needs adjustment
4. Start with just 2 modes (SCALP + SWING) to keep it simple, add RUNNER later once we have data

---

## PROBLEM 3: Security — Cluster Rugs Still Passing (Minor)

### Evidence from trades

**Kai Ken ($KAI):** The chart shows a clear pump-and-dump pattern. Price went from ~$60K to ~$220K and crashed to ~$2K. Only 252 holders, 17 makers — classic cluster manipulation. The bot bought near the top, took one +20% TP, and then the token rugged to near-zero.

**Happy Horse ($HappyHorse):** Even more extreme. Only 82 holders, 19 makers. Price pumped from $0 to $600K and crashed immediately. The bot bought at $260K and lost 32% within minutes. This is a textbook coordinated pump where insiders dump on new buyers.

### Current State of Security

The hybrid cluster detection was deployed just before these trades. The system now:
- Hard blocks: single cluster ≥70%, or 8+ wallets selling
- Penalties everything else: scaled 5-45%
- Passes structured cluster data to AI

### What Likely Happened

These tokens probably had clusters of 4-6 wallets holding 40-60% of supply — above the old blocking thresholds but below the new 70% hard block. They received a confidence penalty (20-30%) which reduced the AI confidence score, but since the AI outputs identical 72/65 scores regardless (Problem 1), the penalty was applied to an inflated baseline and the token still passed.

### Proposed Solutions

**Option A — Add a sell-activity check for medium clusters:**
Currently the system only checks for sells when cluster ≥70% or 8+ wallets. Add sell-checking for ANY cluster ≥40%. If a 4-wallet cluster holding 45% is already selling → hard block. This catches the Kai Ken pattern specifically.

**Option B — Lower the 8-wallet selling threshold:**
Change from "8+ wallets + selling → block" to "5+ wallets with ≥40% + selling → block." This catches smaller coordinated groups that are actively dumping.

**Option C — Maker/holder ratio check:**
Both rugged tokens had extremely low maker counts (17-19) relative to holders (82-252). A ratio check like "makers < 25 AND sellers > buyers" could flag active manipulation.

**My recommendation:** Option A (sell-check for ≥40% clusters) is the most targeted fix. Option C (maker ratio) is interesting but needs more data. Option B risks over-blocking again.

**Expected impact:** LOW-MEDIUM. These are real rugs that should be blocked, but they represent 2 out of 8 trades. Fixing Problems 1 and 2 has higher ROI because it affects ALL trades.

**Realistic assessment:** We can never catch 100% of cluster rugs without also blocking legitimate tokens. The hybrid approach is correct — the issue is that Problem 1 makes the AI unable to properly weigh the cluster risk data it receives. Once the AI produces real scores, it will naturally penalize tokens with medium cluster profiles, reducing the need for harder rule-based blocks.

---

## Recommended Priority Order

1. **Fix AI score anchoring (Problem 1)** — 30 minutes of work, highest impact. Unlocks everything else.

2. **Add AI-selected TP modes (Problem 2)** — 2-3 hours of work. Start with SCALP + SWING only. This is the biggest impact on P&L because it addresses the core pattern of "small win erased by big loss."

3. **Tighten cluster sell-checking (Problem 3)** — 30 minutes of work. Add sell-activity checking for clusters ≥40%. Low risk of over-blocking.

4. **After 24-48 hours of data:** Review the hourly reports to see if the AI is producing varied scores, if mode distribution is balanced, and if the cluster tuning catches rugs without over-blocking.

---

## Questions for Expert Review

1. Do you agree with the SCALP/SWING/RUNNER mode concept? Would you adjust the TP levels or stop-loss thresholds?

2. For the AI score anchoring — do you prefer placeholder examples (Option A), few-shot examples (Option B), or anti-anchoring instructions (Option C)? Or a combination?

3. On cluster security — is the "sell-check at 40%" threshold reasonable, or should it be lower/higher?

4. The user mentioned the bot "doesn't know how to trade swings." Would you recommend any changes to how the exit system handles quick reversal patterns (pump 30%, retrace 20%, pump again)?

5. Any concerns about letting the AI select TP modes? The risk is mode anchoring (always picking the same mode). How would you calibrate this?

---

*End of analysis. Awaiting your evaluation and recommendations.*
