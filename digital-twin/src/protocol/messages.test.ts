import { describe, expect, it } from 'vitest'
import { buildEnvelope, parseServerMessage } from './messages'

const dispense = (payload: Record<string, unknown>) =>
  JSON.stringify({ type: 'DISPENSE_DOSE', id: 'x', sent_at: '2026-12-14T12:00:00Z', payload })

describe('mensajes del backend', () => {
  it('acepta las órdenes del contrato', () => {
    expect(parseServerMessage(dispense({ dose_id: 'd1', pills: 2, compartment: 3 }))).toEqual({
      type: 'DISPENSE_DOSE',
      payload: { dose_id: 'd1', pills: 2, compartment: 3 },
    })
    expect(parseServerMessage(dispense({ dose_id: 'd1', pills: 1, compartment: null }))?.type).toBe(
      'DISPENSE_DOSE',
    )
    expect(parseServerMessage(dispense({ dose_id: 'd1', pills: 1 }))).toEqual({
      type: 'DISPENSE_DOSE',
      payload: { dose_id: 'd1', pills: 1, compartment: null },
    })
    expect(parseServerMessage('{"type":"PING","payload":{}}')).toEqual({ type: 'PING', payload: {} })
    const error = '{"type":"ERROR","payload":{"code":"invalid_message","message":"bad"}}'
    expect(parseServerMessage(error)?.type).toBe('ERROR')
  })

  it('rechaza lo que incumple el contrato', () => {
    const invalid = [
      'no es json',
      '[]',
      '{"type":"OTRA","payload":{}}',
      '{"type":"PING"}',
      dispense({ dose_id: '', pills: 1 }),
      dispense({ dose_id: 'd1', pills: 0 }),
      dispense({ dose_id: 'd1', pills: 1.5 }),
      dispense({ dose_id: 'd1', pills: 1, compartment: 7 }),
      dispense({ dose_id: 'd1', pills: 1, compartment: 0 }),
      '{"type":"ERROR","payload":{"code":1}}',
    ]
    for (const raw of invalid) expect(parseServerMessage(raw)).toBeNull()
  })
})

describe('mensajes del pastillero', () => {
  it('construyen el sobre común con id y hora UTC', () => {
    const envelope = buildEnvelope(
      { type: 'DOSE_TAKEN', payload: { dose_id: 'd1' } },
      new Date('2026-12-14T12:00:00Z'),
      'id-1',
    )
    expect(envelope).toEqual({
      type: 'DOSE_TAKEN',
      id: 'id-1',
      sent_at: '2026-12-14T12:00:00.000Z',
      payload: { dose_id: 'd1' },
    })
  })
})