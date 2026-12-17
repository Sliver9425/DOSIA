import { useEffect, type ActionDispatch } from 'react'
import type { TwinAction, TwinState } from './twin'

/** Recorre el ciclo completo solo: dispensar, retirar la pastilla, desatascar y rellenar. */
export function useAutoDemo(
  enabled: boolean,
  state: TwinState,
  dispatch: ActionDispatch<[action: TwinAction]>,
  triggerDispense: () => void,
) {
  useEffect(() => {
    if (!enabled || state.operational === 'dispensing') return
    let delay = 3000
    let step: () => void
    if (state.operational === 'jammed') {
      step = () => dispatch({ type: 'CLEAR_JAM' })
    } else if (state.trayPills > 0) {
      delay = 4000
      step = () => dispatch({ type: 'PILL_TAKEN' })
    } else if (state.loaded.every((isLoaded) => !isLoaded)) {
      step = () => dispatch({ type: 'REFILL' })
    } else {
      step = triggerDispense
    }
    const timer = window.setTimeout(step, delay)
    return () => window.clearTimeout(timer)
  }, [enabled, state, dispatch, triggerDispense])
}