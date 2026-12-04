# Dosia · Mapa de contextos

Tres bounded contexts con modelos propios. Ninguno importa clases internas de otro: se comunican por **puertos** (interfaces del dominio) y **eventos de dominio**. Las capas de cada contexto están en `backend/app/contexts/<contexto>/`.

```mermaid
flowchart LR
    SK["Shared Kernel (app/core): seguridad, errores, config"]
    P["prescription"]
    D["dispenser_iot"]
    A["assistant"]

    P -->|"DispenserGateway: dispensar dosis"| D
    D -->|"eventos: DoseTaken, JamDetected, BatteryLow"| P
    A -->|"puerto de lectura: medicación activa del paciente"| P

    SK -.-> P
    SK -.-> D
    SK -.-> A
```

## Relaciones

| Origen | Destino | Mecanismo | Estado |
|---|---|---|---|
| prescription | dispenser_iot | Puerto `DispenserGateway` (implementado por `WebSocketConnectionManager`) | Previsto (DOS-20) |
| dispenser_iot | prescription | Evento `DoseTaken` -> caso de uso que crea un `DoseLog` con `source=dispenser` | Previsto (DOS-17/21) |
| assistant | prescription | Puerto de lectura propio del asistente; traduce a su modelo (Anti-Corruption Layer) | Previsto (DOS-28) |

## Shared Kernel (`app/core`)

- `security`: `AuthenticatedUser`, `Role`, validación de JWT.
- `errors`: `DomainError`, base de los errores de negocio.
- `config` y `database`: infraestructura compartida.

El Shared Kernel es deliberadamente pequeño. Nada de negocio entra aquí.

## Reglas

1. `domain` no importa frameworks; `application` solo importa `domain` (test `test_architecture.py`).
2. Un contexto no importa `domain`, `application` ni `infrastructure` de otro. Si lo necesita, define un puerto.
3. Los agregados se referencian entre sí por ID, nunca por objeto (`DoseLog` guarda `prescription_id`).
4. Los adaptadores de IA traducen errores de SDK a excepciones de dominio; el orquestador decide el fallback sin conocer `httpx`.
