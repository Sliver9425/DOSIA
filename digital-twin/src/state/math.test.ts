import { describe, expect, it } from 'vitest'
import { compartmentCenterAngle, SEGMENT, shortestAngleDelta, TAU } from './math'

describe('geometría del carrusel', () => {
  it('cada compartimento ocupa 60° y su centro está en la mitad', () => {
    expect(SEGMENT).toBeCloseTo(Math.PI / 3)
    expect(compartmentCenterAngle(0)).toBeCloseTo(Math.PI / 6)
    expect(compartmentCenterAngle(5)).toBeCloseTo(TAU - Math.PI / 6)
  })

  it('el giro más corto elige el sentido contrario cuando es más corto', () => {
    expect(shortestAngleDelta(0.1, 0.4)).toBeCloseTo(0.3)
    expect(shortestAngleDelta(0, (3 * Math.PI) / 2)).toBeCloseTo(-Math.PI / 2)
    expect(shortestAngleDelta(6, 0.2)).toBeCloseTo(0.2 + TAU - 6)
  })
})