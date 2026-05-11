from brand_lookup import normalize_str

def test_brand_lookup_normalize_str():
    assert normalize_str("L'Oréal!") == "loreal"
    assert normalize_str("M&M's") == "mms"
    assert normalize_str("Herta ") == "herta"
