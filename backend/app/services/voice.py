"""Voice-picking parser and instruction generator.

Voice picking is hands-free: the system speaks an instruction, the picker
speaks a confirmation. We don't ship a TTS or ASR engine — the client
device (a headset) handles that. This module:
  - generates the instruction text in the worker's language (en/es/fr/de)
  - parses the picker's transcribed reply into a (command, quantity,
    check_digit) tuple
  - decides whether the reply matches what was expected

Check digit
───────────
We use the last two digits of the bin code as the check digit (a common
WMS convention — "say back the digits on the bin label"). If the bin
code has no digits, we fall back to None and skip verification.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Number-word vocab per supported language (0–20 + decades).
NUMBER_WORDS: dict[str, dict[str, int]] = {
    "en": {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
        "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    },
    "es": {
        "cero": 0, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
        "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
        "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
        "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
    },
    "fr": {
        "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
        "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
        "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
        "seize": 16, "dix-sept": 17, "dix-huit": 18, "dix-neuf": 19, "vingt": 20,
    },
    "de": {
        "null": 0, "eins": 1, "ein": 1, "eine": 1, "zwei": 2, "drei": 3, "vier": 4,
        "fuenf": 5, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9,
        "zehn": 10, "elf": 11, "zwoelf": 12, "zwölf": 12,
        "dreizehn": 13, "vierzehn": 14, "fuenfzehn": 15, "fünfzehn": 15,
        "sechzehn": 16, "siebzehn": 17, "achtzehn": 18, "neunzehn": 19, "zwanzig": 20,
    },
}

COMMAND_WORDS: dict[str, dict[str, str]] = {
    "en": {
        "confirm": "confirm", "ok": "confirm", "okay": "confirm", "yes": "confirm",
        "done": "confirm", "picked": "confirm", "complete": "confirm",
        "short": "short", "out": "short", "empty": "short",
        "skip": "skip", "pass": "skip", "next": "skip",
        "repeat": "repeat", "again": "repeat", "say": "repeat",
    },
    "es": {
        "si": "confirm", "sí": "confirm", "confirmar": "confirm", "listo": "confirm",
        "hecho": "confirm", "tomado": "confirm",
        "corto": "short", "vacio": "short", "vacío": "short",
        "saltar": "skip", "siguiente": "skip",
        "repetir": "repeat",
    },
    "fr": {
        "oui": "confirm", "confirme": "confirm", "fait": "confirm", "termine": "confirm",
        "court": "short", "vide": "short",
        "passer": "skip", "suivant": "skip",
        "repeter": "repeat", "répéter": "repeat",
    },
    "de": {
        "ja": "confirm", "bestaetigen": "confirm", "bestätigen": "confirm",
        "fertig": "confirm", "okay": "confirm",
        "leer": "short", "kurz": "short",
        "ueberspringen": "skip", "überspringen": "skip", "naechste": "skip", "nächste": "skip",
        "wiederholen": "repeat",
    },
}


INSTRUCTION_TEMPLATES: dict[str, str] = {
    "en": "Go to aisle {aisle} bin {bin}. Pick {qty} of {sku}. Confirm check digits {check}.",
    "es": "Ir al pasillo {aisle} ubicación {bin}. Recoger {qty} de {sku}. Confirmar dígitos {check}.",
    "fr": "Allez à l'allée {aisle} bac {bin}. Prenez {qty} de {sku}. Confirmez les chiffres {check}.",
    "de": "Gehen Sie zu Gang {aisle} Fach {bin}. {qty} Stück {sku} entnehmen. Prüfziffern {check} bestätigen.",
}

INSTRUCTION_TEMPLATES_NO_CHECK: dict[str, str] = {
    "en": "Go to aisle {aisle} bin {bin}. Pick {qty} of {sku}.",
    "es": "Ir al pasillo {aisle} ubicación {bin}. Recoger {qty} de {sku}.",
    "fr": "Allez à l'allée {aisle} bac {bin}. Prenez {qty} de {sku}.",
    "de": "Gehen Sie zu Gang {aisle} Fach {bin}. {qty} Stück {sku} entnehmen.",
}


def check_digit_for(bin_code: str | None) -> str | None:
    if not bin_code:
        return None
    digits = re.findall(r"\d", bin_code)
    if len(digits) < 2:
        return None
    return "".join(digits[-2:])


def build_instruction(
    *,
    language: str,
    aisle: str | None,
    bin_code: str | None,
    sku_code: str,
    quantity: int,
) -> tuple[str, str | None]:
    """Return (instruction text in language, expected check digit)."""
    lang = language if language in INSTRUCTION_TEMPLATES else "en"
    check = check_digit_for(bin_code)
    tmpl = INSTRUCTION_TEMPLATES[lang] if check else INSTRUCTION_TEMPLATES_NO_CHECK[lang]
    text = tmpl.format(
        aisle=aisle or "-",
        bin=bin_code or "-",
        qty=quantity,
        sku=sku_code,
        check=check or "",
    )
    return text, check


@dataclass
class ParsedReply:
    command: str  # "confirm" | "short" | "skip" | "repeat" | "unknown"
    quantity: int | None
    check_digit: str | None
    raw: str


def _extract_number(tokens: list[str], language: str) -> int | None:
    vocab = NUMBER_WORDS.get(language, NUMBER_WORDS["en"])
    for t in tokens:
        if t.isdigit():
            return int(t)
        if t in vocab:
            return vocab[t]
    return None


def _extract_check_digit(text: str) -> str | None:
    # Picker says digits one-by-one or as a small number. Prefer the *last*
    # 2-digit number in the reply (the check digit usually comes at the end).
    pairs = re.findall(r"\d{2}", text)
    if pairs:
        return pairs[-1]
    singles = re.findall(r"\d", text)
    if len(singles) >= 2:
        return "".join(singles[-2:])
    return None


def parse_reply(text: str, language: str = "en") -> ParsedReply:
    raw = text.strip()
    lower = raw.lower()
    # Strip non-letters for command-word matching, keep digits intact for parsing.
    tokens = re.findall(r"[a-zA-ZÀ-ž]+|\d+", lower)
    vocab = COMMAND_WORDS.get(language, COMMAND_WORDS["en"])

    command = "unknown"
    for t in tokens:
        if t in vocab:
            command = vocab[t]
            break

    qty = _extract_number(tokens, language)
    check = _extract_check_digit(lower)

    # If we see a quantity but no explicit command word, treat it as confirm.
    if command == "unknown" and qty is not None:
        command = "confirm"

    return ParsedReply(command=command, quantity=qty, check_digit=check, raw=raw)


def verify_reply(
    parsed: ParsedReply,
    *,
    expected_quantity: int,
    expected_check_digit: str | None,
) -> tuple[bool, str | None]:
    """Return (accepted, rejection_reason)."""
    if parsed.command == "skip":
        return True, None
    if parsed.command == "short":
        return True, None
    if parsed.command == "repeat":
        return False, "repeat_requested"
    if parsed.command != "confirm":
        return False, "unrecognised_command"
    if parsed.quantity is None or parsed.quantity != expected_quantity:
        return False, f"quantity_mismatch (got {parsed.quantity}, expected {expected_quantity})"
    if expected_check_digit and parsed.check_digit != expected_check_digit:
        return False, f"check_digit_mismatch (got {parsed.check_digit}, expected {expected_check_digit})"
    return True, None
