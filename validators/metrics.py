"""
Shared validation layer for all financial metrics and token data.
Prevents corrupted data from entering the database.

CRITICAL: All database writes must pass through these validators.
Blocks hard violations, logs soft anomalies.
"""

import logging
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class ValidationResult:
    """Result of metric validation"""
    is_valid: bool
    error_message: Optional[str] = None
    warnings: Optional[list[str]] = None
    validated_value: Optional[float] = None
    
    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


class MetricsValidator:
    """
    Centralized validation for all financial metrics.
    Prevents LYNX/QCAT-style corruption from entering database.
    """
    
    # Hard limits (block write if violated)
    MIN_MARKET_CAP = 0.01  # $0.01 minimum (prevent negative/zero)
    MIN_LIQUIDITY = 0  # Allow $0 for rug detection
    MIN_PRICE = 0.000000001  # Extremely small but non-zero
    MIN_ROI = -100.0  # ROI can't go below -100%
    
    # Soft limits (log warning but allow)
    MAX_MARKET_CAP_WARNING = 1_000_000_000  # $1B - suspicious for memecoins
    MAX_ROI_WARNING = 1000.0  # 1000% - extremely high but possible
    MAX_LIQUIDITY_WARNING = 50_000_000  # $50M - suspicious for new tokens
    
    # Ratio validation
    MAX_MC_TO_LIQ_RATIO = 100  # Market cap shouldn't exceed liquidity by >100x
    
    @classmethod
    def validate_market_cap(cls, market_cap: Optional[float], context: str = "") -> ValidationResult:
        """
        Validate market cap value.
        
        Args:
            market_cap: Market cap in USD
            context: Context for logging (e.g., "LYNX discovery")
            
        Returns:
            ValidationResult with is_valid flag and any warnings
        """
        if market_cap is None:
            return ValidationResult(
                is_valid=False,
                error_message=f"Market cap is None {context}"
            )
        
        warnings = []
        
        # Hard violation: negative or zero
        if market_cap < cls.MIN_MARKET_CAP:
            return ValidationResult(
                is_valid=False,
                error_message=f"Market cap ${market_cap:,.2f} below minimum ${cls.MIN_MARKET_CAP} {context}"
            )
        
        # Soft violation: suspiciously high
        if market_cap > cls.MAX_MARKET_CAP_WARNING:
            warning = f"⚠️ Market cap ${market_cap:,.0f} exceeds $1B threshold {context} - may be corrupted"
            warnings.append(warning)
            logger.warning(warning)
        
        return ValidationResult(
            is_valid=True,
            validated_value=market_cap,
            warnings=warnings
        )
    
    @classmethod
    def validate_liquidity(cls, liquidity: Optional[float], context: str = "", allow_zero: bool = True) -> ValidationResult:
        """
        Validate liquidity value.
        
        Args:
            liquidity: Liquidity in USD
            context: Context for logging
            allow_zero: Whether to allow $0 liquidity (for rug detection)
            
        Returns:
            ValidationResult
        """
        if liquidity is None:
            return ValidationResult(
                is_valid=False,
                error_message=f"Liquidity is None {context}"
            )
        
        warnings = []
        
        # Hard violation: negative
        if liquidity < cls.MIN_LIQUIDITY:
            return ValidationResult(
                is_valid=False,
                error_message=f"Liquidity ${liquidity:,.2f} is negative {context}"
            )
        
        # Hard violation: zero when not allowed
        if liquidity == 0 and not allow_zero:
            return ValidationResult(
                is_valid=False,
                error_message=f"Liquidity is $0 (not allowed in this context) {context}"
            )
        
        # Soft violation: suspiciously high
        if liquidity > cls.MAX_LIQUIDITY_WARNING:
            warning = f"⚠️ Liquidity ${liquidity:,.0f} exceeds $50M threshold {context} - may be corrupted"
            warnings.append(warning)
            logger.warning(warning)
        
        return ValidationResult(
            is_valid=True,
            validated_value=liquidity,
            warnings=warnings
        )
    
    @classmethod
    def validate_price(cls, price: Optional[float], context: str = "") -> ValidationResult:
        """
        Validate price value.
        
        Args:
            price: Price in USD
            context: Context for logging
            
        Returns:
            ValidationResult
        """
        if price is None:
            return ValidationResult(
                is_valid=False,
                error_message=f"Price is None {context}"
            )
        
        warnings = []
        
        # Hard violation: negative or zero
        if price < cls.MIN_PRICE:
            return ValidationResult(
                is_valid=False,
                error_message=f"Price ${price:.10f} below minimum ${cls.MIN_PRICE} {context}"
            )
        
        return ValidationResult(
            is_valid=True,
            validated_value=price,
            warnings=warnings
        )
    
    @classmethod
    def validate_roi(cls, roi_pct: Optional[float], context: str = "") -> ValidationResult:
        """
        Validate ROI percentage.
        
        Args:
            roi_pct: ROI as percentage (e.g., 150.0 = 150%)
            context: Context for logging
            
        Returns:
            ValidationResult
        """
        if roi_pct is None:
            return ValidationResult(
                is_valid=False,
                error_message=f"ROI is None {context}"
            )
        
        warnings = []
        
        # Hard violation: ROI below -100%
        if roi_pct < cls.MIN_ROI:
            return ValidationResult(
                is_valid=False,
                error_message=f"ROI {roi_pct:.2f}% below minimum -100% {context} - mathematically impossible"
            )
        
        # Soft violation: extremely high ROI
        if roi_pct > cls.MAX_ROI_WARNING:
            warning = f"⚠️ ROI {roi_pct:.2f}% exceeds 1000% threshold {context} - verify data accuracy"
            warnings.append(warning)
            logger.warning(warning)
        
        return ValidationResult(
            is_valid=True,
            validated_value=roi_pct,
            warnings=warnings
        )
    
    @classmethod
    def validate_mc_liquidity_ratio(cls, market_cap: float, liquidity: float, context: str = "") -> ValidationResult:
        """
        Validate market cap to liquidity ratio.
        Prevents LYNX-style corruption where both values are inflated.
        
        Args:
            market_cap: Market cap in USD
            liquidity: Liquidity in USD
            context: Context for logging
            
        Returns:
            ValidationResult
        """
        if liquidity == 0:
            # Can't calculate ratio with zero liquidity
            return ValidationResult(is_valid=True, validated_value=None)
        
        ratio = market_cap / liquidity
        warnings = []
        
        # Hard violation: ratio exceeds 100x
        if ratio > cls.MAX_MC_TO_LIQ_RATIO:
            return ValidationResult(
                is_valid=False,
                error_message=f"MC/Liquidity ratio {ratio:.1f}x exceeds {cls.MAX_MC_TO_LIQ_RATIO}x threshold {context} - likely corrupted data"
            )
        
        return ValidationResult(
            is_valid=True,
            validated_value=ratio,
            warnings=warnings
        )
    
    @classmethod
    def validate_token_metrics(cls, metrics: Dict[str, Any], context: str = "") -> Tuple[bool, Dict[str, Any], list[str]]:
        """
        Validate complete token metrics dictionary.
        
        Args:
            metrics: Dictionary containing token metrics (market_cap, liquidity, price, roi_pct, etc.)
            context: Context for logging (e.g., "LYNX entry")
            
        Returns:
            Tuple of (is_valid, validated_metrics, all_warnings)
        """
        all_warnings = []
        validated_metrics = metrics.copy()
        
        # Validate market cap
        if 'market_cap' in metrics:
            result = cls.validate_market_cap(metrics['market_cap'], context)
            if not result.is_valid:
                logger.error(f"❌ VALIDATION FAILED: {result.error_message}")
                return False, {}, [result.error_message or "Market cap validation failed"]
            all_warnings.extend(result.warnings or [])
            validated_metrics['market_cap'] = result.validated_value
        
        # Validate liquidity
        if 'liquidity' in metrics:
            result = cls.validate_liquidity(metrics['liquidity'], context, allow_zero=True)
            if not result.is_valid:
                logger.error(f"❌ VALIDATION FAILED: {result.error_message}")
                return False, {}, [result.error_message or "Liquidity validation failed"]
            all_warnings.extend(result.warnings or [])
            validated_metrics['liquidity'] = result.validated_value
        
        # Validate price
        if 'price' in metrics:
            result = cls.validate_price(metrics['price'], context)
            if not result.is_valid:
                logger.error(f"❌ VALIDATION FAILED: {result.error_message}")
                return False, {}, [result.error_message or "Price validation failed"]
            all_warnings.extend(result.warnings or [])
            validated_metrics['price'] = result.validated_value
        
        # Validate ROI
        if 'roi_pct' in metrics:
            result = cls.validate_roi(metrics['roi_pct'], context)
            if not result.is_valid:
                logger.error(f"❌ VALIDATION FAILED: {result.error_message}")
                return False, {}, [result.error_message or "ROI validation failed"]
            all_warnings.extend(result.warnings or [])
            validated_metrics['roi_pct'] = result.validated_value
        
        # Validate MC/Liquidity ratio if both present
        if 'market_cap' in validated_metrics and 'liquidity' in validated_metrics:
            mc_value = validated_metrics['market_cap']
            liq_value = validated_metrics['liquidity']
            # Only validate ratio if both are valid floats
            if mc_value is not None and liq_value is not None:
                result = cls.validate_mc_liquidity_ratio(mc_value, liq_value, context)
                if not result.is_valid:
                    logger.error(f"❌ VALIDATION FAILED: {result.error_message}")
                    return False, {}, [result.error_message or "MC/Liquidity ratio validation failed"]
                all_warnings.extend(result.warnings or [])
        
        # Log success with any warnings
        if all_warnings:
            logger.warning(f"✅ Validation passed with warnings for {context}: {'; '.join(all_warnings)}")
        else:
            logger.debug(f"✅ All validations passed for {context}")
        
        return True, validated_metrics, all_warnings


