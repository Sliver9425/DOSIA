import { useEffect, useReducer } from 'react'
import { DISPENSE_MS } from './timing'
import { effectiveStatus, initialTwinState, twinReducer } from './twin'

export function useTwin() {
  const [state, dispatch] = useReducer(twinReducer, undefined, initialTwinState)

  // Al empezar a dispensar, la dosis se completa cuando terminan el giro y la caída
  useEffect(() => {
    if (state.operational !== 'dispensing') return
    const timer = window.setTimeout(() => dispatch({ type: 'DISPENSE_DONE' }), DISPENSE_MS)
    return () => window.clearTimeout(timer) // un atasco a mitad cancela el temporizador
  }, [state.operational, state.currentDoseId])

  return { state, dispatch, status: effectiveStatus(state) }
}