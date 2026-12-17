import type { ClientMessage } from '../protocol/messages'
import type { TwinState } from './twin'

/** Mensajes que el pastillero debe enviar al backend por una transición de estado. */
export function deriveDeviceEvents(previous: TwinState, next: TwinState): ClientMessage[] {
  const events: ClientMessage[] = []
  if (previous.operational === 'dispensing' && next.operational === 'idle' && next.trayDoseId) {
    events.push({ type: 'DOSE_DISPENSED', payload: { dose_id: next.trayDoseId } })
  }
  if (previous.operational !== 'jammed' && next.operational === 'jammed') {
    events.push({ type: 'JAM_DETECTED', payload: { dose_id: next.currentDoseId } })
  }
  if (previous.trayPills > 0 && next.trayPills === 0 && previous.trayDoseId) {
    events.push({ type: 'DOSE_TAKEN', payload: { dose_id: previous.trayDoseId } })
  }
  return events
}