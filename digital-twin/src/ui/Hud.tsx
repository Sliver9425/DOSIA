import { useState } from 'react'
import type { Settings } from '../config'
import { STATUS_COLOR, STATUS_LABEL } from '../state/status'
import type { TwinApp } from '../state/useTwinApp'
import { Console } from './Console'

function Button({ label, onClick, active }: { label: string; onClick: () => void; active?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-md px-3 py-1.5 text-sm text-slate-100 ${
        active ? 'bg-sky-600 hover:bg-sky-500' : 'bg-slate-700 hover:bg-slate-600'
      }`}
    >
      {label}
    </button>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">{title}</h2>
      {children}
    </section>
  )
}

export function Hud({ app }: { app: TwinApp }) {
  const { state, status, settings, link, entries, autoDemo, setAutoDemo, actions } = app
  const [draft, setDraft] = useState<Settings>(settings)
  const demo = settings.mode === 'demo'
  const jammed = state.operational === 'jammed'

  const field = (key: 'backendUrl' | 'deviceId' | 'credential', label: string) => (
    <label className="block text-xs text-slate-400">
      {label}
      <input
        type={key === 'credential' ? 'password' : 'text'}
        value={draft[key]}
        onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
        className="mt-1 w-full rounded bg-slate-800 px-2 py-1 text-sm text-slate-100"
      />
    </label>
  )

  return (
    <aside className="absolute bottom-4 right-4 top-4 w-96 space-y-4 overflow-y-auto rounded-xl bg-slate-900/85 p-4 text-slate-100 backdrop-blur">
      <div className="flex items-center gap-2">
        <span className="h-3 w-3 rounded-full" style={{ backgroundColor: STATUS_COLOR[status] }} />
        <strong>{STATUS_LABEL[status]}</strong>
        <span className="ml-auto text-sm text-slate-300">Batería {state.battery}%</span>
      </div>
      <p className="text-sm text-slate-300">
        Compartimento {state.carouselIndex + 1} · {state.loaded.filter(Boolean).length}/6 cargados ·
        Bandeja: {state.trayPills}
      </p>

      <Section title="Conexión">
        <div className="flex gap-2">
          <Button
            label="Online"
            active={!demo}
            onClick={() => actions.applySettings({ ...settings, mode: 'online' })}
          />
          <Button
            label="Demo offline"
            active={demo}
            onClick={() => actions.applySettings({ ...settings, mode: 'demo' })}
          />
        </div>
        <p className="text-sm">{link.label}</p>
        {link.hint && <p className="text-xs text-amber-300">{link.hint}</p>}
        {!demo && (
          <div className="space-y-2">
            {field('backendUrl', 'Backend (ws://…)')}
            {field('deviceId', 'device_id')}
            {field('credential', 'Credencial (dsk_…)')}
            <Button label="Aplicar" onClick={() => actions.applySettings({ ...draft, mode: 'online' })} />
          </div>
        )}
        {demo && (
          <div className="space-y-2">
            <Button label="Simular orden del backend (DISPENSE_DOSE)" onClick={actions.simulateDispense} />
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={autoDemo} onChange={(e) => setAutoDemo(e.target.checked)} />
              Auto-demo (ciclo completo automático)
            </label>
          </div>
        )}
      </Section>

      <Section title="Fallos físicos">
        <div className="flex flex-wrap gap-2">
          <Button label="Simular retiro de pastilla" onClick={actions.takePill} />
          <Button label={jammed ? 'Resolver atasco' : 'Provocar atasco'} onClick={actions.toggleJam} />
          <Button label="Batería −20%" onClick={actions.batteryDrop} />
          <Button
            label={state.connected ? 'Desconexión' : 'Reconectar'}
            onClick={actions.toggleConnection}
          />
          <Button label="Rellenar" onClick={actions.refill} />
          <Button label="Reiniciar" onClick={actions.reset} />
        </div>
      </Section>

      <Section title="Consola (últimos 10 mensajes)">
        <Console entries={entries} />
      </Section>
    </aside>
  )
}