import { COMPARTMENT_COUNT, type OperationalState } from '../state/status'

// Backend -> pastillero
export type ServerMessage =
  | { type: 'DISPENSE_DOSE'; payload: { dose_id: string; pills: number; compartment: number | null } }
  | { type: 'PING'; payload: Record<string, never> }
  | { type: 'ERROR'; payload: { code: string; message: string } }

// Pastillero -> backend
export type ClientMessage =
  | { type: 'TELEMETRY_HEARTBEAT'; payload: { battery_percent: number; state: OperationalState } }
  | { type: 'DOSE_DISPENSED'; payload: { dose_id: string } }
  | { type: 'DOSE_TAKEN'; payload: { dose_id: string } }
  | { type: 'JAM_DETECTED'; payload: { dose_id: string | null } }

export interface Envelope {
  type: string
  id: string
  sent_at: string
  payload: unknown
}

/** Sobre común del contrato: { type, id, sent_at (UTC), payload }. */
export function buildEnvelope(
  message: ClientMessage,
  now: Date = new Date(),
  id: string = crypto.randomUUID(),
): Envelope {
  return { type: message.type, id, sent_at: now.toISOString(), payload: message.payload }
}

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)

/** Valida un mensaje del backend. Devuelve null si no cumple el contrato. */
export function parseServerMessage(raw: string): ServerMessage | null {
  let data: unknown
  try {
    data = JSON.parse(raw)
  } catch {
    return null
  }
  if (!isRecord(data) || typeof data.type !== 'string' || !isRecord(data.payload)) return null
  const { payload } = data

  switch (data.type) {
    case 'DISPENSE_DOSE': {
      const { dose_id: doseId, pills } = payload
      const compartment = payload.compartment ?? null
      if (typeof doseId !== 'string' || doseId === '') return null
      if (typeof pills !== 'number' || !Number.isInteger(pills) || pills < 1) return null
      const validCompartment =
        compartment === null ||
        (typeof compartment === 'number' &&
          Number.isInteger(compartment) &&
          compartment >= 1 &&
          compartment <= COMPARTMENT_COUNT)
      if (!validCompartment) return null
      return { type: 'DISPENSE_DOSE', payload: { dose_id: doseId, pills, compartment } }
    }
    case 'PING':
      return { type: 'PING', payload: {} }
    case 'ERROR': {
      const { code, message } = payload
      if (typeof code !== 'string' || typeof message !== 'string') return null
      return { type: 'ERROR', payload: { code, message } }
    }
    default:
      return null
  }
}