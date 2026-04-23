# v1.6 Prompt — 14-Hour Production Diagnostic

**Window analyzed:** 2026-04-22 12:02 UTC → 2026-04-23 02:00 UTC (~14 hours)
**Signals sent to Telegram:** 1 (FLORK, −4.6%)
**Top performers missed:** 13 of the trending top-16

---

## TL;DR (read this first)

The new v1.6 prompt is **deployed and parsing correctly**, but it produced **zero successful BUY signals in 14 hours**. Three independent problems combined to starve the pipeline:

1. **Score anchoring** — the model is returning the same narrow scores (quality 60–73, timing 50, conviction 50) for almost every token. Nothing ever clears the BUY threshold.
2. **Validators killing the few BUYs that did try** — both v1.6 BUYs the model attempted got demoted by `REASONING_NOT_SPECIFIC`. That validator is too strict.
3. **Two real bugs in the pipeline** — one in the security gate (pre-existing) silently rejecting candidates, and one in my own TA7 exit-write code that broke the entire feedback loop. **The TA7 bug is now fixed.**

The single signal we did send (FLORK) **did not come from v1.6 at all** — it came from the legacy SUPER_AI pipeline (Double Bottom 61% conf → 75% AI confidence → SNIPER signal). v1.6 has not produced a single Telegram signal yet.

---

## 1. What the logs actually show

### Decision distribution (~250 AI calls in 14h)

| Outcome | Count | % |
|---|---|---|
| WAIT | ~245 | ~98% |
| SKIP (entry-validation block) | 1 | <1% |
| BUY → demoted by v1.6 validators | 2 | <1% |
| BUY actually sent | **0** (from v1.6); 1 from legacy SUPER_AI | — |

### The two v1.6 BUYs that got killed

Both demoted by `REASONING_NOT_SPECIFIC`:

```
12:09 UTC  BRETT     Q=72 T=77 conf=80   setup=CONTINUATION         phase=POST_BOND_MATURE  conf=[C1,C5]
16:22 UTC  (token)   Q=78 T=67 conf=80   setup=MOMENTUM_INITIATION  phase=POST_BOND_MATURE  conf=[C1,C3]
```

**Observation:** Both had high quality (72, 78) AND high conviction (80). The model identified real setups with named confluence codes and price levels — and we still rejected them. The `REASONING_NOT_SPECIFIC` validator (which requires structural language + explicit price levels in the reasoning text) is too strict for the model's actual writing style.

### Score anchoring is severe

Sample of the same handful of tokens scanned over and over:

| Token | Scans | Quality range | Timing |
|---|---|---|---|
| BOY | 15+ | 55–68 | 20–50 |
| FROGDOG | 10+ | 63–72 | 50–66 |
| CHAD | 7 | 55–68 | 45–55 |
| boobcoin | 4 | 62–74 | 50–55 |
| EVELYN | 6 | 30–55 | 20 |

Every B-grade token clusters at quality=62–68 / timing=50 / conviction=50. The "ANCHORED_SCORE_DETECTED" warning fired on roughly **80% of all calls** — your existing anti-anchoring jitter is firing constantly because the underlying scores are suspiciously uniform.

---

## 2. Why we missed the top performers

The trending list you sent had 16 tokens. Here's where each one ended up in our pipeline:

| Token | 6h % | Saw it? | What happened |
|---|---|---|---|
| uncraft | +64% | not in AI logs | likely never reached AI (security gate or watchlist filter) |
| FROGDOG | +173% | YES, 10+ scans | **stuck at quality 63–72, timing 50** — never crossed BUY threshold |
| LARP | +667% | not in AI logs | never reached AI |
| NOOB | −27% (6h) / +296% (24h) | not in AI logs | never reached AI |
| AlienPippin | −56% (6h) / +139% (24h) | not in AI logs | never reached AI |
| MHSA | −9% (6h) / +239% (24h) | not in AI logs | never reached AI |
| ALIEN | −18% (6h) / +210% (24h) | not in AI logs | never reached AI |
| BOY | +50% | YES, 15+ scans | **stuck at quality 55–68, timing 20–50** — model never warmed up to it |
| boobcoin | +393% | YES, 4 scans | **stuck at quality 62–74, timing 50–55** — never hit BUY |
| CHAD | +70% | YES, 7 scans | **stuck at quality 55–68, timing 45–55** |
| ELIEN | +12,458% | not in AI logs | never reached AI (missed entirely) |
| SAM | +1,320% | not in AI logs | never reached AI |
| **FLORK** | +460% | YES — **the one signal** | sent at MC=$186K via legacy SUPER_AI path; exited −4.6% (50K below entry) |

**Two distinct failure modes:**

**A) Tokens the AI never saw** (uncraft, LARP, NOOB, AlienPippin, MHSA, ALIEN, ELIEN, SAM): These were filtered out **before** the AI agent ever ran. The likely culprit is the recurring `_is_young_token is not defined` error in `pumpfun_security_gate.py` — see Bug #2 below. Every time that fires, security verification fails and the token is dropped from the pipeline. This happened ~20 times in our 14-hour window.

**B) Tokens the AI saw but never sized up to BUY** (FROGDOG, BOY, boobcoin, CHAD): The model returned identical "safe middle B-grade" scores on every scan, regardless of how the chart was actually moving. It scanned FROGDOG 10+ times during a +173% run and never moved its score above 72. This is the prompt anchoring problem.

---

## 3. Bugs found

### Bug #1 — `token_data` UnboundLocalError in exit DB writes (MINE — NOW FIXED)

**File:** `unified_sender.py` line 1504 (was)
**Symptom:** Every SELL exit DB write failed with:
```
UnboundLocalError: cannot access local variable 'token_data' where it is not associated with a value
```

