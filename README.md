# Envío automatizado por WhatsApp

![pruebas](https://github.com/gvanegasc268/envio-whatsapp-automatizado/actions/workflows/pruebas.yml/badge.svg)

Envía mensajes personalizados por la **API oficial de WhatsApp** (Meta Cloud API) a una lista, cada uno con su propia imagen (por ejemplo, el QR de una entrada), y deja un informe con el id de cada mensaje para hacer seguimiento a la entrega.

![Vista previa de los mensajes](docs/img/vista-previa.png)

## Flujo

```
destinatarios.csv ─► teléfonos a E.164 ─► plantilla aprobada ─► vista previa + cargas JSON        modo prueba (por defecto)
                         │                                      └─► subir imagen ─► enviar ─► informe con wamid   con --enviar
                         └─► rechazados al informe (número inválido, fijo, repetido, sin imagen)
```

## Decisiones de diseño

| Riesgo | Cómo se controla |
|---|---|
| Enviar por error a toda la lista | El modo por defecto es de **prueba**: arma la carga JSON exacta de cada mensaje y una vista previa en HTML, sin llamar a la API. Solo envía con `--enviar` |
| Números escritos de mil formas en el Excel | Normalización a E.164: `300 000 0001`, `+57 300-000-0001`, `(57) 3000000001` y `0057…` quedan como `573000000001`. Los fijos colombianos se rechazan porque no tienen WhatsApp |
| Mensaje con un parámetro vacío | Todos los mensajes se validan antes de enviar el primero; si falta un dato, no sale ninguno |
| Mandarle dos veces lo mismo a alguien | Teléfonos repetidos en la lista se rechazan y el informe se escribe fila por fila: la siguiente corrida omite a quien ya recibió |
| Límites de velocidad de Meta | Reintento con espera exponencial ante `130429`, `131056`, `80007`, `4`, HTTP 429 y 5xx, y `--pausa` entre mensajes |
| Seguir enviando cuando el problema es de la cuenta | Token vencido (`190`), plantilla inexistente (`132001`), parámetros que no cuadran (`132000`) o límite por spam (`131048`) **detienen la corrida**: seguir solo repetiría el error o dañaría la calidad del número. La siguiente corrida retoma donde quedó |
| Fallo de un destinatario puntual | Se registra como `fallido` con el código y el mensaje de la API, y se sigue con el siguiente |
| Parámetros que la API rechaza | Saltos de línea y espacios repetidos se limpian antes de enviar |
| Perder el rastro de lo enviado | El informe guarda el `wamid` de cada mensaje, la llave para cruzar los estados de entrega y lectura que llegan por webhook |

## Por qué plantillas

WhatsApp solo permite que una empresa inicie una conversación con una **plantilla aprobada por Meta**. `plantillas/invitacion_evento.json` describe la plantilla tal como se registra en el administrador de WhatsApp y qué columna de la lista llena cada parámetro:

```json
{
  "nombre": "invitacion_evento",
  "idioma": "es",
  "categoria": "UTILITY",
  "columna_imagen": "archivo_qr",
  "cuerpo": "Hola, {{1}}. Tu cupo en *{{2}}* está confirmado.\n\nFecha: {{3}}\nCódigo: {{4}}\n\n...",
  "parametros": ["nombre", "evento", "fecha", "codigo"]
}
```

Al cargarla se valida que los marcadores `{{n}}` del cuerpo coincidan con los parámetros definidos.

## Uso

```bash
pip install -r requirements.txt
cp .env.ejemplo .env    # token e id del número; el .env no se sube al repositorio

# 1. Modo prueba: cargas JSON y vista previa en salida/vista_previa/
python -m envio_whatsapp --destinatarios datos/destinatarios_ejemplo.csv \
    --dato "evento=Encuentro de Datos 2027" \
    --dato "fecha=jueves 18 de febrero de 2027, 8:00 a. m."

# 2. Envío real (mismos argumentos + --enviar)
python -m envio_whatsapp ... --enviar
```

Salida del modo prueba sobre la lista de ejemplo, que trae a propósito un número incompleto y uno repetido:

```
Modo: PRUEBA (no se envía nada)
Destinatarios válidos: 6 · rechazados: 2
Resumen: prueba: 6 · rechazado: 2
```

| fila | telefono | estado | detalle |
|---|---|---|---|
| 8 | 12345 | rechazado | Número local de 5 dígitos; se esperaban 10. |
| 9 | 573000000001 | rechazado | Teléfono repetido en la lista. |
| 2 | 573000000001 | prueba | |
| … | | | |

Carga que se enviaría a la API para el primer destinatario:

```json
{
  "messaging_product": "whatsapp",
  "recipient_type": "individual",
  "to": "573000000001",
  "type": "template",
  "template": {
    "name": "invitacion_evento",
    "language": { "code": "es" },
    "components": [
      { "type": "header", "parameters": [{ "type": "image", "image": { "id": "<id de la imagen>" } }] },
      { "type": "body", "parameters": [
          { "type": "text", "text": "Laura Gómez" },
          { "type": "text", "text": "Encuentro de Datos 2027" },
          { "type": "text", "text": "jueves 18 de febrero de 2027, 8:00 a. m." },
          { "type": "text", "text": "EVT-8QZVA-9DYEE" } ] }
    ]
  }
}
```

Con `--enviar`, cada QR se sube primero a `/{id-del-número}/media` y el id que devuelve Meta reemplaza a `<id de la imagen>`.

Para probarlo con una cuenta real: en [developers.facebook.com](https://developers.facebook.com) se crea una app de tipo empresa con el producto WhatsApp. Meta entrega un número de prueba, un token temporal y permite registrar hasta cinco números de destino.

## Lista de destinatarios

Un CSV (`,` o `;`) con al menos la columna `telefono`. Las demás columnas llenan los parámetros de la plantilla. Es la salida de [generador-codigos-qr](https://github.com/gvanegasc268/generador-codigos-qr), así que el código y el QR de cada persona llegan listos.

## Estructura

```
envio_whatsapp/
  telefonos.py     normalización a E.164
  destinatarios.py lectura y validación de la lista
  mensaje.py       plantilla, validación de parámetros y carga JSON
  cliente.py       llamadas a la Cloud API y clasificación de errores
  informe.py       informe CSV incremental con el wamid de cada mensaje
  vista_previa.py  HTML para revisar los mensajes antes de enviar
  cli.py           orquestación y modo prueba
tests/             pytest con una API falsa que responde por guion
```

## Pruebas

```bash
pip install -r requirements-dev.txt
python -m pytest -q tests
```

26 pruebas: normalización de teléfonos, estructura de la carga, subida de imagen, reintentos con espera exponencial, errores que detienen la corrida, una corrida que se corta por token vencido y la siguiente que retoma sin repetir a nadie.

---

Gonzalo Vanegas · [gvanegasc268.github.io](https://gvanegasc268.github.io)
