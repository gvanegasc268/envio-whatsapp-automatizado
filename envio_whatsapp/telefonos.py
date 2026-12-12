"""Normalización de números al formato que pide la API: E.164 sin el signo +."""

from __future__ import annotations

import re

MINIMO, MAXIMO = 8, 15  # longitud E.164 con indicativo


def normalizar(texto: str, indicativo: str = "57") -> tuple[str | None, str]:
    """Devuelve ``(numero, "")`` o ``(None, motivo)``.

    Acepta los formatos con que la gente escribe un número en un Excel:
    ``300 000 0001``, ``+57 300-000-0001``, ``(57) 3000000001``, ``0057...``.
    Un número local de 10 dígitos recibe el indicativo del país; en Colombia
    además debe empezar por 3, porque los fijos no tienen WhatsApp.
    """
    crudo = (texto or "").strip()
    digitos = re.sub(r"\D", "", crudo)
    if not digitos:
        return None, "Sin teléfono."
    if digitos.startswith("00"):
        digitos, crudo = digitos[2:], "+" + digitos[2:]

    internacional = crudo.startswith("+") or (digitos.startswith(indicativo) and len(digitos) > 10)
    if not internacional:
        if len(digitos) != 10:
            return None, f"Número local de {len(digitos)} dígitos; se esperaban 10."
        if indicativo == "57" and not digitos.startswith("3"):
            return None, "No es un celular colombiano (debe empezar por 3)."
        digitos = indicativo + digitos

    if not MINIMO <= len(digitos) <= MAXIMO:
        return None, f"Longitud inválida para un número internacional ({len(digitos)} dígitos)."
    return digitos, ""
