import type { ActionDispatch } from 'react'
import { STATUS_COLOR, STATUS_LABEL, type DispenserStatus } from '../state/status'
import type { TwinAction, TwinState } from '../state/twin'

interface ControlsProps {
  state: TwinState
  status: DispenserStatus
  dispatch: ActionDispatch<[action: TwinAction]>
}

function Button({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="rounded-md bg-slate-700 px-3 py-1.5 text-sm text-slate-100 hover:bg-slate-600"
    >
      {label}
    </button>
  )
}

export function Controls({ state, status, dispatch }: ControlsProps) {
  const jammed = state.operational === 'jammed'
  return (
    <aside className="absolute left-4 top-4 w-64 space-y-3 rounded-xl bg-slate-900/80 p-4 text-slate-100 backdrop-blur">
      <div className="flex items-center gap-2">
        <span className="h-3 w-3 rounded-full" style={{ backgroundColor: STATUS_COLOR[status] }} />
        <strong>{STATUS_LABEL[status]}</strong>
      </div>
      <p className="text-sm text-slate-300">
        Batería {state.battery}% · Compartimento {state.carouselIndex + 1} ·{' '}
        {state.loaded.filter(Boolean).length}/6 cargados · Bandeja: {state.trayPills}
      </p>
      <div className="flex flex-wrap gap-2">
        <Button
          label="Dispensar"
          onClick={() =>
            dispatch({ type: 'DISPENSE', doseId: crypto.randomUUID(), pills: 1, compartment: null })
          }
        />
        <Button label="Retirar pastilla" onClick={() => dispatch({ type: 'PILL_TAKEN' })} />
        <Button
          label={jammed ? 'Resolver atasco' : 'Provocar atasco'}
          onClick={() => dispatch({ type: jammed ? 'CLEAR_JAM' : 'JAM' })}
        />
        <Button label="Batería −20%" onClick={() => dispatch({ type: 'BATTERY_DROP', points: 20 })} />
        <Button
          label={state.connected ? 'Desconectar' : 'Conectar'}
          onClick={() => dispatch({ type: state.connected ? 'DISCONNECT' : 'CONNECT' })}
        />
        <Button label="Rellenar" onClick={() => dispatch({ type: 'REFILL' })} />
        <Button label="Reiniciar" onClick={() => dispatch({ type: 'RESET' })} />
      </div>
    </aside>
  )
}