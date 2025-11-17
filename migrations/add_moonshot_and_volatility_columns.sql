-- Migration: Add moonshot detection and volatility regime columns to position_contexts
-- Created: 2025-11-17
-- Purpose: Enable AI learning from moonshot signals and volatility regimes

BEGIN;

-- Add moonshot detection columns
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS moonshot_confidence FLOAT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS moonshot_classification VARCHAR(20);
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS moonshot_reasoning TEXT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS buyback_depth_score FLOAT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS volume_acceleration_score FLOAT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS holder_accumulation_score FLOAT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS social_velocity_score FLOAT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS momentum_persistence_score FLOAT;

-- Add volatility regime and real-time tracking columns
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS volatility_regime VARCHAR(20);
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS current_roi FLOAT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS max_roi_pct FLOAT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS dump_from_ath_pct FLOAT;
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS time_in_trade_minutes FLOAT;

-- Create indexes for faster queries
CREATE INDEX IF NOT EXISTS idx_moonshot_classification ON position_contexts(moonshot_classification);
CREATE INDEX IF NOT EXISTS idx_volatility_regime ON position_contexts(volatility_regime);
CREATE INDEX IF NOT EXISTS idx_current_roi ON position_contexts(current_roi);

COMMIT;

-- Verification query (commented out - uncomment to verify)
-- SELECT column_name, data_type FROM information_schema.columns 
-- WHERE table_name = 'position_contexts' 
-- AND column_name IN ('moonshot_confidence', 'volatility_regime', 'current_roi')
-- ORDER BY column_name;
