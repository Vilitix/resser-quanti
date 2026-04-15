# Clean Dataset Tool

A comprehensive workflow for creating a validated, clean dataset of plastic packaging items from the Open Food Facts database. This tool filters items with plastic, validates them manually, and builds a curated dataset with verified weight information and images.

## Overview

The workflow consists of two main steps:

### Step 1: Create Plastic Subset
Filter the main `packagings_with_weights` MongoDB collection to extract only items with plastic packaging, storing them in a new collection.

### Step 2: Interactive Validator UI
A web-based interface for manually validating plastic items by:
- Viewing product information (name, brands, categories)
- Downloading packaging images from AWS S3
- Verifying weight coherency
- Keeping or dumping each item
- Building a clean, validated dataset

## Directory Structure

```
cleandataset/
├── create_plastic_subset.py      # Step 1: Create filtered DB
├── validator_ui.py               # Step 2: Run validation UI
├── requirements.txt              # Python dependencies
├── README.md                      # This file
├── data/
│   ├── final_dataset/           # Downloaded images saved here
│   └── processed_items.json     # Tracking of processed items
└── templates/
    └── validator.html           # Auto-generated web UI
```

## Installation

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Ensure MongoDB is running:**
   ```bash
   # Either locally or via Docker
   docker-compose up -d mongodb
   ```

3. **Verify MongoDB connection:**
   ```bash
   # Check your MONGO_URI environment variable
   echo $MONGO_URI
   # Default: mongodb://localhost:27017/
   ```

## Usage

### Step 1: Create the Plastic Subset

This command filters the `packagings_with_weights` collection and creates a new `packagings_with_weights_plastic` collection containing only items with plastic packaging.

```bash
python create_plastic_subset.py
```

**What it does:**
- Connects to MongoDB
- Queries all documents from `packagings_with_weights`
- Filters items that have plastic materials in their packaging
- Inserts filtered results into `packagings_with_weights_plastic`
- Creates indexes for efficient querying
- Displays statistics about the filtering

**Example output:**
```
======================================================================
✓ Successfully created plastic subset
  Total source documents: 150,000
  Documents with plastic: 85,432
  Percentage: 56.9%
  Target collection: packagings_with_weights_plastic
======================================================================
```

### Step 2: Run the Interactive Validator

After creating the plastic subset, launch the web-based validation interface:

```bash
python validator_ui.py
```

Then open your browser to: **http://localhost:5000**

#### Validator UI Features

**Left Panel - Product Image:**
- Downloads and displays the product packaging image from AWS S3
- Uses the barcode to locate the image
- Falls back to "No image available" if not found

**Right Panel - Product Details:**
- **Product Name:** Name in French or English
- **Brands:** Product brands
- **Barcode:** EAN/UPC code
- **Quantity:** Product quantity/size
- **Packaging Details:**
  - Material (e.g., PET, polystyrene)
  - Weight (measured weight in grams)
  - Shape (bottle, box, etc.)

**Controls:**
- **KEEP:** Validates the item, saves to `packagings_with_weights_cleaned` collection and stores the image in `final_dataset/`
- **DUMP:** Rejects the item (not saved to cleaned dataset)
- **Load Next Item:** Fetches the next unprocessed random item

**Statistics:**
- **Kept:** Number of items validated and kept
- **Dumped:** Number of items rejected
- **Total Processed:** Sum of kept and dumped
- **Available:** Total items in the plastic subset waiting for validation

#### Workflow

1. Start the validator UI
2. Review the product information and image
3. Verify that the weight information makes sense
4. Click **KEEP** if coherent, or **DUMP** if not
5. The item is recorded and the next item is loaded
6. Repeat until you've validated all desired items

#### Data Flow

When you click **KEEP:**
1. ✓ Product document saved to `packagings_with_weights_cleaned` collection with validation metadata
2. ✓ Image downloaded from AWS S3 saved as `final_dataset/{barcode}.jpg`
3. ✓ Item ID recorded in `data/processed_items.json`

When you click **DUMP:**
1. ✗ Item ID recorded in `data/processed_items.json`
2. Nothing saved to cleaned dataset

#### Resuming Validation

If you stop and restart the validator:
- Previously processed items (both kept and dumped) are **skipped** automatically
- The system reads from `data/processed_items.json` to track progress
- You can validate more items without re-processing previous ones
- Statistics are preserved across sessions

## MongoDB Collections

### Input Collections
- **packagings_with_weights:** Original source collection (untouched)
- **packagings_with_weights_plastic:** Filtered subset with only plastic items (created by step 1)

### Output Collections
- **packagings_with_weights_cleaned:** Validated items with `validated: true` and `validation_date` timestamp fields

