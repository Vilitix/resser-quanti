#!/bin/bash
set -e

echo "Restoring database from /mongo_dump/off_slim.gz..."

# Check if the dump exists
if [ -f "/mongo_dump/off_slim.gz" ]; then
    # Restore the gzip archive
    # Assuming the archive was created with mongodump --archive --gzip
    mongorestore --gzip --archive=/mongo_dump/off_slim.gz
    echo "Restore complete."
else
    echo "Dump file /mongo_dump/off_slim.gz not found!"
fi
