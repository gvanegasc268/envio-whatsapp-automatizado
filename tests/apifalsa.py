"""Imita requests.Session contra la Cloud API, con respuestas por guion."""

import itertools

import requests


class Respuesta:
    def __init__(self, estado, cuerpo):
        self.status_code = estado
        self._cuerpo = cuerpo
        self.ok = 200 <= estado < 300
        self.text = str(cuerpo)

    def json(self):
        return self._cuerpo


def error(codigo, estado=400, mensaje="error"):
    return Respuesta(estado, {"error": {"message": mensaje, "type": "OAuthException", "code": codigo}})


class APIFalsa:
    """Responde a /media con un id y a /messages con un wamid, salvo lo que diga el guion."""

    def __init__(self, guion=None):
        self.guion = list(guion or [])
        self.llamadas = []
        self._ids = itertools.count(1)

    def post(self, url, headers=None, timeout=None, json=None, data=None, files=None):
        self.llamadas.append({"url": url, "headers": headers, "json": json, "data": data, "files": files})
        if self.guion:
            paso = self.guion.pop(0)
            if isinstance(paso, Exception):
                raise paso
            if paso is not None:
                return paso
        n = next(self._ids)
        if url.endswith("/media"):
            return Respuesta(200, {"id": f"media-{n}"})
        return Respuesta(200, {"messaging_product": "whatsapp", "messages": [{"id": f"wamid.prueba{n}"}]})

    def mensajes(self):
        return [ll["json"] for ll in self.llamadas if ll["url"].endswith("/messages")]


__all__ = ["APIFalsa", "Respuesta", "error", "requests"]
