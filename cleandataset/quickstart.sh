#!/bin/bash

# ============================================================================
# Quick Start Script for Clean Dataset Tool
# ============================================================================
# This script guides you through the entire workflow:
# 1. Install dependencies
# 2. Create plastic subset
# 3. Start validator UI
# 4. Export cleaned data
#
# Usage: bash quickstart.sh

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}"
echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║         🧹 Clean Dataset Tool - Quick Start Guide                  ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# ============================================================================
# Step 1: Check Python
# ============================================================================

echo -e "\n${YELLOW}Step 1: Checking Python installation...${NC}"
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}✗ Python 3 is not installed${NC}"
    exit 1
fi

PYTHON_VERSION=$(python3 --version)
echo -e "${GREEN}✓ Found $PYTHON_VERSION${NC}"

# ============================================================================
# Step 2: Install Dependencies
# ============================================================================

echo -e "\n${YELLOW}Step 2: Installing Python dependencies...${NC}"
if [ -f "requirements.txt" ]; then
    echo "Installing from requirements.txt..."
    pip install -q -r requirements.txt
    echo -e "${GREEN}✓ Dependencies installed${NC}"
else
    echo -e "${RED}✗ requirements.txt not found${NC}"
    exit 1
fi

# ============================================================================
# Step 3: Check MongoDB
# ============================================================================

echo -e "\n${YELLOW}Step 3: Checking MongoDB connection...${NC}"
MONGO_URI=${MONGO_URI:-"mongodb://localhost:27017/"}
echo "Using MongoDB URI: $MONGO_URI"

python3 -c "
import pymongo
try:
    client = pymongo.MongoClient('$MONGO_URI', serverSelectionTimeoutMS=5000)
    client.admin.command('ping')
    print('✓ MongoDB is running')
except Exception as e:
    print(f'✗ Cannot connect to MongoDB: {e}')
    exit(1)
" || {
    echo -e "${RED}✗ MongoDB connection failed${NC}"
    echo "Make sure MongoDB is running:"
    echo "  docker-compose up -d mongodb"
    exit 1
}
echo -e "${GREEN}✓ MongoDB connection successful${NC}"

# ============================================================================
# Step 4: Create Plastic Subset
# ============================================================================

echo -e "\n${YELLOW}Step 4: Creating plastic subset...${NC}"
echo "This will:"
echo "  • Query packagings_with_weights collection"
echo "  • Filter for items with plastic packaging"
echo "  • Create packagings_with_weights_plastic collection"
echo ""

# Check whether a plastic subset already exists to support resume workflows.
EXISTING_PLASTIC_COUNT=$(python3 - <<PY
import os
import pymongo

uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
try:
    client = pymongo.MongoClient(uri, serverSelectionTimeoutMS=5000)
    db = client["off"]
    count = db["packagings_with_weights_plastic"].count_documents({})
    print(count)
except Exception:
    print("unknown")
PY
)

if [[ "$EXISTING_PLASTIC_COUNT" =~ ^[0-9]+$ ]] && [ "$EXISTING_PLASTIC_COUNT" -gt 0 ]; then
    echo -e "${GREEN}✓ Existing plastic subset detected: $EXISTING_PLASTIC_COUNT documents${NC}"
    read -p "Recreate subset from scratch? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        python3 create_plastic_subset.py
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✓ Plastic subset recreated${NC}"
        else
            echo -e "${RED}✗ Failed to create plastic subset${NC}"
            exit 1
        fi
    else
        echo "Keeping existing subset (resume mode)."
    fi
else
    read -p "No existing subset found. Create it now? (Y/n) " -n 1 -r
    echo
    if [[ -z "$REPLY" || $REPLY =~ ^[Yy]$ ]]; then
        python3 create_plastic_subset.py
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✓ Plastic subset created${NC}"
        else
            echo -e "${RED}✗ Failed to create plastic subset${NC}"
            exit 1
        fi
    else
        echo "Skipped"
    fi
fi

# ============================================================================
# Step 5: Start Validator UI
# ============================================================================

echo -e "\n${YELLOW}Step 5: Starting Validator UI...${NC}"
PORT=${PORT:-5000}
echo "Flask server will run on: http://localhost:$PORT"
echo ""
echo "In the validator:"
echo "  • Review product information"
echo "  • Verify image and weight coherency"
echo "  • Click KEEP to validate or DUMP to reject"
echo "  • Items in 'final_dataset/' will be your cleaned data"
echo ""
read -p "Start validator UI? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo -e "${GREEN}Starting Flask server...${NC}"
    python3 validator_ui.py
else
    echo "Skipped"
fi

# ============================================================================
# Step 6: Export Data
# ============================================================================

echo -e "\n${YELLOW}Step 6: Export cleaned data${NC}"
echo "Available formats: JSON, CSV"
echo ""
read -p "Export cleaned data? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Choose format:"
    echo "  1) JSON Lines (for training/processing)"
    echo "  2) CSV (for spreadsheets/analysis)"
    echo "  3) Statistics only"
    read -p "Choice (1-3): " choice
    
    case $choice in
        1)
            OUTPUT="cleaned_data.jsonl"
            python3 export_cleaned_data.py --format json --output "$OUTPUT"
            echo -e "${GREEN}✓ Data exported to $OUTPUT${NC}"
            ;;
        2)
            OUTPUT="cleaned_data.csv"
            python3 export_cleaned_data.py --format csv --output "$OUTPUT"
            echo -e "${GREEN}✓ Data exported to $OUTPUT${NC}"
            ;;
        3)
            python3 export_cleaned_data.py --stats
            ;;
        *)
            echo "Invalid choice"
            ;;
    esac
fi

# ============================================================================
# Final Summary
# ============================================================================

echo -e "\n${BLUE}"
echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                      ✓ Setup Complete!                           ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

echo -e "\n${GREEN}Quick reference:${NC}"
echo ""
echo "Create plastic subset:"
echo "  python3 create_plastic_subset.py"
echo ""
echo "Run validator UI:"
echo "  python3 validator_ui.py"
echo "  (then open http://localhost:5000 in your browser)"
echo ""
echo "Show statistics:"
echo "  python3 export_cleaned_data.py --stats"
echo ""
echo "Export data:"
echo "  python3 export_cleaned_data.py --format json --output data.jsonl"
echo "  python3 export_cleaned_data.py --format csv --output data.csv"
echo ""
echo "View sample items:"
echo "  python3 export_cleaned_data.py --sample 10"
echo ""
echo -e "${BLUE}For detailed documentation, see: README.md${NC}"
echo ""
