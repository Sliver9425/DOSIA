export const BASE_DELAY_MS = 1000
export const MAX_DELAY_MS = 30_000
export const REPLACED_CODE = 4001 // otra conexión con el mismo device_id te sustituyó
export const REVOKED_CODE = 4003 // credencial rotada o pastillero dado de baja

/** Espera exponencial de 1 s a 30 s, con entre 50 % y 100 % de aleatoriedad. */
export function reconnectDelay(attempt: number, random: () => number = Math.random): number {
  const exponential = Math.min(MAX_DELAY_MS, BASE_DELAY_MS * 2 ** attempt)
  return Math.round(exponential * (0.5 + random() * 0.5))
}

/** Tras estos cierres no se reconecta solo: hacerlo provocaría un bucle o sería inútil. */
export function shouldReconnect(closeCode: number): boolean {
  return closeCode !== REPLACED_CODE && closeCode !== REVOKED_CODE
}