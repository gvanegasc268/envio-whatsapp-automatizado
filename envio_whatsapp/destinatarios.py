"""Lectura y validación de la lista de destinatarios."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .telefonos import normalizar


class ErrorLista(ValueError):
    """La lista no se puede usar."""


@dataclass(frozen=True)
class Destinatario:
    fila: int
    telefono: str
    datos: dict[str, str]
    imagen: Path | None

    @property
    def nombre(self) -> str:
        return self.datos.get("nombre", "")


@dataclass(frozen=True)
class Rechazo:
    fila: int
    telefono: str
    nombre: str
    motivo: str


def leer(ruta: Path, indicativo: str, columna_imagen: str | None) -> tuple[list[Destinatario], list[Rechazo]]:
    if not ruta.exists():
        raise ErrorLista(f"No existe el archivo {ruta}.")
    lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
    if not lineas:
        return [], []
    separador = ";" if lineas[0].count(";") > lineas[0].count(",") else ","
    lector = csv.DictReader(lineas, delimiter=separador)
    lector.fieldnames = [c.strip().lower() for c in lector.fieldnames or []]
    if "telefono" not in lector.fieldnames:
        raise ErrorLista(f"La lista no tiene la columna «telefono». Columnas: {', '.join(lector.fieldnames)}.")

    validos: list[Destinatario] = []
    rechazos: list[Rechazo] = []
    vistos: set[str] = set()
    for numero, fila in enumerate(lector, start=2):
        datos = {k: (v or "").strip() for k, v in fila.items() if k}
        nombre = datos.get("nombre", "")
        telefono, motivo = normalizar(datos.get("telefono", ""), indicativo)
        if telefono is None:
            rechazos.append(Rechazo(numero, datos.get("telefono", ""), nombre, motivo))
            continue
        if telefono in vistos:
            rechazos.append(Rechazo(numero, telefono, nombre, "Teléfono repetido en la lista."))
            continue
        imagen = None
        if columna_imagen:
            if not datos.get(columna_imagen):
                rechazos.append(Rechazo(numero, telefono, nombre, f"Falta la imagen ({columna_imagen})."))
                continue
            imagen = (ruta.parent / datos[columna_imagen]).resolve()
            if not imagen.exists():
                rechazos.append(Rechazo(numero, telefono, nombre, f"No existe la imagen {datos[columna_imagen]}."))
                continue
        vistos.add(telefono)
        validos.append(Destinatario(numero, telefono, datos, imagen))
    return validos, rechazos
