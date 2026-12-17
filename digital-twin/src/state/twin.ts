import {
  COMPARTMENT_COUNT,
  LOW_BATTERY_THRESHOLD,
  MAX_PILLS_PER_DISPENSE,
  type DispenserStatus,
  type OperationalState,
} from './status'

export interface TwinState {
  connected: boolean
  operational: OperationalState
  battery: number // 0..100
  carouselIndex: number // compartimento (0..5) frente a la salida
  loaded: boolean[] // qué compartimentos tienen pastilla
  trayPills: number // pastillas esperando en la bandeja
  trayDoseId: string | null // dosis a la que pertenecen las pastillas de la bandeja
  pendingPills: number // pastillas de la dosis en curso
  currentDoseId: string | null
}

export type TwinAction =
  | { type: 'DISPENSE'; doseId: string; pills: number; compartment: number | null } // compartment: 1..6
  | { type: 'DISPENSE_DONE' }
  | { type: 'PILL_TAKEN' }
  | { type: 'JAM' }
  | { type: 'CLEAR_JAM' }
  | { type: 'BATTERY_DROP'; points: number }
  | { type: 'SET_BATTERY'; percent: number }
  | { type: 'CONNECT' }
  | { type: 'DISCONNECT' }
  | { type: 'REFILL' }
  | { type: 'RESET' }

const MAX_TRAY_PILLS = 10

export function initialTwinState(): TwinState {
  return {
    connected: true,
    operational: 'idle',
    battery: 100,
    carouselIndex: 0,
    loaded: Array<boolean>(COMPARTMENT_COUNT).fill(true),
    trayPills: 0,
    trayDoseId: null,
    pendingPills: 0,
    currentDoseId: null,
  }
}

/** Estado efectivo (LED). Prioridad: desconectado > atasco > dispensando > batería baja > inactivo. */
export function effectiveStatus(state: TwinState): DispenserStatus {
  if (!state.connected) return 'disconnected'
  if (state.operational === 'jammed') return 'jammed'
  if (state.operational === 'dispensing') return 'dispensing'
  if (state.battery <= LOW_BATTERY_THRESHOLD) return 'low_battery'
  return 'idle'
}

function firstLoadedFrom(loaded: boolean[], from: number): number | null {
  for (let step = 0; step < COMPARTMENT_COUNT; step++) {
    const index = (from + step) % COMPARTMENT_COUNT
    if (loaded[index]) return index
  }
  return null
}

const clampBattery = (value: number) => Math.min(100, Math.max(0, Math.round(value)))

export function twinReducer(state: TwinState, action: TwinAction): TwinState {
  switch (action.type) {
    case 'DISPENSE': {
      if (state.operational !== 'idle') return state // ocupado o atascado: se ignora
      const target =
        action.compartment !== null
          ? action.compartment - 1
          : firstLoadedFrom(state.loaded, state.carouselIndex)
      if (target === null || !state.loaded[target]) {
        // Sin pastilla en el compartimento: el mecanismo se atasca
        return { ...state, operational: 'jammed', currentDoseId: action.doseId, pendingPills: 0 }
      }
      return {
        ...state,
        operational: 'dispensing',
        carouselIndex: target,
        currentDoseId: action.doseId,
        pendingPills: Math.min(Math.max(action.pills, 1), MAX_PILLS_PER_DISPENSE),
      }
    }
    case 'DISPENSE_DONE': {
      if (state.operational !== 'dispensing') return state
      return {
        ...state,
        operational: 'idle',
        loaded: state.loaded.map((isLoaded, i) => (i === state.carouselIndex ? false : isLoaded)),
        trayPills: Math.min(state.trayPills + state.pendingPills, MAX_TRAY_PILLS),
        trayDoseId: state.currentDoseId,
        currentDoseId: null,
        pendingPills: 0,
      }
    }
    case 'PILL_TAKEN':
      return state.trayPills > 0 ? { ...state, trayPills: 0, trayDoseId: null } : state
    case 'JAM':
      return { ...state, operational: 'jammed', pendingPills: 0 }
    case 'CLEAR_JAM':
      return state.operational === 'jammed'
        ? { ...state, operational: 'idle', currentDoseId: null }
        : state
    case 'BATTERY_DROP':
      return { ...state, battery: clampBattery(state.battery - action.points) }
    case 'SET_BATTERY':
      return { ...state, battery: clampBattery(action.percent) }
    case 'CONNECT':
      return { ...state, connected: true }
    case 'DISCONNECT':
      return { ...state, connected: false }
    case 'REFILL':
      return { ...state, loaded: Array<boolean>(COMPARTMENT_COUNT).fill(true) }
    case 'RESET':
      return initialTwinState()
  }
}