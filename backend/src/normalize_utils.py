"""
Shared text normalization utilities.
Used by fuzzy_search, brand_lookup, and any other module needing
accent-removal / lowercase normalization.
"""
import unicodedata
import re


def normalize_str(s: str, strip_non_alnum: bool = False) -> str:
    """
    Normalizes a string by removing accents and converting to lowercase.

    Args:
        s: Input string.
        strip_non_alnum: If True, also removes non-alphanumeric characters
                         (useful for brand matching). Default False.

    Returns:
        Normalized string.
    """
    if not s:
        return ""
    # Decompose into base chars + combining marks, keep only base chars
    normform = unicodedata.normalize("NFKD", s)
    result = "".join(c for c in normform if not unicodedata.combining(c)).lower()
    if strip_non_alnum:
        result = re.sub(r"[^a-z0-9\s]", "", result)
    return result.strip()
