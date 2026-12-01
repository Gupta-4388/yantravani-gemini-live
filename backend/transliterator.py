from __future__ import annotations

import re

# Phonetic Unicode-to-Roman transliteration tables for major Indic blocks
# so live ASR/output transcripts never render Malayalam/Devanagari/Telugu/Tamil glyphs.

CTRL_TOKEN_RE = re.compile(r"<ctrl\d+>", re.IGNORECASE)
_ALNUM_RE = re.compile(r"[A-Za-z0-9]")

_DEPENDENT_VOWELS: dict[str, str] = {
    # Devanagari
    "\u093e": "aa", "\u093f": "i", "\u0940": "ee", "\u0941": "u", "\u0942": "oo",
    "\u0943": "ri", "\u0947": "e", "\u0948": "ai", "\u094b": "o", "\u094c": "au",
    "\u0945": "e", "\u0949": "o", "\u0902": "n", "\u0901": "n", "\u0903": "h",
    # Malayalam
    "\u0d3e": "aa", "\u0d3f": "i", "\u0d40": "ee", "\u0d41": "u", "\u0d42": "oo",
    "\u0d43": "ri", "\u0d46": "e", "\u0d47": "e", "\u0d48": "ai",
    "\u0d4a": "o", "\u0d4b": "o", "\u0d4c": "au", "\u0d57": "au",
    "\u0d02": "m", "\u0d03": "h",
    # Telugu
    "\u0c3e": "aa", "\u0c3f": "i", "\u0c40": "ee", "\u0c41": "u", "\u0c42": "oo",
    "\u0c43": "ri", "\u0c46": "e", "\u0c47": "e", "\u0c48": "ai",
    "\u0c4a": "o", "\u0c4b": "o", "\u0c4c": "au", "\u0c02": "m", "\u0c03": "h",
    # Tamil
    "\u0bbe": "aa", "\u0bbf": "i", "\u0bc0": "ee", "\u0bc1": "u", "\u0bc2": "oo",
    "\u0bc6": "e", "\u0bc7": "e", "\u0bc8": "ai",
    "\u0bca": "o", "\u0bcb": "o", "\u0bcc": "au", "\u0b82": "m", "\u0b83": "h",
    # Kannada
    "\u0cbe": "aa", "\u0cbf": "i", "\u0cc0": "ee", "\u0cc1": "u", "\u0cc2": "oo",
    "\u0cc3": "ri", "\u0cc6": "e", "\u0cc7": "e", "\u0cc8": "ai",
    "\u0cca": "o", "\u0ccb": "o", "\u0ccc": "au", "\u0c82": "m", "\u0c83": "h",
}

_VIRAMAS = {"\u094d", "\u0d4d", "\u0c4d", "\u0bcd", "\u0ccd"}
_NUKTA = {"\u093c", "\u0d3c"}

_INDEPENDENT_VOWELS: dict[str, str] = {
    # Devanagari
    "\u0905": "a", "\u0906": "aa", "\u0907": "i", "\u0908": "ee", "\u0909": "u",
    "\u090a": "oo", "\u090b": "ri", "\u090f": "e", "\u0910": "ai", "\u0913": "o", "\u0914": "au",
    # Malayalam
    "\u0d05": "a", "\u0d06": "aa", "\u0d07": "i", "\u0d08": "ee", "\u0d09": "u",
    "\u0d0a": "oo", "\u0d0b": "ri", "\u0d0e": "e", "\u0d0f": "e", "\u0d10": "ai",
    "\u0d12": "o", "\u0d13": "o", "\u0d14": "au",
    # Telugu
    "\u0c05": "a", "\u0c06": "aa", "\u0c07": "i", "\u0c08": "ee", "\u0c09": "u",
    "\u0c0a": "oo", "\u0c0b": "ri", "\u0c0e": "e", "\u0c0f": "e", "\u0c10": "ai",
    "\u0c12": "o", "\u0c13": "o", "\u0c14": "au",
    # Tamil
    "\u0b85": "a", "\u0b86": "aa", "\u0b87": "i", "\u0b88": "ee", "\u0b89": "u",
    "\u0b8a": "oo", "\u0b8e": "e", "\u0b8f": "e", "\u0b90": "ai",
    "\u0b92": "o", "\u0b93": "o", "\u0b94": "au",
    # Kannada
    "\u0c85": "a", "\u0c86": "aa", "\u0c87": "i", "\u0c88": "ee", "\u0c89": "u",
    "\u0c8a": "oo", "\u0c8e": "e", "\u0c8f": "e", "\u0c90": "ai",
    "\u0c92": "o", "\u0c93": "o", "\u0c94": "au",
}

