"""Funções utilitárias sem dependência do Flask."""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote


def normalize_text(value: str) -> str:
    """Minúsculas e sem acentos — 'Fumê' e 'fume' passam a ser iguais na busca."""
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", value).strip().lower()


def slugify(value: str) -> str:
    value = normalize_text(value)
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")[:120]


def split_list(value: str | None) -> list[str]:
    """'Incolor, Fumê ,  Verde' -> ['Incolor', 'Fumê', 'Verde'] (sem duplicados)."""
    seen, items = set(), []
    for raw in re.split(r"[,;\n]", value or ""):
        item = raw.strip()
        key = item.lower()
        if item and key not in seen:
            seen.add(key)
            items.append(item)
    return items


def join_list(value: str | None) -> str:
    return ", ".join(split_list(value))


def whatsapp_digits(number: str | None) -> str:
    """Normaliza o número para o formato do wa.me (somente dígitos, com DDI).

    Números brasileiros com DDD (10 ou 11 dígitos) recebem o DDI 55.
    """
    digits = re.sub(r"\D", "", number or "")
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) in (10, 11):
        digits = "55" + digits
    return digits


def whatsapp_link(number: str | None, message: str) -> str:
    digits = whatsapp_digits(number)
    base = f"https://wa.me/{digits}" if digits else "https://wa.me/"
    return f"{base}?text={quote(message)}"
