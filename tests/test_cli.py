import csv
import json
from pathlib import Path

from envio_whatsapp.cli import main
from envio_whatsapp.mensaje import Plantilla

from .apifalsa import APIFalsa, error

RAIZ = Path(__file__).parents[1]
BASE = [
    "--destinatarios", str(RAIZ / "datos" / "destinatarios_ejemplo.csv"),
    "--plantilla", str(RAIZ / "plantillas" / "invitacion_evento.json"),
    "--dato", "evento=Encuentro de Datos 2027",
    "--dato", "fecha=jueves 18 de febrero de 2027, 8:00 a. m.",
]


def argumentos(tmp_path, *extra):
    return [*BASE, "--salida", str(tmp_path / "salida"), "--env", str(tmp_path / "sin.env"), "--pausa", "0", *extra]


def informe(tmp_path, nombre="informe_envios.csv"):
    with (tmp_path / "salida" / nombre).open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def entorno(monkeypatch):
    monkeypatch.setenv("WHATSAPP_TOKEN", "token-prueba")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "1234567890")


def test_carga_de_la_plantilla_con_imagen():
    plantilla = Plantilla.cargar(RAIZ / "plantillas" / "invitacion_evento.json")
    carga = plantilla.carga("573000000001", ["Ana", "Evento", "Fecha", "EVT-1"], "media-9")
    assert carga["to"] == "573000000001"
    assert carga["template"]["name"] == "invitacion_evento"
    encabezado, cuerpo = carga["template"]["components"]
    assert encabezado["parameters"][0]["image"] == {"id": "media-9"}
    assert [p["text"] for p in cuerpo["parameters"]] == ["Ana", "Evento", "Fecha", "EVT-1"]


def test_envia_a_todos_y_la_segunda_corrida_no_repite(tmp_path, monkeypatch):
    entorno(monkeypatch)
    api = APIFalsa()

    assert main(argumentos(tmp_path, "--enviar"), sesion=api, dormir=lambda s: None) == 0

    enviados = api.mensajes()
    assert len(enviados) == 6
    assert enviados[0]["to"] == "573000000001"
    filas = informe(tmp_path)
    assert sorted(f["estado"] for f in filas) == ["enviado"] * 6 + ["rechazado"] * 2
    assert all(f["id_mensaje"].startswith("wamid.") for f in filas if f["estado"] == "enviado")
    motivos = {f["fila"]: f["detalle"] for f in filas if f["estado"] == "rechazado"}
    assert motivos == {"8": "Número local de 5 dígitos; se esperaban 10.", "9": "Teléfono repetido en la lista."}

    api2 = APIFalsa()
    assert main(argumentos(tmp_path, "--enviar"), sesion=api2, dormir=lambda s: None) == 0
    assert api2.llamadas == []


def test_token_vencido_detiene_y_la_siguiente_corrida_retoma(tmp_path, monkeypatch):
    entorno(monkeypatch)
    # Primer destinatario bien (media + mensaje); en el segundo el token vence al subir la imagen.
    api = APIFalsa([None, None, error(190, estado=401, mensaje="Session has expired")])

    assert main(argumentos(tmp_path, "--enviar"), sesion=api, dormir=lambda s: None) == 2
    assert [f["estado"] for f in informe(tmp_path) if f["estado"] != "rechazado"] == ["enviado", "fallido"]

    api2 = APIFalsa()
    assert main(argumentos(tmp_path, "--enviar"), sesion=api2, dormir=lambda s: None) == 0
    assert len(api2.mensajes()) == 5, "retoma sin repetir al que ya recibió"


def test_modo_prueba_no_llama_a_la_api(tmp_path):
    api = APIFalsa()
    assert main(argumentos(tmp_path), sesion=api) == 0
    assert api.llamadas == []
    cargas = sorted((tmp_path / "salida" / "vista_previa" / "cargas").glob("*.json"))
    assert len(cargas) == 6
    primera = json.loads(cargas[0].read_text(encoding="utf-8"))
    assert primera["template"]["components"][1]["parameters"][3]["text"] == "EVT-8QZVA-9DYEE"
    html = (tmp_path / "salida" / "vista_previa" / "index.html").read_text(encoding="utf-8")
    assert "Tu cupo en <strong>Encuentro de Datos 2027</strong> está confirmado." in html


def test_dato_faltante_no_envia_nada(tmp_path, monkeypatch):
    entorno(monkeypatch)
    api = APIFalsa()
    sin_fecha = argumentos(tmp_path, "--enviar")
    del sin_fecha[6:8]  # quita «--dato fecha=...»
    assert not any(a.startswith("fecha=") for a in sin_fecha)
    assert main(sin_fecha, sesion=api) == 2
    assert api.llamadas == []


def test_falta_configuracion(tmp_path, monkeypatch):
    monkeypatch.delenv("WHATSAPP_TOKEN", raising=False)
    assert main(argumentos(tmp_path, "--enviar"), sesion=APIFalsa()) == 2
