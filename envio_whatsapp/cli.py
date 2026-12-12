"""Línea de comandos: ``python -m envio_whatsapp``.

Por defecto corre en modo de prueba: arma la carga JSON de cada mensaje y una
vista previa en HTML, sin llamar a la API. Solo envía con ``--enviar``.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import config as cfg
from . import destinatarios as dst
from . import vista_previa
from .cliente import ClienteWhatsApp, ErrorWhatsApp
from .informe import ENVIADO, FALLIDO, OMITIDO, PRUEBA, RECHAZADO, Informe
from .mensaje import ErrorPlantilla, Plantilla


def leer_datos(pares: list[str]) -> dict[str, str]:
    datos = {}
    for par in pares:
        if "=" not in par:
            raise cfg.ErrorConfiguracion(f"--dato espera clave=valor y recibió «{par}».")
        clave, valor = par.split("=", 1)
        datos[clave.strip()] = valor.strip()
    return datos


def main(argumentos: list[str] | None = None, sesion=None, dormir=time.sleep) -> int:
    parser = argparse.ArgumentParser(prog="envio_whatsapp", description="Envío de plantillas por la WhatsApp Cloud API.")
    parser.add_argument("--destinatarios", type=Path, required=True, help="CSV con al menos la columna telefono.")
    parser.add_argument("--plantilla", type=Path, default=Path("plantillas/invitacion_evento.json"))
    parser.add_argument("--dato", action="append", default=[], help="Dato común a todos: clave=valor. Repetible.")
    parser.add_argument("--indicativo", default="57", help="Indicativo para números locales. Por defecto 57 (Colombia).")
    parser.add_argument("--enviar", action="store_true", help="Envía de verdad. Sin esta opción solo arma la vista previa.")
    parser.add_argument("--limite", type=int, help="Máximo de mensajes en esta corrida.")
    parser.add_argument("--pausa", type=float, default=0.2, help="Segundos entre mensajes.")
    parser.add_argument("--salida", type=Path, default=Path("salida"))
    parser.add_argument("--env", type=Path, default=Path(".env"))
    args = parser.parse_args(argumentos)

    try:
        cfg.cargar_env(args.env)
        config = cfg.desde_entorno() if args.enviar else None
        comunes = leer_datos(args.dato)
        plantilla = Plantilla.cargar(args.plantilla)
        validos, rechazos = dst.leer(args.destinatarios, args.indicativo, plantilla.columna_imagen)
        # Se validan todos antes de enviar el primero: un dato faltante detiene la corrida sin haber mandado nada.
        preparados, errores = [], []
        for d in validos:
            try:
                preparados.append((d, plantilla.valores({**comunes, **d.datos})))
            except ErrorPlantilla as error:
                errores.append(f"fila {d.fila}: {error}")
        if errores:
            raise ErrorPlantilla("; ".join(errores))
    except (cfg.ErrorConfiguracion, dst.ErrorLista, ErrorPlantilla) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    if args.limite is not None:
        preparados = preparados[: args.limite]
    print(f"Modo: {'ENVÍO' if args.enviar else 'PRUEBA (no se envía nada)'}")
    print(f"Destinatarios válidos: {len(validos)} · rechazados: {len(rechazos)}")

    nombre_informe = "informe_envios.csv" if args.enviar else "informe_prueba.csv"
    with Informe(args.salida / nombre_informe) as informe:
        for r in rechazos:
            informe.registrar(r.fila, r.telefono, r.nombre, RECHAZADO, detalle=r.motivo)

        if not args.enviar:
            carpeta = args.salida / "vista_previa"
            (carpeta / "cargas").mkdir(parents=True, exist_ok=True)
            mensajes = []
            for numero, (d, valores) in enumerate(preparados, start=1):
                carga = plantilla.carga(d.telefono, valores, None)
                (carpeta / "cargas" / f"{numero:03d}-{d.telefono}.json").write_text(
                    json.dumps(carga, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                mensajes.append({"telefono": d.telefono, "nombre": d.nombre, "texto": plantilla.texto(valores), "imagen": d.imagen})
                informe.registrar(d.fila, d.telefono, d.nombre, PRUEBA)
            ruta = vista_previa.generar(carpeta, plantilla.nombre, plantilla.idioma, mensajes)
            print(f"Vista previa en {ruta.resolve()}")
        else:
            cliente = ClienteWhatsApp(config, sesion=sesion, dormir=dormir)
            pendientes = []
            for d, valores in preparados:
                if informe.ya_enviado(d.telefono):
                    informe.registrar(d.fila, d.telefono, d.nombre, OMITIDO, detalle="Ya se había enviado en una corrida anterior.")
                else:
                    pendientes.append((d, valores))
            for posicion, (d, valores) in enumerate(pendientes, start=1):
                try:
                    id_imagen = cliente.subir_imagen(d.imagen) if d.imagen else None
                    id_mensaje = cliente.enviar(plantilla.carga(d.telefono, valores, id_imagen))
                    informe.registrar(d.fila, d.telefono, d.nombre, ENVIADO, cliente.ultimo_intentos, id_mensaje)
                except ErrorWhatsApp as error:
                    informe.registrar(d.fila, d.telefono, d.nombre, FALLIDO, cliente.ultimo_intentos, detalle=str(error))
                    if error.fatal:
                        print(f"Error: la API detuvo el envío: {error}", file=sys.stderr)
                        print(f"Quedan {len(pendientes) - posicion} sin enviar; la próxima corrida retoma desde ahí.", file=sys.stderr)
                        return 2
                print(f"  {posicion}/{len(pendientes)} {d.telefono}", flush=True)
                if posicion < len(pendientes):
                    dormir(args.pausa)

        print(f"Resumen: {' · '.join(f'{e}: {n}' for e, n in sorted(informe.conteo.items()))}")
        print(f"Informe: {informe.ruta.resolve()}")
        return 1 if informe.conteo[FALLIDO] else 0
