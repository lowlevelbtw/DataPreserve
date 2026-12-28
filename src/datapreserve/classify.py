"""Text-only heuristic patterns; never infer spreadsheet provenance."""
from __future__ import annotations
import re
from .contract import decimals_equivalent
_UNSIGNED = re.compile(r"[0-9]+", re.ASCII)
_INTEGER = re.compile(r"[+-]?[0-9]+", re.ASCII)
_EXPONENT = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)[eE][+-]?[0-9]+", re.ASCII)
_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
# Textual date-like spellings, not calendar validity or locale inference.
_DATE = re.compile(
    rf"(?:[0-9]{{1,2}}[/\-][0-9]{{1,2}}|"
    rf"[0-9]{{4}}-[0-9]{{1,2}}-[0-9]{{1,2}}|[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}|"
    rf"[0-9]{{1,2}}/[0-9]{{1,2}}/(?:[0-9]{{2}}|[0-9]{{4}})|"
    rf"[0-9]{{1,2}}-[0-9]{{1,2}}-(?:[0-9]{{2}}|[0-9]{{4}})|"
    rf"{_MONTH}[0-9]{{1,2}}|[0-9]{{1,2}}-{_MONTH})", re.ASCII | re.IGNORECASE,
)
_FORMULA_MARKERS = frozenset("=+-@\t\r\n＝＋－＠")
# Same character classes as control_character(); a C-level search avoids a
# Python function call for every ordinary character in long clean text.
_CONTROL_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")

def leading_zero(value: str) -> bool:
    return len(value) >= 2 and value.startswith("0") and _UNSIGNED.fullmatch(value) is not None

def long_number(value: str) -> bool:
    return _INTEGER.fullmatch(value) is not None and len(value.lstrip("+-").lstrip("0")) >= 16

def exponent_shape(value: str) -> bool:
    return _EXPONENT.fullmatch(value) is not None

def date_shape(value: str) -> bool:
    return _DATE.fullmatch(value) is not None

def formula_shape(value: str) -> bool:
    return bool(value and (value[0] in _FORMULA_MARKERS or value.lstrip(" ")[:1] in _FORMULA_MARKERS or value.lstrip(" \t")[:1] in _FORMULA_MARKERS))

def control_character(ch: str) -> bool:
    c = ord(ch)
    return ((c < 32 and ch not in "\t\r\n") or 0x7F <= c <= 0x9F
            or c in (0x061C,0x200E,0x200F) or 0x202A <= c <= 0x202E or 0x2066 <= c <= 0x2069)

def risk_codes(value: str) -> tuple[str,...]:
    result = [code for code,test in (("SCAN_LEADING_ZERO",leading_zero),
              ("SCAN_LONG_NUMBER",long_number),("SCAN_SCI_NOTATION",exponent_shape),
              ("SCAN_DATE_LIKE",date_shape),("SCAN_FORMULA",formula_shape)) if test(value)]
    if "\ufffd" in value:
        result.append("SCAN_REPLACEMENT")
    if _CONTROL_PATTERN.search(value) is not None:
        result.append("SCAN_CONTROL")
    return tuple(result)

def cause_tags(old: str,new: str,*,max_numeric_chars: int=128) -> tuple[str,...]:
    if old==new:
        return ()
    tags=[]
    if leading_zero(old) and new==(old.lstrip("0") or "0"):
        tags.append("LEADING_ZERO_LOSS")
    if (len(old)==len(new)>=16 and _UNSIGNED.fullmatch(old) and _UNSIGNED.fullmatch(new)
        and old[:15]==new[:15] and any(c!="0" for c in old[15:]) and all(c=="0" for c in new[15:])):
        tags.append("PRECISION_LOSS_PATTERN")
    if decimals_equivalent(old,new,max_chars=max_numeric_chars):
        tags.append("DECIMAL_REPRESENTATION")
    old_exponent, new_exponent = exponent_shape(old), exponent_shape(new)
    if old_exponent != new_exponent:
        tags.append("SCI_NOTATION_SHAPE_CHANGED")
    elif old_exponent and new_exponent:
        # Both representations are exponent-shaped. The exact text changed;
        # this is not evidence of equivalent numbers or spreadsheet provenance.
        tags.append("SCI_NOTATION_TEXT_CHANGED")
    if date_shape(old) or date_shape(new):
        tags.append("DATE_LIKE_CHANGE")
    if "\ufffd" in new and "\ufffd" not in old:
        tags.append("REPLACEMENT_APPEARED")
    return tuple(tags or ["UNCLASSIFIED"])
