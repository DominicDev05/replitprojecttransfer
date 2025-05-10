#!/bin/bash
# Reset Token Registry and Restart Pipeline
# This script will reset the token registry database and restart the pipeline

echo "================================================"
echo "TOKEN REGISTRY RESET & PIPELINE RESTART TOOL"
echo "================================================"
echo "This will reset the token registry to discover new tokens"
echo

# Kill any running pipeline processes
echo "Stopping existing pipeline processes..."
pkill -f "python optimized_continuous_pipeline.py"
pkill -f "python unified_discovery_pipeline.py"
sleep 2

# Backup existing token registry
echo "Backing up existing token registry..."
BACKUP_DIR="backup_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"
cp -v data/token_registry.db "$BACKUP_DIR/" 2>/dev/null || echo "No existing registry found"
cp -v token_registry.db "$BACKUP_DIR/" 2>/dev/null || echo "No existing registry in root found"

# Backup discovered tokens
echo "Backing up discovered tokens..."
cp -v data/discovered_tokens.json "$BACKUP_DIR/" 2>/dev/null || echo "No discovered tokens found"
cp -v data/pipeline_stats.json "$BACKUP_DIR/" 2>/dev/null || echo "No pipeline stats found"

# Remove existing registry
echo "Removing existing token registry..."
rm -f data/token_registry.db
rm -f token_registry.db

# Set environment variable for reset
export RESET_TOKEN_REGISTRY=true

# Restart the pipeline
echo "Restarting pipeline with reset registry..."
python unified_discovery_pipeline.py &
echo $! > pipeline.pid

echo
echo "Token registry reset complete!"
echo "Pipeline restarted with reset registry"
echo "Old data backed up to $BACKUP_DIR"
echo
echo "You should start seeing new token discoveries soon"
echo "================================================"