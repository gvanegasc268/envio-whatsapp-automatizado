"""Informe de la corrida en CSV, escrito fila por fila.

Guarda el id de cada mensaje que devuelve WhatsApp (``wamid...``), que es la
llave para cruzarlo después con los estados de entrega y lectura del webhook.
"""

from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

COLUMNAS = ["fecha_hora", "fila", "telefono", "nombre", "estado", "intentos", "id_mensaje", "detalle"]
ENVIADO, FALLIDO, OMITIDO, RECHAZADO, PRUEBA = "enviado", "fallido", "omitido", "rechazado", "prueba"


class Informe:
    def __init__(self, ruta: Path):
        self.ruta = ruta
        self.conteo: Counter[str] = Counter()
        self._enviados = self._leer_enviados()
        ruta.parent.mkdir(parents=True, exist_ok=True)
        nuevo = not ruta.exists()
        self._archivo = ruta.open("a", encoding="utf-8", newline="")
        self._escritor = csv.DictWriter(self._archivo, fieldnames=COLUMNAS)
        if nuevo:
            self._escritor.writeheader()

    def _leer_enviados(self) -> set[str]:
        if not self.ruta.exists():
            return set()
        with self.ruta.open(encoding="utf-8", newline="") as archivo:
            return {f["telefono"] for f in csv.DictReader(archivo) if f["estado"] == ENVIADO}

    def ya_enviado(self, telefono: str) -> bool:
        return telefono in self._enviados

    def registrar(self, fila: int, telefono: str, nombre: str, estado: str,
                  intentos: int = 0, id_mensaje: str = "", detalle: str = "") -> None:
        self._escritor.writerow(
            {
                "fecha_hora": datetime.now().astimezone().isoformat(timespec="seconds"),
                "fila": fila,
                "telefono": telefono,
                "nombre": nombre,
                "estado": estado,
                "intentos": intentos,
                "id_mensaje": id_mensaje,
                "detalle": detalle,
            }
        )
        self._archivo.flush()
        self.conteo[estado] += 1
        if estado == ENVIADO:
            self._enviados.add(telefono)

    def cerrar(self) -> None:
        self._archivo.close()

    def __enter__(self) -> "Informe":
        return self

    def __exit__(self, *_: object) -> None:
        self.cerrar()
