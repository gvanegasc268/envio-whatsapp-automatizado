from pathlib import Path

import pytest

from envio_whatsapp.cliente import ClienteWhatsApp, ErrorWhatsApp
from envio_whatsapp.config import ConfigWhatsApp

from .apifalsa import APIFalsa, Respuesta, error, requests

CONFIG = ConfigWhatsApp(token="token-prueba", id_numero="1234567890", version_api="v23.0")
QR = Path(__file__).parents[1] / "datos" / "qr" / "EVT-8QZVA-9DYEE.png"


def cliente(guion=None):
    esperas = []
    api = APIFalsa(guion)
    return ClienteWhatsApp(CONFIG, sesion=api, espera_base=2, dormir=esperas.append), api, esperas


def test_sube_imagen_y_envia_con_token():
    c, api, _ = cliente()
    id_imagen = c.subir_imagen(QR)
    id_mensaje = c.enviar({"to": "573000000001"})

    assert id_imagen == "media-1" and id_mensaje == "wamid.prueba2"
    media, mensaje = api.llamadas
    assert media["url"] == "https://graph.facebook.com/v23.0/1234567890/media"
    assert media["data"] == {"messaging_product": "whatsapp", "type": "image/png"}
    assert media["files"]["file"][0] == "EVT-8QZVA-9DYEE.png"
    assert mensaje["headers"] == {"Authorization": "Bearer token-prueba"}


def test_reintenta_limites_de_velocidad_con_espera_exponencial():
    c, _, esperas = cliente([error(130429), Respuesta(429, {}), requests.ConnectionError("red")])
    assert c.enviar({}) == "wamid.prueba1"
    assert esperas == [2, 4, 8]
    assert c.ultimo_intentos == 4


def test_error_del_destinatario_no_se_reintenta():
    c, _, esperas = cliente([error(131026, mensaje="Message undeliverable")])
    with pytest.raises(ErrorWhatsApp) as e:
        c.enviar({})
    assert e.value.codigo == 131026 and not e.value.fatal
    assert esperas == []


@pytest.mark.parametrize("codigo", [190, 132001, 131048])
def test_errores_que_detienen_la_corrida(codigo):
    c, _, _ = cliente([error(codigo, estado=401 if codigo == 190 else 400)])
    with pytest.raises(ErrorWhatsApp) as e:
        c.enviar({})
    assert e.value.fatal


def test_agota_reintentos():
    c, _, esperas = cliente([error(131000, estado=500)] * 4)
    with pytest.raises(ErrorWhatsApp):
        c.enviar({})
    assert esperas == [2, 4, 8]
