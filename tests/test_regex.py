\
import re
from nid_ocr.field_patterns import REGEX

def test_dob_regex_compiles():
    re.compile(REGEX["dob"])

def test_nid_regex_compiles():
    re.compile(REGEX["nid"])

def test_dob_matches_examples():
    s = "DOB 08 Jul 1982 and also 08/07/1982"
    assert re.search(REGEX["dob"], s)

def test_nid_matches_examples():
    s = "NID No 731 139 6647"
    m = re.search(REGEX["nid"], s.replace(" ", ""))
    assert m
