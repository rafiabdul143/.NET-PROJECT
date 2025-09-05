-- =============================================================================
-- Stock Prediction System - Database Schema
-- =============================================================================
-- This file creates the initial database schema for the stock prediction system
-- Run this script to set up the database tables and indexes

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";

-- =============================================================================
-- Symbols Table
-- =============================================================================
-- Stores information about tracked stock symbols

CREATE TABLE IF NOT EXISTS symbols (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL UNIQUE,
    name VARCHAR(255),
    exchange VARCHAR(50),
    sector VARCHAR(100),
    industry VARCHAR(100),
    market_cap BIGINT,
    currency VARCHAR(3) DEFAULT 'USD',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for symbols table
CREATE INDEX IF NOT EXISTS idx_symbols_symbol ON symbols(symbol);
CREATE INDEX IF NOT EXISTS idx_symbols_exchange ON symbols(exchange);
CREATE INDEX IF NOT EXISTS idx_symbols_is_active ON symbols(is_active);

-- =============================================================================
-- Prices Table
-- =============================================================================
-- Stores OHLCV price data for all symbols and timeframes

CREATE TABLE IF NOT EXISTS prices (
    id BIGSERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
    symbol VARCHAR(10) NOT NULL, -- Denormalized for query performance
    timeframe VARCHAR(10) NOT NULL, -- 1min, 5min, 15min, 30min, 1hour, 1day
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    open DECIMAL(12, 4) NOT NULL,
    high DECIMAL(12, 4) NOT NULL,
    low DECIMAL(12, 4) NOT NULL,
    close DECIMAL(12, 4) NOT NULL,
    volume BIGINT NOT NULL DEFAULT 0,
    adj_close DECIMAL(12, 4), -- Adjusted close price
    split_coefficient DECIMAL(8, 4) DEFAULT 1.0,
    dividend_amount DECIMAL(8, 4) DEFAULT 0.0,
    data_source VARCHAR(50) NOT NULL, -- alphavantage, polygon, etc.
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    -- Ensure unique combination of symbol, timeframe, and timestamp
    CONSTRAINT unique_price_record UNIQUE (symbol, timeframe, timestamp)
);

-- Create indexes for prices table
CREATE INDEX IF NOT EXISTS idx_prices_symbol_timeframe ON prices(symbol, timeframe);
CREATE INDEX IF NOT EXISTS idx_prices_timestamp ON prices(timestamp);
CREATE INDEX IF NOT EXISTS idx_prices_symbol_timestamp ON prices(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_prices_timeframe_timestamp ON prices(timeframe, timestamp);
CREATE INDEX IF NOT EXISTS idx_prices_data_source ON prices(data_source);

-- Partitioning for prices table (by month)
-- This helps with query performance and data management
CREATE TABLE IF NOT EXISTS prices_y2024m01 PARTITION OF prices
    FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');
CREATE TABLE IF NOT EXISTS prices_y2024m02 PARTITION OF prices
    FOR VALUES FROM ('2024-02-01') TO ('2024-03-01');
CREATE TABLE IF NOT EXISTS prices_y2024m03 PARTITION OF prices
    FOR VALUES FROM ('2024-03-01') TO ('2024-04-01');
CREATE TABLE IF NOT EXISTS prices_y2024m04 PARTITION OF prices
    FOR VALUES FROM ('2024-04-01') TO ('2024-05-01');
CREATE TABLE IF NOT EXISTS prices_y2024m05 PARTITION OF prices
    FOR VALUES FROM ('2024-05-01') TO ('2024-06-01');
CREATE TABLE IF NOT EXISTS prices_y2024m06 PARTITION OF prices
    FOR VALUES FROM ('2024-06-01') TO ('2024-07-01');
CREATE TABLE IF NOT EXISTS prices_y2024m07 PARTITION OF prices
    FOR VALUES FROM ('2024-07-01') TO ('2024-08-01');
CREATE TABLE IF NOT EXISTS prices_y2024m08 PARTITION OF prices
    FOR VALUES FROM ('2024-08-01') TO ('2024-09-01');
CREATE TABLE IF NOT EXISTS prices_y2024m09 PARTITION OF prices
    FOR VALUES FROM ('2024-09-01') TO ('2024-10-01');
CREATE TABLE IF NOT EXISTS prices_y2024m10 PARTITION OF prices
    FOR VALUES FROM ('2024-10-01') TO ('2024-11-01');
CREATE TABLE IF NOT EXISTS prices_y2024m11 PARTITION OF prices
    FOR VALUES FROM ('2024-11-01') TO ('2024-12-01');
CREATE TABLE IF NOT EXISTS prices_y2024m12 PARTITION OF prices
    FOR VALUES FROM ('2024-12-01') TO ('2025-01-01');

-- =============================================================================
-- Features Table
-- =============================================================================
-- Stores computed technical indicators and derived features

CREATE TABLE IF NOT EXISTS features (
    id BIGSERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
    symbol VARCHAR(10) NOT NULL,
    timeframe VARCHAR(10) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    
    -- Price-based features
    returns DECIMAL(10, 6),
    log_returns DECIMAL(10, 6),
    volatility DECIMAL(10, 6),
    price_change_pct DECIMAL(10, 6),
    volume_change_pct DECIMAL(10, 6),
    
    -- Simple Moving Averages
    sma_5 DECIMAL(12, 4),
    sma_10 DECIMAL(12, 4),
    sma_20 DECIMAL(12, 4),
    sma_50 DECIMAL(12, 4),
    sma_200 DECIMAL(12, 4),
    
    -- Exponential Moving Averages
    ema_12 DECIMAL(12, 4),
    ema_26 DECIMAL(12, 4),
    
    -- Technical Indicators
    rsi DECIMAL(8, 4), -- Relative Strength Index
    macd DECIMAL(12, 6), -- MACD Line
    macd_signal DECIMAL(12, 6), -- MACD Signal Line
    macd_histogram DECIMAL(12, 6), -- MACD Histogram
    
    -- Bollinger Bands
    bb_upper DECIMAL(12, 4),
    bb_middle DECIMAL(12, 4),
    bb_lower DECIMAL(12, 4),
    bb_width DECIMAL(10, 6),
    bb_position DECIMAL(8, 4), -- Position within bands (0-1)
    
    -- Stochastic Oscillator
    stoch_k DECIMAL(8, 4),
    stoch_d DECIMAL(8, 4),
    
    -- Other Indicators
    atr DECIMAL(12, 4), -- Average True Range
    obv BIGINT, -- On-Balance Volume
    vwap DECIMAL(12, 4), -- Volume Weighted Average Price
    
    -- Feature version for tracking changes
    feature_version VARCHAR(10) DEFAULT 'v1',
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    -- Ensure unique combination
    CONSTRAINT unique_feature_record UNIQUE (symbol, timeframe, timestamp, feature_version)
);

-- Create indexes for features table
CREATE INDEX IF NOT EXISTS idx_features_symbol_timeframe ON features(symbol, timeframe);
CREATE INDEX IF NOT EXISTS idx_features_timestamp ON features(timestamp);
CREATE INDEX IF NOT EXISTS idx_features_symbol_timestamp ON features(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_features_version ON features(feature_version);

-- =============================================================================
-- Predictions Table
-- =============================================================================
-- Stores model predictions and confidence intervals

CREATE TABLE IF NOT EXISTS predictions (
    id BIGSERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
    symbol VARCHAR(10) NOT NULL,
    timeframe VARCHAR(10) NOT NULL,
    prediction_timestamp TIMESTAMP WITH TIME ZONE NOT NULL, -- When prediction was made
    target_timestamp TIMESTAMP WITH TIME ZONE NOT NULL, -- What timestamp is being predicted
    horizon INTEGER NOT NULL, -- Prediction horizon (1 = next day, etc.)
    
    -- Prediction values
    predicted_close DECIMAL(12, 4) NOT NULL,
    predicted_high DECIMAL(12, 4),
    predicted_low DECIMAL(12, 4),
    
    -- Confidence intervals
    confidence_lower DECIMAL(12, 4),
    confidence_upper DECIMAL(12, 4),
    confidence_level DECIMAL(4, 2) DEFAULT 0.95, -- 95% confidence interval
    
    -- Actual values (filled in later for evaluation)
    actual_close DECIMAL(12, 4),
    actual_high DECIMAL(12, 4),
    actual_low DECIMAL(12, 4),
    
    -- Model information
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(20) NOT NULL,
    
    -- Prediction metadata
    prediction_score DECIMAL(8, 4), -- Model confidence score
    features_used JSONB, -- List of features used for this prediction
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    -- Ensure unique predictions
    CONSTRAINT unique_prediction UNIQUE (symbol, timeframe, prediction_timestamp, target_timestamp, model_version)
);

-- Create indexes for predictions table
CREATE INDEX IF NOT EXISTS idx_predictions_symbol_timeframe ON predictions(symbol, timeframe);
CREATE INDEX IF NOT EXISTS idx_predictions_target_timestamp ON predictions(target_timestamp);
CREATE INDEX IF NOT EXISTS idx_predictions_prediction_timestamp ON predictions(prediction_timestamp);
CREATE INDEX IF NOT EXISTS idx_predictions_model ON predictions(model_name, model_version);
CREATE INDEX IF NOT EXISTS idx_predictions_horizon ON predictions(horizon);

-- =============================================================================
-- Model Metrics Table
-- =============================================================================
-- Stores model performance metrics and evaluation results

CREATE TABLE IF NOT EXISTS model_metrics (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(20) NOT NULL,
    symbol VARCHAR(10),
    timeframe VARCHAR(10),
    
    -- Evaluation period
    evaluation_start TIMESTAMP WITH TIME ZONE NOT NULL,
    evaluation_end TIMESTAMP WITH TIME ZONE NOT NULL,
    
    -- Performance metrics
    mae DECIMAL(10, 6), -- Mean Absolute Error
    mse DECIMAL(10, 6), -- Mean Squared Error
    rmse DECIMAL(10, 6), -- Root Mean Squared Error
    mape DECIMAL(8, 4), -- Mean Absolute Percentage Error
    r2_score DECIMAL(8, 4), -- R-squared
    directional_accuracy DECIMAL(8, 4), -- Percentage of correct direction predictions
    
    -- Additional metrics
    sharpe_ratio DECIMAL(8, 4),
    max_drawdown DECIMAL(8, 4),
    win_rate DECIMAL(8, 4),
    
    -- Sample size
    total_predictions INTEGER NOT NULL,
    correct_direction INTEGER,
    
    -- Metadata
    training_data_start TIMESTAMP WITH TIME ZONE,
    training_data_end TIMESTAMP WITH TIME ZONE,
    training_samples INTEGER,
    validation_samples INTEGER,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    -- Ensure unique metrics per model/symbol/timeframe/period
    CONSTRAINT unique_model_metrics UNIQUE (model_name, model_version, symbol, timeframe, evaluation_start, evaluation_end)
);

-- Create indexes for model_metrics table
CREATE INDEX IF NOT EXISTS idx_model_metrics_model ON model_metrics(model_name, model_version);
CREATE INDEX IF NOT EXISTS idx_model_metrics_symbol ON model_metrics(symbol);
CREATE INDEX IF NOT EXISTS idx_model_metrics_timeframe ON model_metrics(timeframe);
CREATE INDEX IF NOT EXISTS idx_model_metrics_evaluation_period ON model_metrics(evaluation_start, evaluation_end);

-- =============================================================================
-- Data Quality Checks Table
-- =============================================================================
-- Stores results of data quality validation checks

CREATE TABLE IF NOT EXISTS data_quality_checks (
    id SERIAL PRIMARY KEY,
    check_name VARCHAR(100) NOT NULL,
    check_type VARCHAR(50) NOT NULL, -- missing_data, outliers, duplicates, etc.
    symbol VARCHAR(10),
    timeframe VARCHAR(10),
    
    -- Check period
    check_timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    data_start TIMESTAMP WITH TIME ZONE,
    data_end TIMESTAMP WITH TIME ZONE,
    
    -- Check results
    status VARCHAR(20) NOT NULL, -- passed, failed, warning
    score DECIMAL(5, 2), -- Quality score (0-100)
    
    -- Details
    total_records INTEGER,
    failed_records INTEGER,
    missing_records INTEGER,
    duplicate_records INTEGER,
    outlier_records INTEGER,
    
    -- Thresholds
    threshold_value DECIMAL(8, 4),
    actual_value DECIMAL(8, 4),
    
    -- Messages and details
    message TEXT,
    details JSONB,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for data_quality_checks table
CREATE INDEX IF NOT EXISTS idx_dq_checks_symbol ON data_quality_checks(symbol);
CREATE INDEX IF NOT EXISTS idx_dq_checks_timeframe ON data_quality_checks(timeframe);
CREATE INDEX IF NOT EXISTS idx_dq_checks_timestamp ON data_quality_checks(check_timestamp);
CREATE INDEX IF NOT EXISTS idx_dq_checks_status ON data_quality_checks(status);
CREATE INDEX IF NOT EXISTS idx_dq_checks_type ON data_quality_checks(check_type);

-- =============================================================================
-- System Logs Table
-- =============================================================================
-- Stores system events and operational logs

CREATE TABLE IF NOT EXISTS system_logs (
    id BIGSERIAL PRIMARY KEY,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    service VARCHAR(50) NOT NULL, -- ingestion, etl, ml, api
    level VARCHAR(10) NOT NULL, -- DEBUG, INFO, WARNING, ERROR, CRITICAL
    message TEXT NOT NULL,
    
    -- Context information
    symbol VARCHAR(10),
    timeframe VARCHAR(10),
    component VARCHAR(100),
    function_name VARCHAR(100),
    
    -- Additional data
    metadata JSONB,
    error_details JSONB,
    
    -- Request tracking
    request_id UUID,
    user_id VARCHAR(100),
    
    -- Performance metrics
    execution_time_ms INTEGER,
    memory_usage_mb INTEGER
);

-- Create indexes for system_logs table
CREATE INDEX IF NOT EXISTS idx_system_logs_timestamp ON system_logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_system_logs_service ON system_logs(service);
CREATE INDEX IF NOT EXISTS idx_system_logs_level ON system_logs(level);
CREATE INDEX IF NOT EXISTS idx_system_logs_symbol ON system_logs(symbol);
CREATE INDEX IF NOT EXISTS idx_system_logs_request_id ON system_logs(request_id);

-- =============================================================================
-- Views for Common Queries
-- =============================================================================

-- Latest prices view
CREATE OR REPLACE VIEW latest_prices AS
SELECT DISTINCT ON (symbol, timeframe) 
    symbol,
    timeframe,
    timestamp,
    open,
    high,
    low,
    close,
    volume,
    adj_close
FROM prices
ORDER BY symbol, timeframe, timestamp DESC;

-- Latest features view
CREATE OR REPLACE VIEW latest_features AS
SELECT DISTINCT ON (symbol, timeframe) 
    symbol,
    timeframe,
    timestamp,
    returns,
    volatility,
    sma_20,
    rsi,
    macd,
    bb_position
FROM features
ORDER BY symbol, timeframe, timestamp DESC;

-- Model performance summary view
CREATE OR REPLACE VIEW model_performance_summary AS
SELECT 
    model_name,
    model_version,
    COUNT(*) as evaluations,
    AVG(mae) as avg_mae,
    AVG(rmse) as avg_rmse,
    AVG(mape) as avg_mape,
    AVG(r2_score) as avg_r2,
    AVG(directional_accuracy) as avg_directional_accuracy,
    MAX(evaluation_end) as last_evaluation
FROM model_metrics
GROUP BY model_name, model_version
ORDER BY avg_mae ASC;

-- =============================================================================
-- Functions and Triggers
-- =============================================================================

-- Function to update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create triggers for updated_at columns
CREATE TRIGGER update_symbols_updated_at BEFORE UPDATE ON symbols
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_prices_updated_at BEFORE UPDATE ON prices
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_features_updated_at BEFORE UPDATE ON features
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_predictions_updated_at BEFORE UPDATE ON predictions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Function to calculate basic statistics
CREATE OR REPLACE FUNCTION calculate_price_stats(
    p_symbol VARCHAR(10),
    p_timeframe VARCHAR(10),
    p_start_date TIMESTAMP WITH TIME ZONE,
    p_end_date TIMESTAMP WITH TIME ZONE
)
RETURNS TABLE(
    avg_price DECIMAL(12, 4),
    min_price DECIMAL(12, 4),
    max_price DECIMAL(12, 4),
    avg_volume BIGINT,
    total_records INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        AVG(close)::DECIMAL(12, 4) as avg_price,
        MIN(low)::DECIMAL(12, 4) as min_price,
        MAX(high)::DECIMAL(12, 4) as max_price,
        AVG(volume)::BIGINT as avg_volume,
        COUNT(*)::INTEGER as total_records
    FROM prices
    WHERE symbol = p_symbol
        AND timeframe = p_timeframe
        AND timestamp BETWEEN p_start_date AND p_end_date;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- Initial Data
-- =============================================================================

-- Insert common stock symbols
INSERT INTO symbols (symbol, name, exchange, sector) VALUES
    ('AAPL', 'Apple Inc.', 'NASDAQ', 'Technology'),
    ('GOOGL', 'Alphabet Inc.', 'NASDAQ', 'Technology'),
    ('MSFT', 'Microsoft Corporation', 'NASDAQ', 'Technology'),
    ('AMZN', 'Amazon.com Inc.', 'NASDAQ', 'Consumer Discretionary'),
    ('TSLA', 'Tesla Inc.', 'NASDAQ', 'Consumer Discretionary'),
    ('NVDA', 'NVIDIA Corporation', 'NASDAQ', 'Technology'),
    ('META', 'Meta Platforms Inc.', 'NASDAQ', 'Technology'),
    ('NFLX', 'Netflix Inc.', 'NASDAQ', 'Communication Services'),
    ('AMD', 'Advanced Micro Devices Inc.', 'NASDAQ', 'Technology'),
    ('INTC', 'Intel Corporation', 'NASDAQ', 'Technology')
ON CONFLICT (symbol) DO NOTHING;

-- =============================================================================
-- Database Maintenance
-- =============================================================================

-- Create a function to clean old data
CREATE OR REPLACE FUNCTION cleanup_old_data()
RETURNS void AS $$
BEGIN
    -- Clean old system logs (keep last 30 days)
    DELETE FROM system_logs 
    WHERE timestamp < CURRENT_TIMESTAMP - INTERVAL '30 days';
    
    -- Clean old data quality checks (keep last 90 days)
    DELETE FROM data_quality_checks 
    WHERE check_timestamp < CURRENT_TIMESTAMP - INTERVAL '90 days';
    
    -- Update statistics
    ANALYZE;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- Permissions and Security
-- =============================================================================

-- Create application user (if not exists)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'stockpred_app') THEN
        CREATE ROLE stockpred_app WITH LOGIN PASSWORD 'change_me_in_production';
    END IF;
END
$$;

-- Grant necessary permissions
GRANT CONNECT ON DATABASE stockpred TO stockpred_app;
GRANT USAGE ON SCHEMA public TO stockpred_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO stockpred_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO stockpred_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO stockpred_app;

-- Grant permissions on future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO stockpred_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO stockpred_app;

-- =============================================================================
-- Comments for Documentation
-- =============================================================================

COMMENT ON TABLE symbols IS 'Master table of stock symbols being tracked';
COMMENT ON TABLE prices IS 'OHLCV price data for all symbols and timeframes';
COMMENT ON TABLE features IS 'Computed technical indicators and derived features';
COMMENT ON TABLE predictions IS 'Model predictions with confidence intervals';
COMMENT ON TABLE model_metrics IS 'Model performance evaluation metrics';
COMMENT ON TABLE data_quality_checks IS 'Data quality validation results';
COMMENT ON TABLE system_logs IS 'System events and operational logs';

COMMENT ON COLUMN prices.adj_close IS 'Adjusted close price accounting for splits and dividends';
COMMENT ON COLUMN features.bb_position IS 'Position within Bollinger Bands (0=lower, 0.5=middle, 1=upper)';
COMMENT ON COLUMN predictions.horizon IS 'Prediction horizon in time units (1=next period)';
COMMENT ON COLUMN model_metrics.directional_accuracy IS 'Percentage of predictions with correct price direction';

-- =============================================================================
-- Schema Version
-- =============================================================================

-- Track schema version for migrations
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    description TEXT,
    applied_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO schema_version (version, description) VALUES 
    (1, 'Initial schema with symbols, prices, features, predictions, and metrics tables')
ON CONFLICT (version) DO NOTHING;

-- =============================================================================
-- End of Schema Creation
-- =============================================================================

-- Vacuum and analyze for optimal performance
VACUUM ANALYZE;