## Data Directory

```
data/
├── final_dataset/               # Downloaded product images
│   ├── 3017760000000.jpg       # Image named by barcode
│   ├── 3017760000001.jpg
│   └── ...
└── processed_items.json         # Processed item tracking
    {
        "kept": ["id1", "id2", ...],
        "dumped": ["id3", "id4", ...],
        "current_id": "id_being_viewed"
    }
```

## Environment Variables

You can customize behavior using environment variables:

```bash
# MongoDB connection
export MONGO_URI="mongodb://localhost:27017/"

# Flask server port (default: 5000)
export PORT=5000

# AWS region (default: us-east-1)
export AWS_REGION="us-east-1"
```

## Plastic Detection Logic

The tool identifies plastic items by looking for plastic indicators in:

1. **Packaging Materials:** Direct material strings (e.g., "PET", "polystyrene")
2. **Packaging Tags:** Material tags from the Open Food Facts database
3. **Plastic Indicators:**
   - plastic, polyethylene, polypropylene, polystyrene
   - PVC, PET, HDPE, LDPE
   - PE-HD, PE-LD, PP, PS
   - PETE, PA, PVE, polycarbonate, RPET

The detection **excludes** multi-material items that mention non-plastic materials (e.g., "metal", "cardboard") unless they also have a specific plastic identifier.

## AWS S3 Image Retrieval

Images are downloaded from the Open Food Facts public S3 bucket:
- **Bucket:** `openfoodfacts-images`
- **Path:** `s3://openfoodfacts-images/data/{barcode}/{image_number}.jpg`
- **Region:** us-east-1
- **Access:** Public (no credentials required)

The tool tries image numbers 0-5 and uses the first available image.

## Troubleshooting

### No items loading in validator
- Check MongoDB connection: `python -c "import pymongo; pymongo.MongoClient('mongodb://localhost:27017/').admin.command('ping')"`
- Verify plastic subset exists: Run `create_plastic_subset.py` first
- Check that the plastic subset has items: `mongosh` → `db.packagings_with_weights_plastic.count()`

### Images not downloading
- Verify AWS S3 connectivity: Can you reach `https://openfoodfacts-images.s3.amazonaws.com/data/` in your browser?
- Check barcode field: Some items may not have barcodes
- Check AWS region settings

### Port already in use
- Change the port: `export PORT=5001` and reload

### MongoDB connection errors
- Ensure MongoDB is running: `docker ps | grep mongodb` or `ps aux | grep mongod`
- Check MONGO_URI: `echo $MONGO_URI`
- Try default connection: `unset MONGO_URI && python validator_ui.py`

## Performance Notes

- **First run:** Creating the plastic subset scans all items (may take several minutes depending on DB size)
- **Validator loading:** Each item loads sequentially; image download can take 1-2 seconds
- **Batch processing:** Items are retrieved as needed; the UI stays responsive
- **Scaling:** For large datasets, consider:
  - Running multiple validator instances with different ports
  - Increasing MongoDB batch sizes
  - Using MongoDB replication for better read performance

## Example Workflow Session

```bash
# Terminal 1: Create plastic subset
cd /home/arthur/Desktop/resser-quanti/cleandataset
python create_plastic_subset.py

# Output: Created plastic subset with ~85k items

# Terminal 2: Start validator UI
python validator_ui.py
# Output: Flask server running on http://localhost:5000

# Browser: Open http://localhost:5000
# - Review products
# - Click KEEP/DUMP for each item
# - Monitor stats at the top

# After session: Check the results
ls -lh data/final_dataset/ | head -20  # View saved images
python -c "import json; print(json.load(open('data/processed_items.json'))['kept'][:5])"
```

## Database Inspection

```bash
# Connect to MongoDB
mongosh

# Switch to OFF database
use off

# Check collections
show collections

# Count items in plastic subset
db.packagings_with_weights_plastic.countDocuments()

# Count validated items
db.packagings_with_weights_cleaned.countDocuments()

# Sample a validated item
db.packagings_with_weights_cleaned.findOne()
```

## Next Steps

After building your cleaned dataset, you can:

1. **Export for training:** Query `packagings_with_weights_cleaned` for training data
2. **Analyze validated items:** Compare with original dataset
3. **Fine-tune plastic detection:** Use validated data to improve detection logic
4. **Build models:** Use images + metadata for machine learning
5. **Extend validation:** Add more validators to process more items in parallel

## License

This tool is part of the Resser Quanti project and uses the Open Food Facts database.

## Support

For issues or questions:
1. Check the Troubleshooting section above
2. Review MongoDB logs: `docker logs mongodb`
3. Check Flask logs in the terminal where you ran `python validator_ui.py`
