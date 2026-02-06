
- Make test on the new dicitonnary fix camera not working

- If fuzzy treshold is below a certain value it should show the user on the frontend the item name and ask for confirmation (+ an image not mandatory). if not confirmed item it should ask the user to scan the barcode (use lib for barcode scanning) and update the csv file accordingly.

-Improve fuzzy matching (test things we could remove and gain speed on ), add field we can sort like certain categories (fruit, legumes, etc) to speed up fuzzy matching. Can bring smart other ideas.

- Fallback if using cpu instead of gpu (200s per image) use a classic ocr model (tesseract for instance (normal if not working on everything))

- Improve scrapping (extract_from_ocr.py) is unclear and sometimes miss items (réduction for instance)

- Later on we could use the csv file to train a model to predict the item / barcode from the item name on receipt.

- Improve the UI

