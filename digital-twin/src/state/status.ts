export type DispenserStatus = 'idle' | 'dispensing' | 'jammed' | 'low_battery' | 'disconnected'
export type OperationalState = 'idle' | 'dispensing' | 'jammed'

export const COMPARTMENT_COUNT = 6
export const LOW_BATTERY_THRESHOLD = 20
export const MAX_PILLS_PER_DISPENSE = 5

// Verde = idle, azul = dispensando, rojo = atasco, amarillo = batería baja, gris = desconectado
export const STATUS_COLOR: Record<DispenserStatus, string> = {
  idle: '#22c55e',
  dispensing: '#3b82f6',
  jammed: '#ef4444',
  low_battery: '#eab308',
  disconnected: '#6b7280',
}

export const STATUS_LABEL: Record<DispenserStatus, string> = {
  idle: 'Listo',
  dispensing: 'Dispensando',
  jammed: 'Atasco',
  low_battery: 'Batería baja',
  disconnected: 'Desconectado',
}