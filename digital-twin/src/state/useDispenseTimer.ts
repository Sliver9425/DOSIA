import { useEffect, type ActionDispatch } from 'react'
import { DISPENSE_MS } from './timing'
import type { TwinAction, TwinState } from './twin'

/** Al empezar a dispensar, la dosis se completa cuando terminan el giro y la caída. */
export function useDispenseTimer(state: TwinState, dispatch: ActionDispatch<[action: TwinAction]>) {
  useEffect(() => {
    if (state.operational !== 'dispensing') return
    const timer = window.setTimeout(() => dispatch({ type: 'DISPENSE_DONE' }), DISPENSE_MS)
    return () => window.clearTimeout(timer) // un atasco a mitad cancela el temporizador
  }, [state.operational, state.currentDoseId, dispatch])
}