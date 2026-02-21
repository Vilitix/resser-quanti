#!/bin/bash
set -e

echo "Restoring database from /mongo_dump/off_slim.gz..."

# Restore OFF Slim
if [ -f "/mongo_dump/off_slim.gz" ]; then
    echo "Restoring OFF slim..."
    mongorestore --gzip --archive=/mongo_dump/off_slim.gz
else
    echo "OFF dump not found!"
fi

# Restore Brands DB
if [ -f "/mongo_dump/brands_db.gz" ]; then
    echo "Restoring Brands DB..."
    mongorestore --gzip --archive=/mongo_dump/brands_db.gz
else
    echo "Brands DB dump not found!"
fi
