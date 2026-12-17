import { describe, expect, it } from 'vitest'
import { MAX_DELAY_MS, reconnectDelay, shouldReconnect } from './reconnect'

describe('reconexión', () => {
  it('la espera crece de forma exponencial, se limita a 30 s y lleva aleatoriedad', () => {
    const max = () => 1 // sin reducción
    expect([0, 1, 2, 3].map((attempt) => reconnectDelay(attempt, max))).toEqual([1000, 2000, 4000, 8000])
    expect(reconnectDelay(10, max)).toBe(MAX_DELAY_MS)
    expect(reconnectDelay(0, () => 0)).toBe(500) // el mínimo es la mitad
    expect(reconnectDelay(10, () => 0)).toBe(MAX_DELAY_MS / 2)
  })

  it('no reconecta si fue reemplazado (4001) o revocado (4003)', () => {
    expect(shouldReconnect(4001)).toBe(false)
    expect(shouldReconnect(4003)).toBe(false)
    for (const code of [1000, 1006, 1008, 1011]) expect(shouldReconnect(code)).toBe(true)
  })
})