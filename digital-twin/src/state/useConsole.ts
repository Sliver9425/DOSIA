import { useCallback, useRef, useState } from 'react'

export const MAX_CONSOLE_ENTRIES = 10

export type Direction = 'in' | 'out' | 'sys'

export interface ConsoleEntry {
  id: number
  direction: Direction
  text: string
  note?: string
  at: string
}

/** Consola con los últimos 10 mensajes (JSON recibido y enviado, y avisos del sistema). */
export function useConsole() {
  const [entries, setEntries] = useState<ConsoleEntry[]>([])
  const counter = useRef(0)

  const log = useCallback((direction: Direction, text: string, note?: string) => {
    counter.current += 1
    const entry: ConsoleEntry = {
      id: counter.current,
      direction,
      text,
      note,
      at: new Date().toLocaleTimeString(),
    }
    setEntries((previous) => [...previous, entry].slice(-MAX_CONSOLE_ENTRIES))
  }, [])

  return { entries, log }
}