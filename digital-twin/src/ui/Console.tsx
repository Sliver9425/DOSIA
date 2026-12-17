import type { ConsoleEntry, Direction } from '../state/useConsole'

const STYLE: Record<Direction, { arrow: string; color: string }> = {
  in: { arrow: '↓ backend', color: 'text-emerald-300' },
  out: { arrow: '↑ pastillero', color: 'text-sky-300' },
  sys: { arrow: '· sistema', color: 'text-amber-300' },
}

export function Console({ entries }: { entries: ConsoleEntry[] }) {
  if (entries.length === 0) {
    return <p className="text-xs text-slate-500">Aún no hay mensajes.</p>
  }
  return (
    <ol className="space-y-1.5">
      {entries.map((entry) => (
        <li key={entry.id} className="rounded bg-slate-950/70 p-1.5">
          <div className={`text-[10px] uppercase tracking-wide ${STYLE[entry.direction].color}`}>
            {STYLE[entry.direction].arrow} · {entry.at}
            {entry.note ? ` · ${entry.note}` : ''}
          </div>
          <pre className="whitespace-pre-wrap break-all font-mono text-[11px] text-slate-200">
            {entry.text}
          </pre>
        </li>
      ))}
    </ol>
  )
}