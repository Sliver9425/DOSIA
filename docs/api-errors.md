# Dosia API · Guía de errores y sincronización offline

Contrato completo: `docs/openapi.json` (Swagger en `/docs`).

## Formato de errores

- **Errores de negocio:** `{"error": {"code": "snake_case", "message": "texto técnico en inglés"}}`. La app debe decidir por `code` y traducir el mensaje al usuario (no mostrar `message` tal cual).
- **Errores de formato, autenticación y permisos:** formato estándar de FastAPI `{"detail": ...}` con 401, 403 o 422.

## Códigos de negocio

| HTTP | `code` | Cuándo ocurre | Qué hace la app |
|---|---|---|---|
| 404 | `prescription_not_found` | La receta no existe o no es del paciente | Refrescar recetas; descartar el evento |
| 404 | `schedule_not_found` | El horario no pertenece a la receta | Refrescar recetas; descartar el evento |
| 409 | `idempotency_conflict` | Mismo `client_event_id` con datos distintos | Es un bug del cliente: cada evento nuevo necesita un UUID nuevo. No reintentar |
| 409 | `dose_already_registered` | La franja ya tiene un registro con otro `client_event_id` (ej. lo registró el pastillero) | Marcar la toma como ya registrada; refrescar historial |
| 409 | `duplicate_client_event` | Carrera entre dos peticiones idénticas no resuelta | Reintentar la misma petición |
| 409 | `schedule_conflict`, `business_rule_violation` | Reservados para la edición de recetas | Mostrar error de validación |
| 422 | `invalid_value` | Un valor incumple una regla (rango, formato) | Corregir el dato |
| 422 | `invalid_occurrence` | `scheduled_for` no coincide con una toma real | Usar **exactamente** el instante devuelto por la próxima toma, sin recalcularlo |
| 422 | `future_timestamp` | `recorded_at` está más de 5 min en el futuro | Revisar la hora del teléfono |

## `POST /api/v1/prescriptions/{prescription_id}/dose-logs`

Solo rol `patient`. Cuerpo:

```json
{
  "client_event_id": "uuid generado en el celular al crear el evento",
  "schedule_id": "uuid del horario",
  "status": "taken | skipped",
  "scheduled_for": "2026-12-04T13:00:00Z",
  "recorded_at": "2026-12-04T08:05:12-05:00"
}
```

- Las fechas **deben incluir zona horaria**; sin ella responde 422.
- `201` = creado. `200` = reintento idempotente del mismo evento (no es un error).

## Estrategia de reintentos offline

1. Al registrar una toma sin conexión, generar el `client_event_id` **una sola vez** y guardarlo junto al evento en la cola local.
2. Al recuperar internet, enviar la cola en orden. **Reenviar siempre el mismo payload y el mismo `client_event_id`.**
3. `200` o `201`: borrar de la cola.
4. Error de red, timeout o `5xx`: conservar y reintentar con espera creciente.
5. `401`: renovar el token y reintentar.
6. `404`, `409` (salvo `duplicate_client_event`) o `422`: el evento no se arregla reintentando. Sacarlo de la cola y, si corresponde, avisar al usuario.

## `GET /api/v1/patients/{patient_id}/next-dose`

Solo rol `patient`, y `patient_id` debe ser el del propio usuario (si no, 403 con `detail`).

```json
{
  "next_dose": {
    "scheduled_for": "2026-12-05T13:00:00Z",
    "items": [
      {
        "prescription_id": "uuid",
        "schedule_id": "uuid",
        "medication": "Losartán 50 mg",
        "pills": 1,
        "strength": null
      }
    ]
  }
}
```

- `items` agrupa **todos** los medicamentos de esa hora; mostrarlos juntos.
- `next_dose` es `null` si no hay tomas pendientes.
- Al registrar la toma, enviar `scheduled_for` **tal cual** lo devolvió este endpoint, y el `schedule_id` y `prescription_id` del item correspondiente.

## Recetas (DOS-63)

Solo rol `patient`. Todas las respuestas devuelven la **receta completa** actualizada.

| Método y ruta | OK | Descripción |
|---|---|---|
| `POST /api/v1/patients/{patient_id}/prescriptions` | 201 | Crear receta con horarios |
| `GET /api/v1/patients/{patient_id}/prescriptions?active_only=true` | 200 | Listar (por defecto solo activas) |
| `GET /api/v1/prescriptions/{prescription_id}` | 200 | Ver una receta |
| `PATCH /api/v1/prescriptions/{prescription_id}` | 200 | Editar nombre, dosis, concentración o fecha de fin |
| `POST /api/v1/prescriptions/{prescription_id}/deactivate` | 200 | Desactivar (idempotente) |
| `POST /api/v1/prescriptions/{prescription_id}/schedules` | 201 | Añadir un horario |
| `DELETE /api/v1/prescriptions/{prescription_id}/schedules/{schedule_id}` | 200 | Quitar un horario |

Crear:

```json
{
  "medication_name": "Metformina 850 mg",
  "pills": 1,
  "strength": "850 mg",
  "timezone": "America/Guayaquil",
  "start_date": "2026-12-04",
  "end_date": null,
  "schedules": [{ "dose_time": "08:00", "days": [0, 1, 2, 3, 4, 5, 6] }]
}
```

Reglas:

- `days`: `0` = lunes ... `6` = domingo. Si se omite, todos los días. `dose_time` es hora **local** (HH:MM).
- `start_date` es opcional: por defecto, hoy en la zona horaria del paciente.
- `timezone` (IANA) y `start_date` **no se pueden editar**; el `PATCH` con ellos devuelve 422. Para cambiarlos, crear otra receta.
- `PATCH`: un campo omitido no cambia; `strength` o `end_date` en `null` los borra.
- Límites: máximo 12 horarios por receta y 50 recetas activas por paciente (`409 business_rule_violation`).
- No se puede quitar el último horario (`409 business_rule_violation`). Un horario que coincide en hora y día con otro da `409 schedule_conflict`.
- Receta ajena o inexistente: `404 prescription_not_found`. `patient_id` de otro paciente en la ruta: `403`.
- Tras desactivar, la receta deja de aparecer en `next-dose`.

## Pastilleros (DOS-65)

Solo rol `patient`.

| Método y ruta | OK | Descripción |
|---|---|---|
| `POST /api/v1/patients/{patient_id}/dispensers` | 201 | Registrar un pastillero. Devuelve `device_id` y `credential` |
| `GET /api/v1/patients/{patient_id}/dispensers` | 200 | Listar los activos (sin credencial) |
| `POST /api/v1/dispensers/{device_id}/credential/rotate` | 200 | Credencial nueva (invalida la anterior y corta la conexión) |
| `DELETE /api/v1/dispensers/{device_id}` | 204 | Dar de baja |

Reglas:

- El `device_id` lo genera el servidor (`dosia-` + 12 caracteres hexadecimales). La app **no lo elige**.
- La `credential` aparece **solo** en la respuesta de registro y de rotación. La app debe mostrarla o transferirla al dispositivo en ese momento (por ejemplo, con un QR); no se puede recuperar después, solo rotar.
- `name`: de 1 a 60 caracteres (los espacios sobrantes se normalizan).
- Máximo 5 pastilleros activos por paciente (`409 dispenser_limit_reached`).
- Pastillero ajeno, inexistente o ya dado de baja: `404 dispenser_not_found`.
- `invalid_device_data` (422): nombre o `device_id` con formato inválido.
