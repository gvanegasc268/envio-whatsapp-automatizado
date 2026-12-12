"""Plantilla de mensaje y carga JSON para la Cloud API.

Los mensajes que inicia una empresa por WhatsApp tienen que ser plantillas
aprobadas por Meta. Aquí se describe la plantilla tal como se registró
(nombre, idioma, texto con {{1}}, {{2}}...) y qué columna llena cada parámetro.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ErrorPlantilla(ValueError):
    """La plantilla está mal definida o a un destinatario le falta un dato."""


@dataclass(frozen=True)
class Plantilla:
    nombre: str
    idioma: str
    cuerpo: str
    parametros: list[str]
    columna_imagen: str | None = None

    @classmethod
    def cargar(cls, ruta: Path) -> "Plantilla":
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ErrorPlantilla(f"No se pudo leer la plantilla {ruta}: {error}") from error
        plantilla = cls(
            nombre=datos["nombre"],
            idioma=datos.get("idioma", "es"),
            cuerpo=datos["cuerpo"],
            parametros=list(datos["parametros"]),
            columna_imagen=datos.get("columna_imagen"),
        )
        marcadores = sorted({int(n) for n in re.findall(r"\{\{(\d+)\}\}", plantilla.cuerpo)})
        if marcadores != list(range(1, len(plantilla.parametros) + 1)):
            raise ErrorPlantilla(
                f"El cuerpo usa los marcadores {marcadores} y se definieron {len(plantilla.parametros)} parámetros."
            )
        return plantilla

    def valores(self, datos: dict[str, str]) -> list[str]:
        faltantes = [p for p in self.parametros if not datos.get(p, "").strip()]
        if faltantes:
            raise ErrorPlantilla(f"Falta el dato {', '.join(faltantes)}.")
        # La API rechaza parámetros con saltos de línea, tabulaciones o más de 4 espacios seguidos.
        return [re.sub(r"\s+", " ", datos[p]).strip() for p in self.parametros]

    def texto(self, valores: list[str]) -> str:
        return re.sub(r"\{\{(\d+)\}\}", lambda m: valores[int(m.group(1)) - 1], self.cuerpo)

    def carga(self, telefono: str, valores: list[str], id_imagen: str | None) -> dict[str, Any]:
        componentes: list[dict[str, Any]] = []
        if self.columna_imagen:
            componentes.append(
                {"type": "header", "parameters": [{"type": "image", "image": {"id": id_imagen or "<id de la imagen>"}}]}
            )
        componentes.append({"type": "body", "parameters": [{"type": "text", "text": v} for v in valores]})
        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": telefono,
            "type": "template",
            "template": {"name": self.nombre, "language": {"code": self.idioma}, "components": componentes},
        }
