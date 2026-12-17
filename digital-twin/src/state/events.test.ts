import { describe, expect, it } from 'vitest'
import { deriveDeviceEvents } from './events'
import { initialTwinState, twinReducer, type TwinAction } from './twin'

const apply = (action: TwinAction, from = initialTwinState()) => twinReducer(from, action)
const dispense: TwinAction = { type: 'DISPENSE', doseId: 'd1', pills: 1, compartment: null }

describe('eventos hacia el backend', () => {
  it('DOSE_DISPENSED al terminar de dispensar, con el id de la dosis', () => {
    const start = initialTwinState()
    const dispensing = apply(dispense, start)
    expect(deriveDeviceEvents(start, dispensing)).toEqual([])

    const done = apply({ type: 'DISPENSE_DONE' }, dispensing)
    expect(deriveDeviceEvents(dispensing, done)).toEqual([
      { type: 'DOSE_DISPENSED', payload: { dose_id: 'd1' } },
    ])
  })

  it('DOSE_TAKEN solo si había pastillas en la bandeja', () => {
    const inTray = apply({ type: 'DISPENSE_DONE' }, apply(dispense))
    const taken = apply({ type: 'PILL_TAKEN' }, inTray)
    expect(deriveDeviceEvents(inTray, taken)).toEqual([
      { type: 'DOSE_TAKEN', payload: { dose_id: 'd1' } },
    ])
    const empty = initialTwinState()
    expect(deriveDeviceEvents(empty, apply({ type: 'PILL_TAKEN' }, empty))).toEqual([])
  })

  it('JAM_DETECTED con el id de la dosis, o null si el atasco no está ligado a una dosis', () => {
    const dispensing = apply(dispense)
    expect(deriveDeviceEvents(dispensing, apply({ type: 'JAM' }, dispensing))).toEqual([
      { type: 'JAM_DETECTED', payload: { dose_id: 'd1' } },
    ])

    const idle = apply({ type: 'DISPENSE_DONE' }, dispensing)
    const jammed = apply({ type: 'JAM' }, idle)
    expect(deriveDeviceEvents(idle, jammed)).toEqual([
      { type: 'JAM_DETECTED', payload: { dose_id: null } },
    ])
    expect(deriveDeviceEvents(jammed, apply({ type: 'JAM' }, jammed))).toEqual([]) // sin duplicar
    expect(apply({ type: 'CLEAR_JAM' }, apply(dispense, apply({ type: 'JAM' }))).currentDoseId).toBeNull()
  })
})