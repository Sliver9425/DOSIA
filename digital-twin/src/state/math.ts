import { COMPARTMENT_COUNT } from './status'

export const TAU = Math.PI * 2
export const SEGMENT = TAU / COMPARTMENT_COUNT

/** Ángulo (desde +Z, hacia +X) del centro de un compartimento dentro del carrusel. */
export function compartmentCenterAngle(index: number): number {
  return (index + 0.5) * SEGMENT
}

/** Giro más corto (con signo) para ir de `from` a `to`, en el rango [-PI, PI). */
export function shortestAngleDelta(from: number, to: number): number {
  return ((((to - from + Math.PI) % TAU) + TAU) % TAU) - Math.PI
}