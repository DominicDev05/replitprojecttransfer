-- ========================================================================
-- MIGRATION: Add tp_sequence column to exit_signals table
-- PURPOSE: Fix TP numbering bug - store TP position (1, 2, 3) for correct Telegram display
-- DATE: 2025-11-17
-- ========================================================================

-- Add tp_sequence column to exit_signals table
ALTER TABLE exit_signals 
ADD COLUMN IF NOT EXISTS tp_sequence INTEGER;

-- Create index for faster queries by TP sequence
CREATE INDEX IF NOT EXISTS idx_tp_sequence ON exit_signals(tp_sequence);

-- Add comment for documentation
COMMENT ON COLUMN exit_signals.tp_sequence IS 'TP position (1, 2, or 3) for partial exits - fixes Telegram display bug';

-- ========================================================================
-- BACKFILL tp_sequence for historical records (OPTIONAL)
-- This uses window functions to calculate TP sequence based on exit_timestamp
-- ========================================================================

-- OPTION 1: Simple backfill (assigns sequential 1, 2, 3 per token based on timestamp)
UPDATE exit_signals
SET tp_sequence = subquery.row_num
FROM (
    SELECT 
        id,
        ROW_NUMBER() OVER (
            PARTITION BY token_address 
            ORDER BY exit_timestamp ASC
        ) as row_num
    FROM exit_signals
    WHERE exit_type = 'TAKE_PROFIT'
    AND tp_sequence IS NULL
) AS subquery
WHERE exit_signals.id = subquery.id
AND exit_signals.exit_type = 'TAKE_PROFIT'
AND subquery.row_num <= 3;  -- Cap at 3 TPs max

-- ========================================================================
-- VERIFICATION QUERIES
-- ========================================================================

-- Check if column was added successfully
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'exit_signals' 
AND column_name = 'tp_sequence';

-- Check distribution of TP sequences
SELECT 
    tp_sequence,
    COUNT(*) as count,
    exit_type
FROM exit_signals
GROUP BY tp_sequence, exit_type
ORDER BY exit_type, tp_sequence;

-- Verify $ERROR token TP sequences (if exists)
SELECT 
    token_symbol,
    exit_timestamp,
    exit_roi_pct,
    tp_sequence,
    exit_type,
    exit_reason
FROM exit_signals
WHERE token_symbol = 'ERROR'
ORDER BY exit_timestamp ASC;

-- ========================================================================
-- SUCCESS!
-- ========================================================================
-- After running this migration:
-- ✅ tp_sequence column added to exit_signals
-- ✅ Historical TPs backfilled with correct sequence (1, 2, 3)
-- ✅ Telegram will now show "TP #1", "TP #2", "TP #3" correctly
-- ✅ Database analytics will have proper TP position data
-- ========================================================================
