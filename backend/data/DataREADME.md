# Data Directory

This directory contains datasets, sample receipts, and utility scripts for the Resser Quanti project.

## File Structure

### Database Files
- **`off_slim.gz`** – MongoDB dump of the Open Food Facts database (compressed)
- **`brands_db.gz`** – MongoDB dump of brand information database (compressed)
- **`mongo-init.sh`** – Docker initialization script to restore MongoDB from the .gz dumps

### Verified Data
- **`table_db.csv`** – Precomputed mapping of receipt ticket names to barcodes. This data has been user-verified and should not be recomputed to avoid redundant work.

### Test Data & Sample Receipts

#### `known_chain/`
Sample receipts organized by retail chain. Used for testing OCR and plastic prediction models.
- **Store-specific receipts**: Organized by chain (Auchan, Biocoop, Carrefour, Intermarché, Lidl, Monoprix, Super U)
  - Multiple angles and formats (PDF, PNG, JPG) for each store to test OCR robustness
- **`generic/`**: Unorganized sample receipts for general testing purposes

#### `SameImage_test_OCR/`
Single product image captured from multiple angles and conditions. Used to benchmark OCR accuracy and visual language model robustness across different:
- Viewing angles (perfect, side, tilted)
- Distance variations (far, close)
- Lighting conditions

#### `image_to_plastic/`
Personal test images for visual language model (VLM) comparison. Used to evaluate different VLM architectures before deploying on large datasets.

## Database Restoration

To restore MongoDB from the dumps in a Docker environment, the `mongo-init.sh` script is executed automatically during container initialization. This loads both the Open Food Facts and brands databases.

## Notes
- All sample receipts should be representative of real-world scanning conditions
- Test data is organized by store chain for easier domain-specific testing
