"""Strict byte decoding and BOM handling for DataPreserve."""

from __future__ import annotations

from .model import DecodedText, DecodingError

_UTF32_LE_BOM = b"\xff\xfe\x00\x00"
_UTF32_BE_BOM = b"\x00\x00\xfe\xff"
_UTF8_BOM = b"\xef\xbb\xbf"
_UTF16_LE_BOM = b"\xff\xfe"
_UTF16_BE_BOM = b"\xfe\xff"

_ENCODING_ALIASES: dict[str, str] = {
    "utf-8": "utf-8",
    "utf8": "utf-8",
    "utf-16-le": "utf-16-le",
    "utf16le": "utf-16-le",
    "utf-16le": "utf-16-le",
    "utf-16-be": "utf-16-be",
    "utf16be": "utf-16-be",
    "utf-16be": "utf-16-be",
    "windows-1252": "windows-1252",
    "cp1252": "windows-1252",
}

_UNSUPPORTED_UTF32 = {"utf-32", "utf32", "utf-32-le", "utf32le", "utf-32-be", "utf32be"}


def normalize_encoding_name(encoding: str) -> str:
    """Validate and canonicalize an explicitly requested encoding name."""
    norm = encoding.strip().lower().replace("_", "-")
    if norm in _UNSUPPORTED_UTF32:
        raise DecodingError("unsupported_encoding_utf32", "UTF-32 is not supported.")
    if norm in ("utf-16", "utf16"):
        raise DecodingError(
            "ambiguous_utf16_encoding",
            "Specify explicit 'utf-16-le' or 'utf-16-be' (or omit encoding for BOM detection).",
        )
    if norm not in _ENCODING_ALIASES:
        raise DecodingError("unsupported_encoding", "Unsupported encoding specified.")
    return _ENCODING_ALIASES[norm]


def _detect_bom(raw_bytes: bytes) -> tuple[str | None, int]:
    """Return (bom_name, bom_byte_length). Checks UTF-32 BOMs before UTF-16 LE."""
    if raw_bytes.startswith(_UTF32_LE_BOM):
        return "utf-32-le-bom", 4
    if raw_bytes.startswith(_UTF32_BE_BOM):
        return "utf-32-be-bom", 4
    if raw_bytes.startswith(_UTF8_BOM):
        return "utf-8-bom", 3
    if raw_bytes.startswith(_UTF16_LE_BOM):
        return "utf-16-le-bom", 2
    if raw_bytes.startswith(_UTF16_BE_BOM):
        return "utf-16-be-bom", 2
    return None, 0


def decode_bytes(raw_bytes: bytes, *, encoding: str | None = None) -> DecodedText:
    """Strictly decode raw bytes with BOM handling and zero silent fallback."""
    bom_name, bom_len = _detect_bom(raw_bytes)
    explicit = encoding is not None

    if encoding is not None:
        canonical = normalize_encoding_name(encoding)
        if bom_name in ("utf-32-le-bom", "utf-32-be-bom"):
            raise DecodingError("unsupported_encoding_utf32", "UTF-32 BOM is not supported.")
        if bom_name is not None:
            expected_bom = {
                "utf-8": "utf-8-bom",
                "utf-16-le": "utf-16-le-bom",
                "utf-16-be": "utf-16-be-bom",
                "windows-1252": None,
            }[canonical]
            if bom_name != expected_bom:
                raise DecodingError(
                    "encoding_bom_conflict",
                    "Detected BOM conflicts with explicitly requested encoding.",
                )
        payload = raw_bytes[bom_len:] if bom_name is not None else raw_bytes
        codec = canonical
    else:
        if bom_name in ("utf-32-le-bom", "utf-32-be-bom"):
            raise DecodingError("unsupported_encoding_utf32", "UTF-32 BOM is not supported.")
        if bom_name == "utf-8-bom":
            codec = "utf-8"
            payload = raw_bytes[bom_len:]
        elif bom_name == "utf-16-le-bom":
            codec = "utf-16-le"
            payload = raw_bytes[bom_len:]
        elif bom_name == "utf-16-be-bom":
            codec = "utf-16-be"
            payload = raw_bytes[bom_len:]
        else:
            codec = "utf-8"
            payload = raw_bytes

    try:
        text = payload.decode(codec, errors="strict")
    except UnicodeDecodeError as exc:
        raise DecodingError(
            "strict_decode_failed",
            f"Input bytes are not valid {codec} under strict decoding.",
        ) from exc

    if "\x00" in text:
        raise DecodingError("nul_character", "Decoded text contains NUL (U+0000), which is rejected.")

    return DecodedText(
        text=text,
        encoding=codec,
        bom=bom_name,
        explicit_encoding=explicit,
    )