**Root cause:** Inside the nested function `_do_exit_write()`, line 1504 did `token_data = sanitize_dict_for_db(token_data)`. Python's scope rule: any assignment to a name anywhere in a function makes that name local for the entire function. So all the earlier reads of `token_data` (lines 1382, 1574, 1592, 1609…) tried to access an unbound local instead of the closure variable from the outer parameter, raising UnboundLocalError. This was a **latent pre-existing bug** that would have hit the very first SELL — FLORK was the first SELL since the buggy line was added, so it just took until now to surface.

**Impact:** **Catastrophic for our new feedback loop.** Every SELL exit since this line was added has failed to write `realized_r` and the v1.6 setup-tracking columns. The `/admin/setup_performance` page would never populate even if v1.6 BUYs started working, because the exits couldn't be recorded.

**Fix applied:** Renamed the post-sanitization variable to `token_data_clean` so the outer-scope `token_data` parameter remains visible via closure throughout the nested function. Restart confirms imports clean and admin route returns 200.

### Bug #2 — `_is_young_token is not defined` in security gate (PRE-EXISTING, NOT MINE)

**File:** `pumpfun_security_gate.py` (called from line 4183 `holder_result = await self.holders.check(...)`)
**Symptom:** ~20 tracebacks in 14h, all rejecting tokens with `name '_is_young_token' is not defined`.

**Root cause (best guess from the log lines):** Inside the holder-concentration check, something references `_is_young_token` as a bare name when it should be `self._is_young_token` or imported from another module. Each occurrence drops the candidate token from the entire pipeline.

**Impact:** Silent loss of signal candidates. Every time this fires, a token that might have been worth analyzing never even reaches the AI agent. Likely explains why most of the trending top-16 (LARP, NOOB, MHSA, ALIEN, ELIEN, SAM, AlienPippin, uncraft) never appear in the AI decision logs.

**Status:** Not fixed in this report (separate issue from v1.6 work). Recommended as next priority — this is probably contributing more lost signal than the v1.6 prompt issues themselves.

---

## 4. Is the v1.6 system "working as intended"?

**Yes, mechanically.** Everything is wired up:
- Prompt v1.6 is deployed (verified: validators see new fields like `setup_type=CONTINUATION`, `phase=POST_BOND_MATURE`, `confluence=['C1','C5']`, `entry_price`, `stop_price`).
- All 8 v1.6 validators are firing — `REASONING_NOT_SPECIFIC` blocked 2/2 v1.6 BUYs.
- WAIT→BUY override is gone (no log lines for it).
- Lifecycle data inputs are flowing.
- Per-setup tracking schema is live (admin route returns 200).

**No, productively.** The prompt is too conservative + the validators are too strict. Combined with the silent security-gate bug filtering candidates upstream, the system produced zero v1.6 BUYs in 14h while a B-grade screener of the same tokens would've caught at least 4 winners (FROGDOG, boobcoin, CHAD, BOY).

---

## 5. About the FLORK signal itself

Looking at the signal text you forwarded:

> 🧠 AI: Double Bottom confirmed (61% conf) — Multi-factor AI consensus approved: 4h token with confirmed bullish structure at optimal entry point.
> 🔥 Score: 94/100 (STRONG_BUY) | Entry: Support bounce

This is **legacy SUPER_AI output**, not v1.6. The log line that fired it:
```
20:28:49 SUPER AI DECISION: Flork → BUY (75.0%)
20:28:57 [UnifiedSender] Enhanced buy signal sent: Flork (SNIPER, Score: 7, AI: 75.0%, Category: SNIPER)
```

`SUPER AI DECISION` is the older path that bypasses the v1.6 ai_decision_agent. So even if v1.6 had said "WAIT" on FLORK (which it actually did at 20:09 and 20:13 with quality 67/68 and timing 50), the legacy SUPER_AI path overrode it. The v1.6 prompt did NOT make this call.

The bubblemap concentration you flagged is real — but as you noted, that's a separate concern from this diagnostic, and your prior session shelved Track B because the bubblemaps V1 API was sunset, so we're flying blind on that check anyway.

---

## 6. Recommended next steps (ranked)

1. **Fix the `_is_young_token` security gate bug.** Probably the highest-leverage single fix — it's silently filtering most of the candidates the AI never gets to see. ~20 known token rejections in 14h, and likely more we don't see because the error swallows them quietly.

2. **Loosen `REASONING_NOT_SPECIFIC`** or make it a soft warning instead of a hard demote. We had 2 well-formed v1.6 BUYs (Q=72 + conf=80, Q=78 + conf=80) with named setups, named confluence codes, and explicit entry/stop prices, and we threw them both away because the prose didn't contain certain phrases. That's exactly the over-strict failure mode v1.6 was designed to avoid in the OPPOSITE direction.

3. **Investigate the score anchoring.** When the same token gets quality=65 / timing=50 across 10+ scans during a +173% move, the prompt isn't using current chart data effectively. Worth comparing what data is actually being sent in `lifecycle_block` vs what the chart shows during those scans. This may indicate the prompt needs more recent-momentum framing.

4. **Now that Bug #1 is fixed, watch `/admin/setup_performance`.** The TA7 feedback loop will start collecting data on the next exit. Wait until ~20 exits have logged before drawing conclusions.

5. **Don't deploy any new prompt tweaks for at least 24h after fix #1 lands** — we need clean data on whether the security gate fix alone changes signal volume before we tune the prompt.

---

## 7. Files touched in this diagnostic

- `unified_sender.py` — Bug #1 fix (rename `token_data` reassignment to `token_data_clean` at line 1514).
- `V16_14HOUR_DIAGNOSTIC_REPORT.md` — this file.

No prompt or validator changes were made. No models touched. Schema unchanged.
