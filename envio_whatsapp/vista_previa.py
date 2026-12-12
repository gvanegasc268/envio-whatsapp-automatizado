"""Vista previa en HTML de los mensajes, para revisarlos antes de enviar."""

from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

ESTILOS = """
body{margin:0;background:#e7ece9;font-family:Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:#111827}
main{max-width:760px;margin:0 auto;padding:32px 16px}
h1{font-size:20px;margin:0 0 4px}
p.sub{margin:0 0 24px;color:#4b5563;font-size:14px}
.lista{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:20px}
.burbuja{background:#fff;border-radius:12px;box-shadow:0 1px 2px rgba(0,0,0,.12);overflow:hidden;align-self:start}
.burbuja img{display:block;width:100%;height:230px;object-fit:contain;padding:14px 0 6px;border-bottom:1px solid #eef0ef}
.texto{padding:12px 14px 6px;font-size:14.5px;line-height:1.5;white-space:pre-wrap}
.meta{padding:0 14px 12px;font-size:12px;color:#6b7280;text-align:right}
.para{font-size:12.5px;color:#374151;margin:0 0 6px 4px;font-weight:600}
"""


def _con_formato(texto: str) -> str:
    """Escapa el texto y aplica el formato de WhatsApp: *negrita* y _cursiva_."""
    seguro = html.escape(texto)
    seguro = re.sub(r"\*([^*\n]+)\*", r"<strong>\1</strong>", seguro)
    return re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"<em>\1</em>", seguro)


def _formatear_telefono(numero: str) -> str:
    if numero.startswith("57") and len(numero) == 12:
        return f"+57 {numero[2:5]} {numero[5:8]} {numero[8:]}"
    return f"+{numero}"


def generar(carpeta: Path, plantilla_nombre: str, idioma: str, mensajes: list[dict]) -> Path:
    """``mensajes``: dicts con telefono, nombre, texto e imagen (Path o None)."""
    (carpeta / "img").mkdir(parents=True, exist_ok=True)
    tarjetas = []
    for m in mensajes:
        imagen = ""
        if m["imagen"]:
            shutil.copyfile(m["imagen"], carpeta / "img" / m["imagen"].name)
            imagen = f'<img src="img/{html.escape(m["imagen"].name)}" alt="Imagen del encabezado">'
        tarjetas.append(
            f'<div><p class="para">Para: {html.escape(m["nombre"])} · {_formatear_telefono(m["telefono"])}</p>'
            f'<div class="burbuja">{imagen}<div class="texto">{_con_formato(m["texto"])}</div>'
            f'<div class="meta">plantilla {html.escape(plantilla_nombre)} ({html.escape(idioma)})</div></div></div>'
        )
    documento = (
        '<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>Vista previa · {html.escape(plantilla_nombre)}</title><style>{ESTILOS}</style></head><body><main>"
        f"<h1>Vista previa de {len(mensajes)} mensajes</h1>"
        '<p class="sub">Modo prueba: no se envió nada. Así se verá cada mensaje en el teléfono del destinatario.</p>'
        f'<div class="lista">{"".join(tarjetas)}</div></main></body></html>'
    )
    ruta = carpeta / "index.html"
    ruta.write_text(documento, encoding="utf-8")
    return ruta
