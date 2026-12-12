"""Credenciales de la WhatsApp Cloud API, leídas del entorno o de un .env local."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

VERSION_API_DEFECTO = "v23.0"


class ErrorConfiguracion(ValueError):
    """Falta un dato de configuración. Detiene la corrida completa."""


@dataclass(frozen=True)
class ConfigWhatsApp:
    token: str
    id_numero: str
    version_api: str = VERSION_API_DEFECTO

    @property
    def url_base(self) -> str:
        return f"https://graph.facebook.com/{self.version_api}/{self.id_numero}"


def cargar_env(ruta: Path = Path(".env")) -> None:
    """Carga variables CLAVE=valor sin pisar las que ya existen en el entorno."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


def desde_entorno() -> ConfigWhatsApp:
    faltantes = [v for v in ("WHATSAPP_TOKEN", "WHATSAPP_PHONE_NUMBER_ID") if not os.environ.get(v, "").strip()]
    if faltantes:
        raise ErrorConfiguracion(f"Faltan las variables {', '.join(faltantes)}. Revise .env.ejemplo.")
    return ConfigWhatsApp(
        token=os.environ["WHATSAPP_TOKEN"].strip(),
        id_numero=os.environ["WHATSAPP_PHONE_NUMBER_ID"].strip(),
        version_api=os.environ.get("WHATSAPP_API_VERSION", VERSION_API_DEFECTO).strip() or VERSION_API_DEFECTO,
    )
