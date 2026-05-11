from normalize_utils import normalize_str

def test_normalize_str_basic():
    assert normalize_str("Apple") == "apple"
    assert normalize_str("Élève") == "eleve"
    assert normalize_str("Crème Fraîche") == "creme fraiche"

def test_normalize_str_strip():
    assert normalize_str("L'Oréal!", strip_non_alnum=True) == "loreal"
    assert normalize_str("M&M's", strip_non_alnum=True) == "mms"

def test_normalize_str_empty():
    assert normalize_str("") == ""
    assert normalize_str(None) == ""
