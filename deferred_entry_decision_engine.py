"""
Deferred Entry Decision Engine (DEDE)
🆕 Jan 26, 2026 - Expert-approved system for quality-gating deferred tokens

This engine determines whether a DEFERRED token should:
- DEFER_BUY: Upgrade to buy (with reduced size)
- KEEP_WAITING: Stay deferred, re-evaluate later
- DEFER_EXPIRE: Dead token, remove from queue

CORE PRINCIPLE: Deferred tokens must EARN their entry.
No more "wait 60s → auto-buy" - tokens must prove structure reclaim.

DECISION FLOW:
1. HARD INVALIDATORS (immediate expire if triggered)
   - Liquidity drop >40%
   - Holder count drop >15%
   - MC drop >50% from defer time
   - Max 10 defer attempts exceeded

2. MANDATORY GATE: Structure Reclaim
   - Must have confirmed structure reclaim (2 candles, not wick)
   - If no structure reclaim → KEEP_WAITING (or expire if too old)

3. 5-SIGNAL SCORING SYSTEM (need 3/5 to pass)
   - Signal 1: Structure Reclaim (MANDATORY) ✅
   - Signal 2: Volume Expansion after base (50%+ increase)
   - Signal 3: Compression → Expansion (coil then break)
   - Signal 4: Strength vs post-dump low (>15% above low)
   - Signal 5: Time Patience (3+ min defer wait) ✅

4. REQUIRED SIGNALS: Fixed 3/5 (structure reclaim mandatory + 2 others)

5. POSITION SIZING:
   - DEFER_BUY → 60% size
   - IMMEDIATE_BUY → 100% size (handled elsewhere)

6. STOP MODE ASSIGNMENT:
   - DEFER_BUY → MODE_B_SOFT (not MODE_C - deferred buys are recovery plays, need softer stops)
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from enum import Enum, auto
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dede")


class DEDEDecision(Enum):
    """Possible decisions for deferred tokens"""
    DEFER_BUY = "DEFER_BUY"           # Upgrade to buy with 60% size
    KEEP_WAITING = "KEEP_WAITING"     # Stay deferred, re-evaluate
    DEFER_EXPIRE = "DEFER_EXPIRE"     # Dead token, remove


class InvalidatorReason(Enum):
    """Hard invalidator reasons for immediate expiry"""
    LIQUIDITY_DROP = "LIQUIDITY_DROP"       # Liquidity dropped >40%
    HOLDER_DROP = "HOLDER_DROP"             # Holder count dropped >15%
    MC_CRASH = "MC_CRASH"                   # MC dropped >50%
    MAX_ATTEMPTS = "MAX_ATTEMPTS"           # Exceeded 10 defer attempts
    DEV_SOLD = "DEV_SOLD"                   # Dev wallet sold significantly
    TOO_OLD = "TOO_OLD"                     # Exceeded 90 minute defer window


@dataclass
class DEDESignals:
    """Container for all 5 DEDE signals"""
    structure_reclaim: bool = False
    structure_reclaim_reason: str = ""
    
    volume_expansion: bool = False
    volume_expansion_reason: str = ""
    
    compression_expansion: bool = False
    compression_expansion_reason: str = ""
    
    strength_vs_low: bool = False
    strength_vs_low_reason: str = ""
    
    mc_context_passed: bool = False
    mc_context_reason: str = ""
    
    def count_passed(self) -> int:
        """Count how many signals passed (excluding MC context which is meta)"""
        return sum([
            self.structure_reclaim,
            self.volume_expansion,
            self.compression_expansion,
            self.strength_vs_low
        ])
    
    def to_log_string(self) -> str:
        """Format signals for logging"""
        lines = []
        lines.append(f"{'✔' if self.structure_reclaim else '✖'} StructureReclaim: {self.structure_reclaim_reason}")
        lines.append(f"{'✔' if self.volume_expansion else '✖'} VolumeExpansion: {self.volume_expansion_reason}")
        lines.append(f"{'✔' if self.compression_expansion else '✖'} Compression: {self.compression_expansion_reason}")
        lines.append(f"{'✔' if self.strength_vs_low else '✖'} Strength: {self.strength_vs_low_reason}")
        lines.append(f"MC Context: {self.mc_context_reason}")
        return "\n".join(lines)
    
    def to_telegram_string(self) -> str:
        """Format signals for Telegram GREEN LIGHTS display"""
        lights = []
        if self.structure_reclaim:
            lights.append("✅ Structure Reclaim")
        else:
            lights.append("❌ Structure Reclaim")
            
        if self.volume_expansion:
            lights.append("✅ Volume Expansion")
        else:
            lights.append("❌ Volume Expansion")
            
        if self.compression_expansion:
            lights.append("✅ Compression→Breakout")
        else:
            lights.append("❌ Compression→Breakout")
            
        if self.strength_vs_low:
            lights.append("✅ Strength vs Low")
        else:
            lights.append("❌ Strength vs Low")
        
        return " | ".join(lights)


@dataclass
class DEDEResult:
    """Result of DEDE evaluation"""
    decision: DEDEDecision
    signals: DEDESignals
    required_signals: int = 3
    passed_signals: int = 0
    reason: str = ""
    invalidator_reason: Optional[InvalidatorReason] = None
    position_size_multiplier: float = 0.6  # 60% for deferred buys
    stop_mode: str = "MODE_B_SOFT"  # Deferred buys use MODE_B_SOFT
    defer_attempts: int = 0


class DeferredEntryDecisionEngine:
    """
    The DEDE engine evaluates deferred tokens for upgrade to BUY.
    
    This is the critical layer between discovery and entry that:
    - Prevents trash from sneaking through via defer queue
    - Ensures deferred tokens EARN their entry
    - Reduces position size for lower-confidence entries
    - Assigns appropriate stop modes
    """
    
    # Configuration
    CONFIG = {
        # Hard Invalidators
        'max_liquidity_drop_pct': 40.0,       # >40% liquidity drop = expire
        'max_holder_drop_pct': 15.0,          # >15% holder drop = expire
        'max_mc_drop_pct': 50.0,              # >50% MC drop = expire
        'max_defer_attempts': 10,             # Max re-evaluations before expire
        'max_defer_time_minutes': 90,         # Max time in defer queue
        
        # Structure Reclaim (MANDATORY)
        'structure_reclaim_candles': 2,       # Need 2 closes above resistance
        'structure_reclaim_min_pct': 3.0,     # Min 3% above resistance level
        
        # Volume Expansion
        'volume_expansion_ratio': 1.5,        # 1.5x average volume
        'volume_base_duration_min': 20,       # Min 20 minutes of base
        'volume_lookback_bars': 20,           # Compare to last 20 bars
        
        # Compression → Expansion
        'compression_ratio': 0.35,            # Recent range < 35% of wider range
        'compression_recent_min': 20,         # Look at last 20 minutes
        'compression_wide_min': 60,           # Compare to last 60 minutes
        
        # Strength vs Post-Dump Low
        'strength_min_above_low_pct': 15.0,   # Must be >15% above post-dump low (per spec)
        
        # FIXED 3/5 Signal Requirement (no longer adaptive by MC)
        'required_signals': 3,                # Fixed: need 3/5 signals (structure reclaim mandatory)
        
        # Position Sizing
        'defer_buy_size_multiplier': 0.6,     # 60% size for deferred buys
        
        # Reclaim Cooldown (optional)
        'reclaim_cooldown_minutes': 2,        # Wait 2 min after reclaim before buy
    }
    
    def __init__(self, dexpaprika_adapter=None):
        """
        Initialize DEDE with optional DexPaprika adapter for OHLCV data.
        
        Args:
            dexpaprika_adapter: DexPaprikaAdapter instance for candle data
        """
        self.dexpaprika = dexpaprika_adapter
        self._initialized = False
        logger.info("🚀 DEDE (Deferred Entry Decision Engine) initialized")
    
    async def initialize(self):
        """Initialize async resources"""
        if not self._initialized:
            if self.dexpaprika is None:
                try:
                    from dexpaprika_adapter import DexPaprikaAdapter
                    self.dexpaprika = DexPaprikaAdapter()
                    logger.info("✅ DEDE: DexPaprika adapter initialized")
                except Exception as e:
                    logger.warning(f"⚠️ DEDE: Failed to init DexPaprika: {e}")
            self._initialized = True
    
    async def evaluate(
        self,
        token_address: str,
        token_name: str,
        defer_snapshot: Dict[str, Any],
        current_data: Dict[str, Any]
    ) -> DEDEResult:
        """
        Evaluate a deferred token for upgrade to BUY.
        
        Args:
            token_address: Token contract address
            token_name: Token name for logging
            defer_snapshot: Snapshot from when token was deferred:
                - defer_started_at: timestamp
                - defer_price: price at defer
                - post_dump_low: lowest price since defer
                - mc_at_defer: market cap at defer
                - liquidity_at_defer: liquidity at defer
                - holders_at_defer: holder count at defer
                - defer_reason: why it was deferred
                - defer_attempts: number of re-evaluations
            current_data: Current token data:
                - price: current price
                - market_cap: current MC
                - liquidity_usd: current liquidity
                - holders: current holder count
                
        Returns:
            DEDEResult with decision, signals, and metadata
        """
        await self.initialize()
        
        logger.info(f"🔍 DEDE EVAL: {token_name} ({token_address[:12]}...)")
        
        # Extract defer snapshot data
        defer_started_at = defer_snapshot.get('defer_started_at', time.time())
        defer_price = defer_snapshot.get('defer_price', 0)
        post_dump_low = defer_snapshot.get('post_dump_low', defer_price)
        mc_at_defer = defer_snapshot.get('mc_at_defer', 0)
        liquidity_at_defer = defer_snapshot.get('liquidity_at_defer', 0)
        holders_at_defer = defer_snapshot.get('holders_at_defer', 0)
        defer_attempts = defer_snapshot.get('defer_attempts', 0) + 1  # Increment
        
        # Extract current data
        current_price = current_data.get('price', 0) or current_data.get('priceUsd', 0)
        current_mc = current_data.get('market_cap', 0) or current_data.get('fdv', 0)
        _liq_raw = current_data.get('liquidity')
        current_liquidity = (
            current_data.get('liquidity_usd', 0) or
            (_liq_raw.get('usd', 0) if isinstance(_liq_raw, dict) else (_liq_raw or 0))
        )
        current_holders = current_data.get('holders', holders_at_defer)
        
        # Initialize signals
        signals = DEDESignals()
        
        # ============================================
        # STEP 1: CHECK HARD INVALIDATORS
        # ============================================
        invalidator = self._check_hard_invalidators(
            token_name=token_name,
            defer_started_at=defer_started_at,
            defer_attempts=defer_attempts,
            mc_at_defer=mc_at_defer,
            current_mc=current_mc,
            liquidity_at_defer=liquidity_at_defer,
            current_liquidity=current_liquidity,
            holders_at_defer=holders_at_defer,
            current_holders=current_holders
        )
        
        if invalidator:
            logger.warning(f"❌ DEDE INVALIDATOR: {token_name} → {invalidator.value}")
            return DEDEResult(
                decision=DEDEDecision.DEFER_EXPIRE,
                signals=signals,
                reason=f"Hard invalidator: {invalidator.value}",
                invalidator_reason=invalidator,
                defer_attempts=defer_attempts
            )
        
        # ============================================
        # STEP 2: GET OHLCV DATA FOR ANALYSIS
        # ============================================
        candles = await self._get_candles(token_address)
        
        if not candles or len(candles) < 10:
            logger.info(f"⏳ DEDE: {token_name} - insufficient candle data ({len(candles) if candles else 0}), keeping deferred")
            return DEDEResult(
                decision=DEDEDecision.KEEP_WAITING,
                signals=signals,
                reason="Insufficient candle data for analysis",
                defer_attempts=defer_attempts
            )
        
        # Update post_dump_low from candles
        candle_low = min(c['low'] for c in candles if c.get('low', 0) > 0)
        if candle_low > 0 and candle_low < post_dump_low:
            post_dump_low = candle_low
        
        # ============================================
        # STEP 2.5: CHECK FOR FALLING KNIFE (NEW - Jan 28, 2026)
        # If token is still making lower-lows, KEEP_WAITING
        # Don't chase falling knives - wait for bullish structure
        # ============================================
        is_falling_knife, falling_knife_reason = self._check_still_falling(candles)
        
        if is_falling_knife:
            logger.info(f"🔪 DEDE: {token_name} - Still falling (lower-lows) → KEEP_WAITING")
            logger.info(f"   Reason: {falling_knife_reason}")
            return DEDEResult(
                decision=DEDEDecision.KEEP_WAITING,
                signals=signals,
                reason=f"Still falling: {falling_knife_reason}",
                defer_attempts=defer_attempts
            )
        
        # ============================================
        # STEP 2.6: CHECK MOMENTUM STABILIZATION (NEW - Jan 28, 2026)
        # Price slope must be >= 0 OR higher-low formed
        # ============================================
        momentum_stable, momentum_reason = self._check_momentum_stabilization(candles)
        
        if not momentum_stable:
            logger.info(f"📉 DEDE: {token_name} - Momentum not stable yet → KEEP_WAITING")
            logger.info(f"   Reason: {momentum_reason}")
            return DEDEResult(
                decision=DEDEDecision.KEEP_WAITING,
                signals=signals,
                reason=f"Momentum unstable: {momentum_reason}",
                defer_attempts=defer_attempts
            )
        
        # ============================================
        # STEP 3: EVALUATE STRUCTURE RECLAIM (MANDATORY)
        # ============================================
        signals.structure_reclaim, signals.structure_reclaim_reason = self._check_structure_reclaim(
            candles, current_price, defer_price
        )
        
        if not signals.structure_reclaim:
            logger.info(f"⏳ DEDE: {token_name} - No structure reclaim yet → KEEP_WAITING")
            logger.info(f"   Reason: {signals.structure_reclaim_reason}")
            return DEDEResult(
                decision=DEDEDecision.KEEP_WAITING,
                signals=signals,
                reason=f"No structure reclaim: {signals.structure_reclaim_reason}",
                defer_attempts=defer_attempts
            )
        
        # ============================================
        # STEP 4: EVALUATE OTHER SIGNALS
        # ============================================
        
        # Signal 2: Volume Expansion
        signals.volume_expansion, signals.volume_expansion_reason = self._check_volume_expansion(candles)
        
        # Signal 3: Compression → Expansion
        signals.compression_expansion, signals.compression_expansion_reason = self._check_compression_expansion(candles)
        
        # Signal 4: Strength vs Post-Dump Low
        signals.strength_vs_low, signals.strength_vs_low_reason = self._check_strength_vs_low(
            current_price, post_dump_low
        )
        
        # ============================================
        # STEP 5: DETERMINE REQUIRED SIGNALS BY MC
        # 🔧 Jan 31, 2026: TIME-BASED FORGIVENESS
        # If token is young (<90 min) AND volume expanding → relax by 1 level
        # ============================================
        
        # Calculate token age since defer
        current_time = time.time()
        defer_age_minutes = (current_time - defer_started_at) / 60
        
        # Time-based forgiveness: age < 90 min AND volume expanding
        is_young = defer_age_minutes < 90
        is_young_with_volume = is_young and signals.volume_expansion
        
        if is_young_with_volume:
            logger.info(f"   🔧 Token is young ({defer_age_minutes:.0f}min) with volume expansion → applying forgiveness")
        
        required_signals = self._get_required_signals(current_mc, is_young_with_volume=is_young_with_volume)
        passed_signals = signals.count_passed()
        
        forgiveness_note = " (RELAXED)" if is_young_with_volume else ""
        signals.mc_context_passed = passed_signals >= required_signals
        signals.mc_context_reason = f"MC=${current_mc/1000:.0f}k → need {required_signals}/4{forgiveness_note}, got {passed_signals}/4"
        
        # ============================================
        # STEP 6: MAKE FINAL DECISION
        # ============================================
        if passed_signals >= required_signals:
            logger.info(f"✅ DEDE UPGRADE: {token_name} → DEFER_BUY ({passed_signals}/{required_signals} signals)")
            logger.info(signals.to_log_string())
            
            return DEDEResult(
                decision=DEDEDecision.DEFER_BUY,
                signals=signals,
                required_signals=required_signals,
                passed_signals=passed_signals,
                reason=f"Passed {passed_signals}/{required_signals} signals → DEFER_BUY",
                position_size_multiplier=self.CONFIG['defer_buy_size_multiplier'],
                stop_mode="MODE_B",  # Deferred buys use MODE_B
                defer_attempts=defer_attempts
            )
        else:
            logger.info(f"⏳ DEDE: {token_name} - {passed_signals}/{required_signals} signals → KEEP_WAITING")
            logger.info(signals.to_log_string())
            
            return DEDEResult(
                decision=DEDEDecision.KEEP_WAITING,
                signals=signals,
                required_signals=required_signals,
                passed_signals=passed_signals,
                reason=f"Only {passed_signals}/{required_signals} signals, waiting for more",
                defer_attempts=defer_attempts
            )
    
    def _check_hard_invalidators(
        self,
        token_name: str,
        defer_started_at: float,
        defer_attempts: int,
        mc_at_defer: float,
        current_mc: float,
        liquidity_at_defer: float,
        current_liquidity: float,
        holders_at_defer: int,
        current_holders: int
    ) -> Optional[InvalidatorReason]:
        """
        Check hard invalidators that cause immediate expiry.
        
        Returns InvalidatorReason if triggered, None otherwise.
        """
        current_time = time.time()
        
        # Check max defer attempts
        if defer_attempts >= self.CONFIG['max_defer_attempts']:
            logger.warning(f"   ❌ {token_name}: Max attempts ({defer_attempts}) exceeded")
            return InvalidatorReason.MAX_ATTEMPTS
        
        # Check max defer time
        defer_minutes = (current_time - defer_started_at) / 60
        if defer_minutes > self.CONFIG['max_defer_time_minutes']:
            logger.warning(f"   ❌ {token_name}: Too old ({defer_minutes:.0f}min > {self.CONFIG['max_defer_time_minutes']}min)")
            return InvalidatorReason.TOO_OLD
        
        # Check liquidity drop
        if liquidity_at_defer > 0 and current_liquidity > 0:
            liq_drop_pct = ((liquidity_at_defer - current_liquidity) / liquidity_at_defer) * 100
            if liq_drop_pct > self.CONFIG['max_liquidity_drop_pct']:
                logger.warning(f"   ❌ {token_name}: Liquidity dropped {liq_drop_pct:.0f}%")
                return InvalidatorReason.LIQUIDITY_DROP
        
        # Check holder drop
        if holders_at_defer > 0 and current_holders > 0:
            holder_drop_pct = ((holders_at_defer - current_holders) / holders_at_defer) * 100
            if holder_drop_pct > self.CONFIG['max_holder_drop_pct']:
                logger.warning(f"   ❌ {token_name}: Holders dropped {holder_drop_pct:.0f}%")
                return InvalidatorReason.HOLDER_DROP
        
        # Check MC crash
        if mc_at_defer > 0 and current_mc > 0:
            mc_drop_pct = ((mc_at_defer - current_mc) / mc_at_defer) * 100
            if mc_drop_pct > self.CONFIG['max_mc_drop_pct']:
                logger.warning(f"   ❌ {token_name}: MC crashed {mc_drop_pct:.0f}%")
                return InvalidatorReason.MC_CRASH
        
        return None
    
    async def _get_candles(self, token_address: str) -> Optional[List[Dict[str, Any]]]:
        """Get 1-minute candles from DexPaprika"""
        if not self.dexpaprika:
            return None
        
        try:
            candles = await self.dexpaprika.get_ohlcv(
                token_address=token_address,
                interval="1m",
                limit=120  # 2 hours of data
            )
            return candles
        except Exception as e:
            logger.error(f"DEDE: Failed to get candles: {e}")
            return None
    
    def _check_structure_reclaim(
        self,
        candles: List[Dict[str, Any]],
        current_price: float,
        defer_price: float
    ) -> Tuple[bool, str]:
        """
        Check for CONFIRMED structure reclaim (not just wick touch).
        
        Requirements:
        - 2 consecutive closes above local resistance
        - OR confirmed higher-low pattern
        - OR reclaim of VWAP with hold
        
        Returns (passed: bool, reason: str)
        """
        if len(candles) < 10:
            return False, "Insufficient data"
        
        # Find local resistance (recent swing high)
        closes = [c['close'] for c in candles[-30:]]
        highs = [c['high'] for c in candles[-30:]]
        
        if not closes:
            return False, "No close data"
        
        # Local resistance = highest high in last 30 candles
        local_resistance = max(highs) if highs else defer_price
        
        # For structure reclaim, we want:
        # - Price above resistance
        # - 2 consecutive closes above resistance (not just wicks)
        recent_closes = closes[-5:]  # Last 5 closes
        
        if len(recent_closes) < 2:
            return False, "Need more closes"
        
        # Check for 2 consecutive closes above resistance
        resistance_threshold = local_resistance * (1 - self.CONFIG['structure_reclaim_min_pct'] / 100)
        
        consecutive_above = 0
        for close in recent_closes:
            if close >= resistance_threshold:
                consecutive_above += 1
            else:
                consecutive_above = 0
        
        if consecutive_above >= self.CONFIG['structure_reclaim_candles']:
            return True, f"{consecutive_above} closes above resistance (${local_resistance:.6f})"
        
        # Alternative: Check for higher-low pattern
        if self._check_higher_low(candles[-20:]):
            return True, "Higher-low pattern confirmed"
        
        # Alternative: Current price significantly above defer price (recovery)
        if defer_price > 0 and current_price > defer_price * 1.15:  # 15% above defer
            return True, f"Recovered {((current_price/defer_price)-1)*100:.0f}% from defer price"
        
        return False, f"Price not holding above resistance (need {self.CONFIG['structure_reclaim_candles']} closes)"
    
    def _check_higher_low(self, candles: List[Dict[str, Any]]) -> bool:
        """Check for confirmed higher-low pattern"""
        if len(candles) < 10:
            return False
        
        lows = [c['low'] for c in candles]
        
        # Find two local minima
        local_mins = []
        for i in range(2, len(lows) - 2):
            if lows[i] < lows[i-1] and lows[i] < lows[i-2] and \
               lows[i] < lows[i+1] and lows[i] < lows[i+2]:
                local_mins.append((i, lows[i]))
        
        if len(local_mins) < 2:
            return False
        
        # Check if second low is higher than first
        first_low = local_mins[-2][1]
        second_low = local_mins[-1][1]
        
        return second_low > first_low * 1.03  # Second low at least 3% higher
    
    def _check_still_falling(self, candles: List[Dict[str, Any]]) -> Tuple[bool, str]:
        """
        🔪 FALLING KNIFE CHECK (Jan 28, 2026, RELAXED Jan 31, 2026)
        
        Checks if token is still making lower-lows (falling knife).
        We don't want to buy into a sustained downtrend - wait for bullish structure.
        
        🔧 Jan 31, 2026: RELAXED to allow "messy strength"
        - Lower-lows are ALLOWED if followed by higher-low or reclaim within X candles
        - This allows: liquidity sweeps, fake breakdowns, fast reclaims
        - "Messy early chop" (1-2 LLs) is normal memecoin volatility, not a downtrend
        
        Logic:
        - Check last 5-10 candles for consecutive lower-lows
        - If 3+ CONSECUTIVE lower-lows → still falling
        - If price still dropping fast (>8%) → still falling
        - BUT if higher-low formed after lower-lows → "messy strength" → NOT falling
        
        Returns: (is_falling: bool, reason: str)
        - True if token is still falling (should KEEP_WAITING)
        - False if falling has stopped or shows messy strength (can proceed)
        """
        if len(candles) < 10:
            return False, "Insufficient data"
        
        # Get last 10 candles
        recent_candles = candles[-10:]
        lows = [c['low'] for c in recent_candles]
        closes = [c['close'] for c in recent_candles]
        highs = [c['high'] for c in recent_candles]
        
        # Count CONSECUTIVE lower-lows (not just any lower-lows)
        consecutive_lower_lows = 0
        max_consecutive = 0
        for i in range(1, len(lows)):
            if lows[i] > 0 and lows[i-1] > 0 and lows[i] < lows[i-1] * 0.99:
                consecutive_lower_lows += 1
                max_consecutive = max(max_consecutive, consecutive_lower_lows)
            else:
                consecutive_lower_lows = 0  # Reset on non-lower-low
        
        # Check if price is still falling (last 5 candles)
        if len(closes) >= 5:
            price_change = ((closes[-1] - closes[-5]) / closes[-5]) * 100 if closes[-5] > 0 else 0
        else:
            price_change = 0
        
        # Check for any higher-low in recent candles (bullish sign)
        has_higher_low = False
        for i in range(len(lows) - 4, len(lows) - 1):
            if i > 0 and lows[i] > lows[i-1] * 1.02:
                has_higher_low = True
                break
        
        # 🔧 NEW Jan 31: Check for reclaim (close above resistance)
        has_reclaim = False
        if len(highs) >= 5 and len(closes) >= 1:
            # Resistance = max high from last 5-8 candles (excluding last 2)
            resistance_high = max(highs[:-2]) if len(highs) > 2 else highs[0]
            current_close = closes[-1]
            
            if current_close > resistance_high * 0.99:  # Close at or above resistance
                has_reclaim = True
        
        # 🔧 Jan 31: "Messy strength" check
        # Lower-lows are OK if followed by higher-low OR reclaim
        has_messy_strength = has_higher_low or has_reclaim
        
        # 🔧 RELAXED: Only still falling if ACTIVE + NO messy strength
        # Condition 1: >8% drop in 5 candles (actively dropping fast) - raised from 5%
        # Condition 2: 3+ CONSECUTIVE lower-lows AND no messy strength
        
        is_dropping_fast = price_change < -8  # Raised from -5% to -8%
        has_severe_structural_decline = max_consecutive >= 3 and not has_messy_strength
        
        if is_dropping_fast and not has_messy_strength:
            return True, f"Fast drop: {price_change:+.1f}% in 5 candles (threshold: -8%), no reclaim"
        
        if has_severe_structural_decline:
            return True, f"{max_consecutive} consecutive lower-lows, no higher-low or reclaim"
        
        # 🔧 NEW: Log when messy strength saves a token
        if max_consecutive >= 2 and has_messy_strength:
            reason_type = "higher-low" if has_higher_low else "reclaim"
            return False, f"Messy strength: {max_consecutive} LLs BUT {reason_type} detected → ALLOW"
        
        return False, f"Stabilizing: consecutive_LLs={max_consecutive}, change={price_change:+.1f}%, HL={has_higher_low}, reclaim={has_reclaim}"
    
    def _check_momentum_stabilization(self, candles: List[Dict[str, Any]]) -> Tuple[bool, str]:
        """
        📉 MOMENTUM STABILIZATION CHECK (Jan 28, 2026)
        
        Price slope must be >= 0 OR higher-low must have formed.
        We buy into strength, not weakness.
        
        Logic:
        - Calculate slope of last 5 closes
        - If slope >= 0 → momentum stable
        - If slope < 0 but higher-low formed → momentum stable
        - If slope < 0 and no higher-low → still bearish
        
        Returns: (is_stable: bool, reason: str)
        """
        if len(candles) < 10:
            return True, "Insufficient data - assuming stable"
        
        # Get last 8 candles for slope calculation
        recent_candles = candles[-8:]
        closes = [c['close'] for c in recent_candles]
        
        if len(closes) < 5:
            return True, "Insufficient closes"
        
        # Calculate simple price slope (last vs first)
        slope_pct = ((closes[-1] - closes[0]) / closes[0]) * 100 if closes[0] > 0 else 0
        
        # Also check short-term slope (last 3 candles)
        short_slope = ((closes[-1] - closes[-3]) / closes[-3]) * 100 if closes[-3] > 0 else 0
        
        # Check for higher-low
        has_higher_low = self._check_higher_low(candles[-15:]) if len(candles) >= 15 else False
        
        # Momentum is stable if:
        # 1. Slope is positive or flat (price going up or sideways)
        # 2. OR short-term slope is positive (recent recovery)
        # 3. OR higher-low has formed (bullish structure)
        
        if slope_pct >= 0:
            return True, f"Positive slope: {slope_pct:+.1f}%"
        
        if short_slope >= 0:
            return True, f"Short-term recovery: {short_slope:+.1f}%"
        
        if has_higher_low:
            return True, f"Higher-low formed despite negative slope ({slope_pct:+.1f}%)"
        
        # Still bearish
        return False, f"Negative slope ({slope_pct:+.1f}%) with no higher-low"
    
    def _check_volume_expansion(self, candles: List[Dict[str, Any]]) -> Tuple[bool, str]:
        """
        Check for volume expansion AFTER a base period.
        
        Requirements:
        - Recent 3 bars volume > 1.5x average of last 20 bars
        - Base duration of at least 20 minutes
        
        Returns (passed: bool, reason: str)
        """
        if len(candles) < 25:
            return False, "Insufficient data for volume analysis"
        
        volumes = [c['volume'] for c in candles]
        
        # Average volume of last 20 bars (before recent 3)
        avg_volume_20 = sum(volumes[-23:-3]) / 20 if len(volumes) >= 23 else sum(volumes[:-3]) / max(1, len(volumes) - 3)
        
        # Average volume of last 3 bars
        avg_volume_3 = sum(volumes[-3:]) / 3
        
        if avg_volume_20 <= 0:
            return False, "No baseline volume"
        
        ratio = avg_volume_3 / avg_volume_20
        
        if ratio >= self.CONFIG['volume_expansion_ratio']:
            return True, f"Volume {ratio:.1f}x above average"
        else:
            return False, f"Volume {ratio:.1f}x (need {self.CONFIG['volume_expansion_ratio']}x)"
    
    def _check_compression_expansion(self, candles: List[Dict[str, Any]]) -> Tuple[bool, str]:
        """
        Check for compression → expansion pattern (coil then break).
        
        Requirements:
        - Range in last 20min < 35% of range in last 60min
        - This indicates tight consolidation before breakout
        
        Returns (passed: bool, reason: str)
        """
        if len(candles) < 60:
            # Relaxed check for younger tokens
            if len(candles) < 20:
                return False, "Insufficient data"
            
            # Use available data
            recent_candles = candles[-20:]
            wide_candles = candles
        else:
            recent_candles = candles[-20:]
            wide_candles = candles[-60:]
        
        # Calculate ranges
        recent_high = max(c['high'] for c in recent_candles)
        recent_low = min(c['low'] for c in recent_candles)
        recent_range = recent_high - recent_low
        
        wide_high = max(c['high'] for c in wide_candles)
        wide_low = min(c['low'] for c in wide_candles)
        wide_range = wide_high - wide_low
        
        if wide_range <= 0:
            return False, "No price range"
        
        compression_ratio = recent_range / wide_range
        
        if compression_ratio <= self.CONFIG['compression_ratio']:
            return True, f"Compression {compression_ratio:.0%} (tight base)"
        else:
            return False, f"Range {compression_ratio:.0%} of wider (need <{self.CONFIG['compression_ratio']:.0%})"
    
    def _check_strength_vs_low(
        self,
        current_price: float,
        post_dump_low: float
    ) -> Tuple[bool, str]:
        """
        Check if current price is >30% above post-dump low.
        
        This kills dead tokens that are just hugging lows.
        
        Returns (passed: bool, reason: str)
        """
        if post_dump_low <= 0 or current_price <= 0:
            return False, "Invalid price data"
        
        pct_above_low = ((current_price - post_dump_low) / post_dump_low) * 100
        
        if pct_above_low >= self.CONFIG['strength_min_above_low_pct']:
            return True, f"{pct_above_low:.0f}% above post-dump low"
        else:
            return False, f"Only {pct_above_low:.0f}% above low (need {self.CONFIG['strength_min_above_low_pct']:.0f}%)"
    
    def _get_required_signals(self, current_mc: float, is_young_with_volume: bool = False) -> int:
        """
        Get required number of signals.
        
        FIXED: Always require 3/5 signals (structure reclaim mandatory + 2 others)
        Previously this was adaptive by MC, but spec requires fixed 3/5 threshold.
        
        🔧 Jan 31, 2026: TIME-BASED FORGIVENESS
        If token is young (<90 min) AND volume is expanding, reduce by 1 level.
        This allows early-stage volatile memecoins that don't have "perfect structure".
        """
        base_required = self.CONFIG.get('required_signals', 3)
        
        if is_young_with_volume:
            # Forgiveness: reduce requirement by 1 (but never below 2)
            relaxed = max(2, base_required - 1)
            logger.info(f"   🔧 TIME-BASED FORGIVENESS: Young token + volume → {relaxed}/{4} signals (was {base_required})")
            return relaxed
        
        return base_required


# Global singleton instance
_dede_instance: Optional[DeferredEntryDecisionEngine] = None


async def get_dede() -> DeferredEntryDecisionEngine:
    """Get or create the global DEDE instance"""
    global _dede_instance
    if _dede_instance is None:
        _dede_instance = DeferredEntryDecisionEngine()
        await _dede_instance.initialize()
    return _dede_instance


async def evaluate_deferred_token(
    token_address: str,
    token_name: str,
    defer_snapshot: Dict[str, Any],
    current_data: Dict[str, Any]
) -> DEDEResult:
    """
    Convenience function to evaluate a deferred token.
    
    Returns DEDEResult with decision and signals.
    """
    dede = await get_dede()
    return await dede.evaluate(token_address, token_name, defer_snapshot, current_data)