_CONSONANTS: dict[str, str] = {
    # Devanagari
    "\u0915": "k", "\u0916": "kh", "\u0917": "g", "\u0918": "gh", "\u0919": "ng",
    "\u091a": "ch", "\u091b": "chh", "\u091c": "j", "\u091d": "jh", "\u091e": "ny",
    "\u091f": "t", "\u0920": "th", "\u0921": "d", "\u0922": "dh", "\u0923": "n",
    "\u0924": "t", "\u0925": "th", "\u0926": "d", "\u0927": "dh", "\u0928": "n",
    "\u092a": "p", "\u092b": "ph", "\u092c": "b", "\u092d": "bh", "\u092e": "m",
    "\u092f": "y", "\u0930": "r", "\u0932": "l", "\u0935": "v", "\u0936": "sh",
    "\u0937": "sh", "\u0938": "s", "\u0939": "h", "\u0933": "l",
    "\u0958": "q", "\u0959": "kh", "\u095a": "g", "\u095b": "z", "\u095c": "r", "\u095e": "f",
    # Malayalam
    "\u0d15": "k", "\u0d16": "kh", "\u0d17": "g", "\u0d18": "gh", "\u0d19": "ng",
    "\u0d1a": "ch", "\u0d1b": "chh", "\u0d1c": "j", "\u0d1d": "jh", "\u0d1e": "ny",
    "\u0d1f": "t", "\u0d20": "th", "\u0d21": "d", "\u0d22": "dh", "\u0d23": "n",
    "\u0d24": "t", "\u0d25": "th", "\u0d26": "d", "\u0d27": "dh", "\u0d28": "n",
    "\u0d2a": "p", "\u0d2b": "ph", "\u0d2c": "b", "\u0d2d": "bh", "\u0d2e": "m",
    "\u0d2f": "y", "\u0d30": "r", "\u0d31": "r", "\u0d32": "l", "\u0d33": "l",
    "\u0d34": "zh", "\u0d35": "v", "\u0d36": "sh", "\u0d37": "sh", "\u0d38": "s", "\u0d39": "h",
    "\u0d7a": "n", "\u0d7b": "n", "\u0d7c": "r", "\u0d7d": "l", "\u0d7e": "l", "\u0d7f": "k",
    # Telugu
    "\u0c15": "k", "\u0c16": "kh", "\u0c17": "g", "\u0c18": "gh", "\u0c19": "ng",
    "\u0c1a": "ch", "\u0c1b": "chh", "\u0c1c": "j", "\u0c1d": "jh", "\u0c1e": "ny",
    "\u0c1f": "t", "\u0c20": "th", "\u0c21": "d", "\u0c22": "dh", "\u0c23": "n",
    "\u0c24": "t", "\u0c25": "th", "\u0c26": "d", "\u0c27": "dh", "\u0c28": "n",
    "\u0c2a": "p", "\u0c2b": "ph", "\u0c2c": "b", "\u0c2d": "bh", "\u0c2e": "m",
    "\u0c2f": "y", "\u0c30": "r", "\u0c31": "r", "\u0c32": "l", "\u0c33": "l",
    "\u0c35": "v", "\u0c36": "sh", "\u0c37": "sh", "\u0c38": "s", "\u0c39": "h",
    # Tamil
    "\u0b95": "k", "\u0b99": "ng", "\u0b9a": "ch", "\u0b9c": "j", "\u0b9e": "ny",
    "\u0b9f": "t", "\u0ba3": "n", "\u0ba4": "t", "\u0ba8": "n", "\u0ba9": "n",
    "\u0baa": "p", "\u0bae": "m", "\u0baf": "y", "\u0bb0": "r", "\u0bb1": "r",
    "\u0bb2": "l", "\u0bb3": "l", "\u0bb4": "zh", "\u0bb5": "v",
    "\u0bb6": "sh", "\u0bb7": "sh", "\u0bb8": "s", "\u0bb9": "h",
    # Kannada
    "\u0c95": "k", "\u0c96": "kh", "\u0c97": "g", "\u0c98": "gh", "\u0c99": "ng",
    "\u0c9a": "ch", "\u0c9b": "chh", "\u0c9c": "j", "\u0c9d": "jh", "\u0c9e": "ny",
    "\u0c9f": "t", "\u0ca0": "th", "\u0ca1": "d", "\u0ca2": "dh", "\u0ca3": "n",
    "\u0ca4": "t", "\u0ca5": "th", "\u0ca6": "d", "\u0ca7": "dh", "\u0ca8": "n",
    "\u0caa": "p", "\u0cab": "ph", "\u0cac": "b", "\u0cad": "bh", "\u0cae": "m",
    "\u0caf": "y", "\u0cb0": "r", "\u0cb2": "l", "\u0cb3": "l",
    "\u0cb5": "v", "\u0cb6": "sh", "\u0cb7": "sh", "\u0cb8": "s", "\u0cb9": "h",
}

