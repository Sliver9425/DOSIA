# Dosia · Glosario (Lenguaje Ubicuo)

> Los nombres del código y de la API deben coincidir con esta tabla. Si aparece un término nuevo en una conversación de negocio, se añade aquí antes de programarlo.

| Término (ES) | En el código | Definición | Contexto |
|---|---|---|---|
| Paciente | `patient`, `PatientId` | Adulto mayor que toma la medicación. Rol `patient`. | Transversal |
| Cuidador | `caregiver` | Persona que supervisa al paciente y recibe alertas. Rol `caregiver`. | Transversal |
| Receta | `Prescription` | Indicación de un medicamento para un paciente, con dosis, horarios, zona horaria y vigencia. Raíz del agregado. | prescription |
| Medicamento | `MedicationName` | Nombre normalizado del fármaco (2 a 120 caracteres). | prescription |
| Dosis | `Dosage` | Cantidad de pastillas por toma (1 a `MAX_PILLS_PER_DOSE`) y concentración opcional (ej. "50 mg"). | prescription |
| Horario | `Schedule` | Hora local del día y días de la semana en que se toma. No puede solaparse con otro de la misma receta. | prescription |
| Vigencia | `start_date`, `end_date`, `is_active_on()` | Rango de fechas en que la receta aplica. | prescription |
| Toma | dose | Momento concreto en que el paciente debe tomar su dosis (horario + fecha). | prescription |
| Registro de toma | `DoseLog` | Registro inmutable de lo ocurrido en una toma: tomada, omitida o perdida. | prescription |
| Estado de toma | `DoseStatus` | `taken`, `skipped`, `missed`. | prescription |
| Origen del registro | `DoseSource` | `app` (celular) o `dispenser` (pastillero). | prescription |
| Hora programada | `scheduled_for` | Instante (UTC) en que la toma debía ocurrir. | prescription |
| Hora real | `recorded_at` | Instante (UTC) en que ocurrió de verdad, según el dispositivo. Puede ser anterior a cuando llega al servidor. | prescription |
| Evento del cliente | `client_event_id` | UUID generado en el celular. Garantiza que un mismo registro enviado dos veces no se duplique (idempotencia). | prescription |
| Próxima toma | `next_dose` | Siguiente instante programado a partir de un momento dado. | prescription |
| Pastillero | `Dispenser` | Dispositivo IoT que guarda y dispensa las pastillas. | dispenser_iot |
| Compartimento | compartment | Cada una de las 6 divisiones del carrusel. | dispenser_iot |
| Telemetría | `Telemetry` | Datos periódicos del pastillero: batería, estado, conexión. | dispenser_iot |
| Batería en días | `battery_days` | Autonomía estimada restante, calculada desde la telemetría. | dispenser_iot |
| Atasco | `JAM_DETECTED` | Fallo mecánico: la pastilla no sale. | dispenser_iot |
| Asistente | `assistant` | Servicio de IA que responde dudas sobre medicación en lenguaje sencillo. | assistant |
| Alerta de peligro | `is_danger_alert` | Marca que una respuesta describe una interacción potencialmente peligrosa. | assistant |
| Proveedor usado | `provider_used` | Qué modelo respondió: `groq` u `ollama`. | assistant |
| Franja de toma | `NextDoseSlot` | Conjunto de medicamentos que deben tomarse en el mismo instante. | prescription |
| Estado del pastillero | `DispenserStatus` | Estado efectivo que muestra el LED: `idle` (verde), `dispensing` (azul), `jammed` (rojo), `low_battery` (amarillo), `disconnected` (gris). Prioridad: desconectado > atascado > dispensando > batería baja > inactivo. | dispenser_iot |
| Estado operativo | `OperationalState` | Estado físico que reporta el propio dispositivo: `idle`, `dispensing` o `jammed`. | dispenser_iot |
| Latido | `TELEMETRY_HEARTBEAT`, `TelemetryReading` | Lectura periódica del pastillero (batería y estado operativo). Más de 90 s sin latido = desconectado. | dispenser_iot |
| Batería baja | `LOW_BATTERY_THRESHOLD` | Nivel de batería igual o inferior al 20 %. | dispenser_iot |
| Pronóstico de batería | `estimate_battery_days` | Días estimados de autonomía según el ritmo de descarga desde la última recarga; vacío si no hay datos suficientes. | dispenser_iot |
