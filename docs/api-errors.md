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
