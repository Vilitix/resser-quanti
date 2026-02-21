- add field we can sort like certain categories (fruit, legumes, etc) to speed up fuzzy matching. Can bring smart other ideas.
- Later on we could use the csv file to train a model to predict the item / barcode from the item name on receipt.
- Improve the UI
- Add image visualization when user tells us it is not the right item (because now we can click link but image without clicking from OFF should be feasable and important)
- Do a image to plastic (fill field in item structure in graphpipeline ) use YOLO ... 
- Add in the website a thing so user can add image if can t take from open food fact or not enough good image from open food fact
- improve pre processing of ocr output (take out useless lines but llm should still be able to find the lines of article (so maybe let price))
-improve time of computation try tiny llm ... make benchmarks
- make something to update off db plastic informations (the one we have in local)
- make cleanocr that clean useless line well known in receipts (like total, tva, date, etc)
- run tests to solidify the code
- improve langgraph graph (refactor pipeline ... )
- do a Brand db 
- take out llm for brand finding and abreviations

db.products.aggregate([
  {$match: {brands: {$exists: true, $ne: null}}},
  {$unwind: "$brands"},
  {$group: {_id: "$brands", count: {$sum: 1}}},
  {$match: {count: {$gte: 10}}},
  {$project: {name: "$_id", count: 1, _id: 0}},
  {$merge: {db: "brands_db", coll: "brands"}}
]).toArray()