_DIGITS: dict[str, str] = {
    **{chr(0x0966 + d): str(d) for d in range(10)},
    **{chr(0x0D66 + d): str(d) for d in range(10)},
    **{chr(0x0C66 + d): str(d) for d in range(10)},
    **{chr(0x0BE6 + d): str(d) for d in range(10)},
    **{chr(0x0CE6 + d): str(d) for d in range(10)},
}

_INDIC_CHAR_RE = re.compile(r"[\u0900-\u0DFF]")


def to_roman_script(text: str) -> str:
    """Transliterate any Indic Unicode block characters into phonetic Roman/Latin text.

    Pure ASCII/Latin input is returned unchanged except for stripping zero-width joiners.
    """
    if not text:
        return ""
    cleaned = text.replace("\u200c", "").replace("\u200d", "")
    if not _INDIC_CHAR_RE.search(cleaned):
        return cleaned

    out: list[str] = []
    n = len(cleaned)
    i = 0
    while i < n:
        ch = cleaned[i]
        if ch in _DIGITS:
            out.append(_DIGITS[ch])
            i += 1
        elif ch in _INDEPENDENT_VOWELS:
            out.append(_INDEPENDENT_VOWELS[ch])
            i += 1
        elif ch in _CONSONANTS:
            base = _CONSONANTS[ch]
            nxt = cleaned[i + 1] if i + 1 < n else ""
            if nxt in _NUKTA:
                i += 1
                nxt = cleaned[i + 1] if i + 1 < n else ""

            if nxt in _VIRAMAS:
                out.append(base)
                i += 2
            elif nxt in _DEPENDENT_VOWELS:
                out.append(base + _DEPENDENT_VOWELS[nxt])
                i += 2
            else:
                next_is_letter = nxt in _CONSONANTS or nxt in _INDEPENDENT_VOWELS
                out.append(base + ("a" if next_is_letter else ""))
                i += 1
        elif ch in _DEPENDENT_VOWELS:
            out.append(_DEPENDENT_VOWELS[ch])
            i += 1
        elif ch in _VIRAMAS or ch in _NUKTA:
            i += 1
        elif _INDIC_CHAR_RE.match(ch):
            i += 1
        else:
            out.append(ch)
            i += 1

    return "".join(out)


def strip_control_tokens(text: str) -> tuple[str, int]:
    """Remove Gemini internal ``<ctrlNN>`` tokens and return ``(cleaned_text, count)``."""
    if not text:
        return "", 0
    matches = CTRL_TOKEN_RE.findall(text)
    if not matches:
        return text, 0
    stripped = CTRL_TOKEN_RE.sub("", text)
    stripped = re.sub(r" {2,}", " ", stripped)
    return stripped, len(matches)


def sanitize_transcript_chunk(text: str) -> tuple[str, int]:
    """Strip ``<ctrlNN>`` tokens and convert any Indic Unicode blocks to Roman script.

    Returns ``("", ctrl_count)`` if nothing remains after stripping whitespace.
    """
    stripped, ctrl_count = strip_control_tokens(text or "")
    roman = to_roman_script(stripped)
    if not roman.strip():
        return "", ctrl_count
    return roman, ctrl_count


class ControlTokenBreaker:
    """Detects ``<ctrlNN>`` degeneration loops within a single model turn."""

    def __init__(self, threshold: int = 3) -> None:
        self.threshold = threshold
        self.ctrl_count = 0
        self.has_valid_words = False

    def reset(self) -> None:
        self.ctrl_count = 0
        self.has_valid_words = False

    def feed(self, raw_text: str) -> tuple[str, bool]:
        """Process a streamed chunk and return ``(sanitized_text, tripped)``."""
        sanitized, found_ctrl = sanitize_transcript_chunk(raw_text)
        if _ALNUM_RE.search(sanitized):
            self.has_valid_words = True
            self.ctrl_count = 0
            return sanitized, False

        if found_ctrl > 0:
            self.ctrl_count += found_ctrl

        tripped = self.ctrl_count >= self.threshold and not self.has_valid_words
        return sanitized, tripped
