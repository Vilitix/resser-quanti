"""
ReceiptItem data model used in the receipt processing pipeline.

Moved out of pipelinellm.py so any module can import it without
triggering the heavy LLM dependency chain.
"""
from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any


@dataclass
class ReceiptItem:
    raw_line: str
    normalized_name: str
    brand: Optional[str] = None
    quantity: int = 1
    category: Optional[str] = None

    # Enrichment fields (populated by downstream pipeline nodes)
    barcode: Optional[str] = None
    db_name: Optional[str] = None
    source: Optional[str] = None      # "mapping" | "fuzzy"
    plastic_info: Optional[Dict[str, Any]] = None
    is_bulk: bool = False
    estimated_plastic_weight: Optional[float] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        if isinstance(d.get("brand"), list):
            d["brand"] = ", ".join(d["brand"])
        return d

    def to_frontend_dict(self) -> dict:
        """Returns the shape expected by the React frontend (ReceiptDetails.jsx)."""
        brand_val = self.brand
        if isinstance(brand_val, list):
            brand_val = ", ".join(brand_val)

        return {
            "raw_line": self.raw_line,
            "ocr_name": self.normalized_name,
            "brand": brand_val,
            "quantity": self.quantity,
            "category": self.category,
            "code": self.barcode,
            "db_name": self.db_name,
            "plastic_info": self.plastic_info,
            "source": self.source or ("mapping" if self.barcode else "fuzzy"),
            "is_bulk": self.is_bulk,
            "estimated_plastic_weight": self.estimated_plastic_weight,
        }
