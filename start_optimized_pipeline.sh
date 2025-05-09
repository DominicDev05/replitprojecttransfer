#!/bin/bash
# Start Optimized Pipeline
# This script manages the optimized token discovery pipeline

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Data directory
DATA_DIR="data"
mkdir -p "$DATA_DIR"

# Log file
LOG_FILE="pipeline.log"

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: python3 is not installed or not in PATH${NC}"
    exit 1
fi

# Check if required modules are available
check_modules() {
    echo -e "${YELLOW}Checking required modules...${NC}"
    python3 -c "
import sys
required = ['aiohttp', 'asyncio', 'json', 'logging', 'sqlite3']
missing = []
for module in required:
    try:
        __import__(module)
    except ImportError:
        missing.append(module)
if missing:
    print('Missing modules: ' + ', '.join(missing))
    sys.exit(1)
else:
    print('All required modules are available')
"
    if [ $? -ne 0 ]; then
        echo -e "${RED}Error: Missing required modules${NC}"
        echo -e "${YELLOW}Please install them with: pip install aiohttp${NC}"
        exit 1
    fi
}

# Check if required files exist
check_files() {
    echo -e "${YELLOW}Checking required files...${NC}"
    REQUIRED_FILES=("optimized_pipeline.py" "run_optimized_pipeline.py" "fixed_solscan_api.py" "updated_birdeye_api.py" "streaming_jupiter_processor.py" "pipeline_integration_fix.py")
    
    for file in "${REQUIRED_FILES[@]}"; do
        if [ ! -f "$file" ]; then
            echo -e "${RED}Error: Required file $file not found${NC}"
            exit 1
        fi
    done
    
    echo -e "${GREEN}All required files found${NC}"
}

# Start the pipeline
start_pipeline() {
    echo -e "${YELLOW}Starting optimized pipeline...${NC}"
    python3 run_optimized_pipeline.py --start
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}Pipeline started successfully${NC}"
        echo -e "${YELLOW}To check status: ./start_optimized_pipeline.sh status${NC}"
        echo -e "${YELLOW}To stop: ./start_optimized_pipeline.sh stop${NC}"
    else
        echo -e "${RED}Failed to start pipeline${NC}"
        exit 1
    fi
}

# Stop the pipeline
stop_pipeline() {
    echo -e "${YELLOW}Stopping optimized pipeline...${NC}"
    python3 run_optimized_pipeline.py --stop
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}Pipeline stopped successfully${NC}"
    else
        echo -e "${RED}Failed to stop pipeline${NC}"
        exit 1
    fi
}

# Get pipeline status
get_status() {
    echo -e "${YELLOW}Getting pipeline status...${NC}"
    python3 run_optimized_pipeline.py --status
}

# Show help
show_help() {
    echo -e "${YELLOW}Optimized Token Discovery Pipeline${NC}"
    echo ""
    echo -e "${GREEN}Usage:${NC}"
    echo "  $0 [command]"
    echo ""
    echo -e "${GREEN}Commands:${NC}"
    echo "  start   - Start the pipeline"
    echo "  stop    - Stop the pipeline"
    echo "  status  - Check pipeline status"
    echo "  help    - Show this help message"
    echo ""
}

# Check command line arguments
if [ $# -eq 0 ]; then
    show_help
    exit 0
fi

# Process command
case "$1" in
    start)
        check_modules
        check_files
        start_pipeline
        ;;
    stop)
        stop_pipeline
        ;;
    status)
        get_status
        ;;
    help)
        show_help
        ;;
    *)
        echo -e "${RED}Unknown command: $1${NC}"
        show_help
        exit 1
        ;;
esac

exit 0