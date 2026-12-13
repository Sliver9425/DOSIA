# Dosia · Contrato WebSocket del pastillero

Conexión: `ws://localhost:8000/ws/dispenser/{device_id}` (el endpoint se implementa en DOS-21).
`device_id`: 3 a 64 caracteres (letras, números, `-` o `_`), empezando por letra o número. Ejemplo: `dosia-001`.

## Autenticación

Cada pastillero se registra con `POST /api/v1/patients/{patient_id}/dispensers` (DOS-65), que devuelve el `device_id` y una `credential` (`dsk_...`) **visible una sola vez**. Esa pareja es la que usa el dispositivo, o el gemelo digital en desarrollo, para conectarse.

- El método exacto de presentar la credencial al abrir el WebSocket se confirma en DOS-21: cabecera `Authorization: Bearer <credential>` para dispositivos y parámetro `?token=` para el gemelo en el navegador (los navegadores no permiten cabeceras en WebSocket).
- Credencial incorrecta, dispositivo desconocido o dado de baja: la conexión se rechaza sin indicar el motivo.
- Si el dueño **rota la credencial o da de baja** el pastillero, la conexión abierta se cierra con el código `4003`. El dispositivo no debe reintentar hasta tener una credencial nueva.

## Sobre común (todos los mensajes, en ambos sentidos)

```json
{
  "type": "DISPENSE_DOSE",
  "id": "uuid del mensaje",
  "sent_at": "2026-12-04T13:00:00Z",
  "payload": {}
}
```

Los mensajes son JSON de texto. `sent_at` va en UTC con sufijo `Z`.

## Backend -> dispositivo (implementado en DOS-20)

| `type` | `payload` | Qué debe hacer el dispositivo |
|---|---|---|
| `DISPENSE_DOSE` | `{"dose_id": "uuid", "pills": 1, "compartment": 3}` | Dispensar `pills` pastillas. `compartment` va de 1 a 6; si es `null`, el dispositivo elige. Responder con `DOSE_DISPENSED` o `JAM_DETECTED` usando el mismo `dose_id`. |
| `PING` | `{}` | Responder con un `TELEMETRY_HEARTBEAT`. |

## Dispositivo -> backend (se implementa en DOS-21)

| `type` | `payload` | Cuándo |
|---|---|---|
| `TELEMETRY_HEARTBEAT` | `{"battery_percent": 80, "state": "idle"}` | Cada 30 s como máximo, y al conectar. `battery_percent`: entero 0 a 100. `state`: `idle`, `dispensing` o `jammed`. |
| `DOSE_DISPENSED` | `{"dose_id": "uuid"}` | La pastilla salió a la bandeja. |
| `DOSE_TAKEN` | `{"dose_id": "uuid"}` | El paciente retiró la pastilla. Genera el registro de toma con origen `dispenser`. |
| `JAM_DETECTED` | `{"dose_id": "uuid o null"}` | Atasco mecánico. |

El servidor usa su propia hora de recepción para la telemetría.

## Estado del pastillero (LED)

| Estado | Color | Condición |
|---|---|---|
| `idle` | Verde | Conectado, sin atasco ni dispensado en curso, batería > 20 % |
| `dispensing` | Azul | Estado operativo `dispensing` |
| `jammed` | Rojo | Estado operativo `jammed` |
| `low_battery` | Amarillo | Batería <= 20 % |
| `disconnected` | Gris | Más de 90 s sin ningún mensaje del dispositivo |

Prioridad: `disconnected` > `jammed` > `dispensing` > `low_battery` > `idle`.

## Reglas de conexión

- **Una conexión por `device_id`.** Si se abre otra con el mismo identificador, la anterior se cierra con el código `4001` (reemplazada). El dispositivo que recibe `4001` **no debe reconectar automáticamente**, porque otra conexión ya lo sustituyó.
- Si el servidor no logra enviar un mensaje (error o más de 5 s), descarta la conexión (código `1011`) y el dispositivo debe reconectar.
- **Reconexión:** espera exponencial desde 1 s hasta 30 s, con algo de aleatoriedad. Tras reconectar, enviar un `TELEMETRY_HEARTBEAT` inmediato.
- El estado vive en memoria del servidor: ejecutar `uvicorn` con un **único proceso** (sin `--workers N`). Para varias instancias haría falta un bus de mensajes.
- Código `4003`: credencial revocada o rotada por el dueño (ver Autenticación).
