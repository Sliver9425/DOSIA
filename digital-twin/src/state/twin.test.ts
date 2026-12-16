import { describe, expect, it } from 'vitest'
import { LOW_BATTERY_THRESHOLD, STATUS_COLOR, type DispenserStatus } from './status'
import { effectiveStatus, initialTwinState, twinReducer, type TwinAction } from './twin'

const run = (actions: TwinAction[]) => actions.reduce(twinReducer, initialTwinState())
const dispense = (compartment: number | null = null, pills = 1): TwinAction => ({
  type: 'DISPENSE',
  doseId: 'dose-1',
  pills,
  compartment,
})

describe('estado efectivo', () => {
  it('respeta la prioridad desconectado > atasco > dispensando > batería baja > inactivo', () => {
    const base = initialTwinState()
    expect(effectiveStatus(base)).toBe('idle')
    const low = { ...base, battery: LOW_BATTERY_THRESHOLD }
    expect(effectiveStatus(low)).toBe('low_battery')
    expect(effectiveStatus({ ...low, operational: 'dispensing' })).toBe('dispensing')
    expect(effectiveStatus({ ...low, operational: 'jammed' })).toBe('jammed')
    expect(effectiveStatus({ ...low, operational: 'jammed', connected: false })).toBe('disconnected')
    expect(effectiveStatus({ ...base, battery: LOW_BATTERY_THRESHOLD + 1 })).toBe('idle')
  })

  it('asigna un color distinto a cada estado', () => {
    const statuses = Object.keys(STATUS_COLOR) as DispenserStatus[]
    expect(statuses).toHaveLength(5)
    expect(new Set(Object.values(STATUS_COLOR)).size).toBe(5)
    expect(STATUS_COLOR.idle).toBe('#22c55e')
  })
})

describe('dispensar', () => {
  it('gira al compartimento pedido (1..6), vacía su pastilla y deja la dosis en la bandeja', () => {
    const dispensing = run([dispense(3, 2)])
    expect(dispensing.operational).toBe('dispensing')
    expect(dispensing.carouselIndex).toBe(2)

    const done = twinReducer(dispensing, { type: 'DISPENSE_DONE' })
    expect(done.operational).toBe('idle')
    expect(done.loaded[2]).toBe(false)
    expect(done.trayPills).toBe(2)
    expect(done.pendingPills).toBe(0)
  })

  it('con compartimento nulo elige el siguiente cargado', () => {
    const first = run([dispense(), { type: 'DISPENSE_DONE' }])
    expect(first.loaded[0]).toBe(false)
    const second = twinReducer(first, dispense())
    expect(second.carouselIndex).toBe(1)
  })

  it('se atasca si el compartimento está vacío o no queda ninguna pastilla', () => {
    const emptied = run([dispense(1), { type: 'DISPENSE_DONE' }])
    expect(twinReducer(emptied, dispense(1)).operational).toBe('jammed')

    let empty = initialTwinState()
    for (let i = 0; i < 6; i++) {
      empty = [dispense(), { type: 'DISPENSE_DONE' } as TwinAction].reduce(twinReducer, empty)
    }
    expect(empty.loaded.every((isLoaded) => !isLoaded)).toBe(true)
    expect(twinReducer(empty, dispense()).operational).toBe('jammed')
  })

  it('ignora órdenes de dispensar si no está libre y limita las pastillas a 1..5', () => {
    const busy = run([dispense(1)])
    expect(twinReducer(busy, dispense(2))).toBe(busy)
    expect(run([dispense(1, 99)]).pendingPills).toBe(5)
    expect(run([dispense(1, 0)]).pendingPills).toBe(1)
  })
})

describe('fallos físicos', () => {
  it('permite retirar la pastilla, atascar y desatascar', () => {
    const inTray = run([dispense(1), { type: 'DISPENSE_DONE' }])
    expect(twinReducer(inTray, { type: 'PILL_TAKEN' }).trayPills).toBe(0)

    const jammed = twinReducer(initialTwinState(), { type: 'JAM' })
    expect(jammed.operational).toBe('jammed')
    expect(twinReducer(jammed, { type: 'CLEAR_JAM' }).operational).toBe('idle')
  })

  it('la batería nunca baja de 0 ni sube de 100, y desconectar/rellenar/reiniciar funcionan', () => {
    const drained = run([
      { type: 'BATTERY_DROP', points: 70 },
      { type: 'BATTERY_DROP', points: 70 },
    ])
    expect(drained.battery).toBe(0)
    expect(twinReducer(drained, { type: 'SET_BATTERY', percent: 250 }).battery).toBe(100)

    expect(twinReducer(initialTwinState(), { type: 'DISCONNECT' }).connected).toBe(false)
    const refilled = run([dispense(1), { type: 'DISPENSE_DONE' }, { type: 'REFILL' }])
    expect(refilled.loaded.every(Boolean)).toBe(true)
    expect(run([{ type: 'JAM' }, { type: 'RESET' }])).toEqual(initialTwinState())
  })
})