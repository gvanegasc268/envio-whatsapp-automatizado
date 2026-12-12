"""Cliente mínimo de la WhatsApp Cloud API: subir una imagen y enviar una plantilla.

Clasifica cada error según su código para decidir qué hacer:

* reintentar con espera exponencial (límites de velocidad, fallas del servicio);
* detener toda la corrida (token vencido, plantilla inexistente, número bloqueado):
  seguir solo multiplicaría el mismo error o empeoraría la calidad del número;
* registrar el fallo del destinatario y seguir con el siguiente.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import requests

from .config import ConfigWhatsApp

# Códigos de error de la Cloud API.
REINTENTABLES = {
    4,       # demasiadas llamadas de la aplicación
    80007,   # límite de velocidad de la cuenta
    130429,  # límite de mensajes por segundo
    131000,  # error interno
    131016,  # servicio no disponible
    131056,  # demasiados mensajes seguidos al mismo destinatario
    133004,  # servidor temporalmente no disponible
}
FATALES = {
    10,      # la aplicación no tiene el permiso
    190,     # token vencido o inválido
    200,     # permiso denegado
    368,     # número bloqueado temporalmente por políticas
    131031,  # cuenta bloqueada
    131048,  # límite por spam: seguir enviando empeora la calidad del número
    132000,  # la cantidad de parámetros no coincide con la plantilla
    132001,  # la plantilla no existe o no está aprobada en ese idioma
}


class ErrorWhatsApp(Exception):
    def __init__(self, mensaje: str, codigo: int | None = None, fatal: bool = False):
        super().__init__(mensaje)
        self.codigo = codigo
        self.fatal = fatal


class ClienteWhatsApp:
    def __init__(
        self,
        config: ConfigWhatsApp,
        sesion: requests.Session | None = None,
        max_intentos: int = 4,
        espera_base: float = 2.0,
        timeout: float = 30.0,
        dormir: Callable[[float], None] = time.sleep,
    ):
        self.config = config
        self.sesion = sesion or requests.Session()
        self.max_intentos = max_intentos
        self.espera_base = espera_base
        self.timeout = timeout
        self._dormir = dormir
        self.ultimo_intentos = 0

    def _post(self, ruta: str, **kwargs: Any) -> dict[str, Any]:
        url = f"{self.config.url_base}/{ruta}"
        cabeceras = {"Authorization": f"Bearer {self.config.token}"}
        for intento in range(1, self.max_intentos + 1):
            self.ultimo_intentos = intento
            try:
                respuesta = self.sesion.post(url, headers=cabeceras, timeout=self.timeout, **kwargs)
            except (requests.ConnectionError, requests.Timeout) as error:
                if intento == self.max_intentos:
                    raise ErrorWhatsApp(f"Sin conexión con la API: {error}") from error
                self._dormir(self.espera_base * 2 ** (intento - 1))
                continue

            if respuesta.ok:
                return respuesta.json()

            try:
                detalle = respuesta.json().get("error", {})
            except ValueError:
                detalle = {}
            codigo = detalle.get("code")
            texto = detalle.get("error_user_msg") or detalle.get("message") or respuesta.text[:200]
            mensaje = f"HTTP {respuesta.status_code}, código {codigo}: {texto}"

            if codigo in FATALES:
                raise ErrorWhatsApp(mensaje, codigo, fatal=True)
            reintentable = codigo in REINTENTABLES or respuesta.status_code == 429 or respuesta.status_code >= 500
            if not reintentable or intento == self.max_intentos:
                raise ErrorWhatsApp(mensaje, codigo)
            self._dormir(self.espera_base * 2 ** (intento - 1))
        raise AssertionError("inalcanzable")

    def subir_imagen(self, ruta: Path) -> str:
        """Sube la imagen a los servidores de Meta y devuelve su id para usarla en el mensaje."""
        with ruta.open("rb") as archivo:
            datos = self._post(
                "media",
                data={"messaging_product": "whatsapp", "type": "image/png"},
                files={"file": (ruta.name, archivo.read(), "image/png")},
            )
        return datos["id"]

    def enviar(self, carga: dict[str, Any]) -> str:
        """Envía el mensaje y devuelve el id que asigna WhatsApp (``wamid...``)."""
        datos = self._post("messages", json=carga)
        return datos["messages"][0]["id"]
