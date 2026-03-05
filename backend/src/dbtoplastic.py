import pymongo
import os
import re

# Module-level client singleton — MongoClient is thread-safe and connection-pooled.
_mongo_client = None

def _get_client() -> pymongo.MongoClient:
    global _mongo_client
    if _mongo_client is None:
        mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
        _mongo_client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
    return _mongo_client

def get_plastic_info(product_code: str) -> dict:
    """
    Given a product barcode, returns information about the plastics used
    in its packaging from the 'off' MongoDB database.
    """
    try:
        client = _get_client()
        db = client["off"]
        collection = db["products"]
        client.admin.command("ping")  # fast connection liveness check
    except Exception as e:
        return {"error": f"Connection failed: {e}"}

    # Find the product by its code
    product = collection.find_one({"code": product_code})

    if not product:
        return {"error": "Product not found"}



    # Define common plastic indicators in material tags
    plastic_indicators = [
        "plastic", "polyethylene", "polypropylene", "polystyrene", "pvc", "pet", "hdpe", "ldpe",
        "pe-hd", "pe-ld", "pp", "ps", "pete", "pa", "pve", "polycarbonate"
    ]

    plastic_details = []
    total_plastic_units = 0
    total_plastic_weight = 0.0
    
    # Process the 'packagings' array if it exists
    packagings = product.get("packagings", [])
    
    for p in packagings:
        material = p.get("material", "").lower()
        
        # Check if the material is plastic
        is_plastic = any(indicator in material for indicator in plastic_indicators)
        
        if is_plastic:
            shape = p.get("shape", "unknown")
            # Clean up the shape/material strings (e.g., 'en:bottle' -> 'bottle')
            clean_shape = shape.replace("en:", "").replace("fr:", "")
            clean_material = material.replace("en:", "").replace("fr:", "")
            
            num_units = p.get("number_of_units", 1)
            weight = p.get("weight_measured") or p.get("weight")
            
            # If weight is missing, try to estimate from quantity if it's weight-based? 
            # Usually weight_measured is the best source.
            
            component_info = {
                "material": clean_material,
                "shape": clean_shape,
                "number_of_units": num_units,
                "weight": weight
            }
            plastic_details.append(component_info)
            
            try:
                total_plastic_units += int(num_units)
            except:
                total_plastic_units += 1
                
            if weight:
                try:
                    total_plastic_weight += float(weight)
                except:
                    pass

    # If we didn't get a weight from individual components, check summary fields
    if total_plastic_weight == 0:
        pk_materials = product.get("packagings_materials", {})
        # Check for specific 'en:plastic' weight or 'all' if everything is plastic
        plastic_summary = pk_materials.get("en:plastic") or pk_materials.get("all")
        if plastic_summary and isinstance(plastic_summary, dict):
            total_plastic_weight = plastic_summary.get("weight", 0.0)

    # Optional: logic to check fallback fields if 'packagings' is empty
    if not plastic_details:
        materials_tags = product.get("packaging_materials_tags", [])
        for tag in materials_tags:
            tag_low = tag.lower()
            if any(indicator in tag_low for indicator in plastic_indicators):
                plastic_details.append({
                    "material": tag_low.replace("en:", ""),
                    "shape": "general",
                    "number_of_units": 1,
                    "weight": None
                })

    return {
        "product_name": product.get("product_name_fr") or product.get("product_name", "Unknown"),
        "code": product_code,
        "has_plastic": len(plastic_details) > 0,
        "plastic_count": total_plastic_units,
        "total_plastic_weight": total_plastic_weight,
        "details": plastic_details
    }

if __name__ == "__main__":
    # Test with the code provided by the user
    test_code = '3274080005003' 
    # test_code = '3017620422003' # Typical plastic code if you have one
    
    print(f"Analyzing product: {test_code}")
    info = get_plastic_info(test_code)
    import json
    print(json.dumps(info, indent=2, ensure_ascii=False))
