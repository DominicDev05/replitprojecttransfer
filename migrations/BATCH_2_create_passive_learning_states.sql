-- ========================================================================
-- BATCH 2: Create passive_learning_states table
-- ========================================================================
-- RUN THIS SECOND (after Batch 1 succeeds)
-- Expected result: "Command executed" message

CREATE TABLE IF NOT EXISTS passive_learning_states (
    id SERIAL PRIMARY KEY,
    
    -- Token identification
    address VARCHAR(64) UNIQUE NOT NULL,
    symbol VARCHAR(50) NOT NULL,
    name VARCHAR(200),
    
    -- Exit information
    exit_time TIMESTAMP NOT NULL,
    exit_price FLOAT NOT NULL,
    exit_market_cap FLOAT NOT NULL,
    exit_roi_pct FLOAT NOT NULL,
    exit_reason VARCHAR(50),
    
    -- Entry information
    entry_price FLOAT,
    entry_market_cap FLOAT,
    entry_time TIMESTAMP,
    
    -- Learning tracking
    learning_start_time TIMESTAMP NOT NULL,
    last_check_time TIMESTAMP,
    check_count INTEGER DEFAULT 0,
    
    -- Current state (updated during 7-day tracking)
    current_price FLOAT DEFAULT 0.0,
    current_market_cap FLOAT DEFAULT 0.0,
    current_roi_vs_exit FLOAT DEFAULT 0.0,
    peak_price_after_exit FLOAT DEFAULT 0.0,
    peak_mc_after_exit FLOAT DEFAULT 0.0,
    max_roi_after_exit FLOAT DEFAULT 0.0,
    
    -- Movement tracking
    last_significant_movement_time TIMESTAMP,
    hours_stagnant FLOAT DEFAULT 0.0,
    
    -- API failure tracking
    consecutive_api_failures INTEGER DEFAULT 0,
    max_consecutive_failures INTEGER DEFAULT 35,
    
    -- Status
    status VARCHAR(20) DEFAULT 'ACTIVE',
    stop_reason VARCHAR(200),
    
    -- AI learning outcome
    learning_outcome VARCHAR(50),
    
    -- Moonshot tracking
    moonshot_confidence_at_exit FLOAT DEFAULT 0.0,
    moonshot_classification_at_exit VARCHAR(20) DEFAULT 'UNKNOWN',
    moonshot_signals_at_exit JSONB,
    missed_moonshot BOOLEAN DEFAULT FALSE,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_pls_address ON passive_learning_states(address);
CREATE INDEX IF NOT EXISTS idx_pls_status ON passive_learning_states(status);
CREATE INDEX IF NOT EXISTS idx_pls_learning_start ON passive_learning_states(learning_start_time);
CREATE INDEX IF NOT EXISTS idx_pls_last_check ON passive_learning_states(last_check_time);
CREATE INDEX IF NOT EXISTS idx_pls_outcome ON passive_learning_states(learning_outcome);