# Convenience functions for quick validation
def validate_before_db_write(metrics: Dict[str, Any], table_name: str, token_symbol: str = "", allow_placeholders: bool = False) -> bool:
    """
    Quick validation before database write.
    Logs errors and returns True/False.
    
    Args:
        metrics: Metrics dictionary to validate
        table_name: Table being written to
        token_symbol: Token symbol for logging
        allow_placeholders: If True, allows 0 values for unknown/placeholder data (e.g., manual tokens)
        
    Returns:
        True if valid, False if validation failed
    """
    # 🔥 PLACEHOLDER SUPPORT: For UPSERT paths where data may be unknown
    # Remove 0/None placeholder fields from validation when allow_placeholders=True
    if allow_placeholders:
        # Filter out 0/None values (placeholders) from validation
        metrics_to_validate = {
            k: v for k, v in metrics.items()
            if v is not None and v != 0 and v != 0.0
        }
        
        # If we filtered out some placeholders, log it
        if len(metrics_to_validate) < len(metrics):
            placeholder_fields = [k for k, v in metrics.items() if v is None or v == 0 or v == 0.0]
            logger.info(f"⚠️ PLACEHOLDER MODE: Skipping validation for zero/None fields: {placeholder_fields} - {table_name} - {token_symbol}")
        
        # If ALL values were placeholders, allow the write
        if not metrics_to_validate:
            logger.info(f"⚠️ PLACEHOLDER MODE: All values are placeholders, allowing write for {table_name} - {token_symbol}")
            return True
    else:
        # Normal mode: validate all fields
        metrics_to_validate = metrics
    
    context = f"[{table_name}] {token_symbol}".strip()
    is_valid, validated_metrics, warnings = MetricsValidator.validate_token_metrics(metrics_to_validate, context)
    
    if not is_valid:
        logger.error(f"🚫 BLOCKED DATABASE WRITE to {table_name} for {token_symbol}: Validation failed")
        return False
    
    return True


def validate_and_sanitize(metrics: Dict[str, Any], context: str = "") -> Optional[Dict[str, Any]]:
    """
    Validate and return sanitized metrics, or None if validation fails.
    
    Args:
        metrics: Metrics dictionary to validate
        context: Context for logging
        
    Returns:
        Validated metrics dict, or None if validation failed
    """
    is_valid, validated_metrics, warnings = MetricsValidator.validate_token_metrics(metrics, context)
    
    if not is_valid:
        return None
    
    return validated_metrics
