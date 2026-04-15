# config.example.py
# ==============================================================================
# Configuration template for cleandataset tools
# Copy this to config.py and customize for your setup
# ==============================================================================

# ============================================================================
# MongoDB Configuration
# ============================================================================

# MongoDB connection URI
# Examples:
#   - Local: "mongodb://localhost:27017/"
#   - Docker: "mongodb://mongodb:27017/"  (when running in Docker)
#   - Atlas: "mongodb+srv://user:password@cluster.mongodb.net/"
MONGO_URI = "mongodb://localhost:27017/"

# Database name in MongoDB
DB_NAME = "off"

# Collection names
COLLECTION_SOURCE = "packagings_with_weights"  # Original collection (untouched)
COLLECTION_SOURCE_PLASTIC = "packagings_with_weights_plastic"  # Filtered subset
COLLECTION_TARGET = "packagings_with_weights_cleaned"  # Validated items

# ============================================================================
# Plastic Detection Configuration
# ============================================================================

# Indicators that identify a material as plastic
# These are used in create_plastic_subset.py
PLASTIC_INDICATORS = [
    "plastic",
    "polyethylene",
    "polypropylene",
    "polystyrene",
    "pvc",
    "pet",
    "hdpe",
    "ldpe",
    "pe-hd",
    "pe-ld",
    "pp",
    "ps",
    "pete",
    "pa",
    "pve",
    "polycarbonate",
    "rpet",
]

# Materials to exclude (even if plastic indicator is found)
# This handles multi-material type tags
PLASTIC_EXCLUSIONS = [
    "bricks",
    "metal",
    "cardboard",
    "paper",
]

# ============================================================================
# Validator UI Configuration
# ============================================================================

# Flask server config
FLASK_HOST = "0.0.0.0"  # 0.0.0.0 = accessible from network
FLASK_PORT = 5000
FLASK_DEBUG = True

# UI settings
ITEMS_PER_PAGE = 1  # Load one item at a time
IMAGE_MAX_RETRIES = 5  # Number of S3 image URLs to try

# ============================================================================
# AWS S3 Configuration
# ============================================================================

# Open Food Facts public S3 bucket (no credentials needed)
AWS_REGION = "us-east-1"
S3_BUCKET = "openfoodfacts-images"
S3_BUCKET_REGION = "us-east-1"

# S3 paths
# Open Food Facts commonly stores images at:
# data/327/016/087/2893/2893/{image_number}.jpg
S3_IMAGE_PATH_PREFIX = "data"
S3_MAX_IMAGES_PER_BARCODE = 6  # Try images 0-5

# ============================================================================
# Data Directory Configuration
# ============================================================================

# Base directory for all data storage (relative to script location)
BASE_DATA_DIR = "data"

# Subdirectories (created automatically)
FINAL_DATASET_DIR = "final_dataset"  # Where validated images are saved
PROCESSED_ITEMS_FILE = "processed_items.json"  # Tracking file

# ============================================================================
# Processing Configuration
# ============================================================================

# Batch size for MongoDB operations
BATCH_SIZE = 1000

# Progress reporting frequency (every N items)
PROGRESS_INTERVAL = 10000

# Timeouts
MONGO_TIMEOUT_MS = 5000  # MongoDB connection timeout
S3_IMAGE_TIMEOUT_SECONDS = 3  # AWS S3 image download timeout
OFF_API_TIMEOUT_SECONDS = 5  # Open Food Facts product API timeout

# ============================================================================
# Export Configuration
# ============================================================================

# CSV export settings
CSV_FLATTEN_DEPTH = 2  # How deep to flatten nested structures
CSV_MAX_LIST_ITEMS = 10  # Max items in list before truncation
CSV_MAX_STRING_LENGTH = 500  # Truncate long strings

# JSON export settings
JSON_PRETTY_PRINT = False  # Pretty print JSON (larger file size)

# ============================================================================
# Validation Rules
# ============================================================================

# Minimum required fields in a product for validation
REQUIRED_FIELDS = [
    "product_name",
    "barcode",
    "packagings",
]

# Fields to include in cleaned dataset export
EXPORT_FIELDS = [
    "_id",
    "product_name",
    "product_name_fr",
    "brands",
    "categories",
    "barcode",
    "code",
    "quantity",
    "packagings",
    "packaging_materials_tags",
    "validation_date",
    "validated",
]

# ============================================================================
# Logging Configuration
# ============================================================================

LOG_LEVEL = "INFO"  # DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_FILE = "cleandataset.log"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# ============================================================================
# Feature Detection Configuration
# ============================================================================

# Fields to search for plastic materials
MATERIAL_SEARCH_FIELDS = [
    "packagings.material",
    "packaging_materials_tags",
]

# Weight field names to search (in order of preference)
WEIGHT_FIELD_NAMES = [
    "weight_measured",
    "weight",
    "weight_g",
    "mass",
]

# ============================================================================
# UI Translation Configuration (experimental)
# ============================================================================

# Language for UI messages
# Supported: "en", "fr"
UI_LANGUAGE = "en"

# Custom labels
LABELS = {
    "en": {
        "keep": "✓ KEEP",
        "dump": "✗ DUMP",
        "next": "Load Next Item",
        "kept": "Kept",
        "dumped": "Dumped",
        "processed": "Total Processed",
        "available": "Available",
    },
    "fr": {
        "keep": "✓ GARDER",
        "dump": "✗ REJETER",
        "next": "Élément Suivant",
        "kept": "Gardés",
        "dumped": "Rejetés",
        "processed": "Total Traité",
        "available": "Disponible",
    }
}
