import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { buildSocketUrl, loadSettings, saveSettings, type Settings } from '../config'
import { useDeviceSocket, type SocketStatus } from '../net/useDeviceSocket'
import { buildEnvelope, type ClientMessage, type ServerMessage } from '../protocol/messages'
import { deriveDeviceEvents } from './events'
import { useAutoDemo } from './useAutoDemo'
import { useConsole } from './useConsole'
import { useDispenseTimer } from './useDispenseTimer'
import { effectiveStatus, initialTwinState, twinReducer } from './twin'

const HEARTBEAT_MS = 30_000

interface LinkInfo {
  label: string
  hint: string | null
}

function describeLink(
  settings: Settings,
  connected: boolean,
  status: SocketStatus,
  attempt: number,
  closeCode: number | null,
  hasUrl: boolean,
): LinkInfo {
  if (settings.mode === 'demo') {
    return { label: connected ? 'Modo demo (sin backend)' : 'Modo demo: desconectado', hint: null }
  }
  if (!hasUrl) return { label: 'Faltan device_id o credencial', hint: 'Complétalos y pulsa «Aplicar»' }
  if (!connected) return { label: 'Desconectado manualmente', hint: null }
  switch (status) {
    case 'open':
      return { label: 'Conectado al backend', hint: null }
    case 'connecting':
      return { label: 'Conectando…', hint: null }
    case 'waiting':
      return {
        label: `Reconectando (intento ${attempt})…`,
        hint:
          attempt >= 3
            ? 'Comprueba que el backend esté en marcha y que el device_id y la credencial sean correctos'
            : null,
      }
    case 'stopped':
      return {
        label: `Detenido (código ${closeCode})`,
        hint:
          closeCode === 4003
            ? 'La credencial se rotó o el pastillero se dio de baja'
            : 'Otra conexión con este device_id te reemplazó',
      }
    default:
      return { label: 'Inactivo', hint: null }
  }
}

export function useTwinApp() {
  const [state, dispatch] = useReducer(twinReducer, undefined, initialTwinState)
  const [settings, setSettings] = useState<Settings>(loadSettings)
  const [autoDemo, setAutoDemo] = useState(false)
  const { entries, log } = useConsole()
  useDispenseTimer(state, dispatch)

  const demo = settings.mode === 'demo'
  const url = buildSocketUrl(settings)
  const socketEnabled = !demo && state.connected && url !== null

  // Referencias para que los manejadores siempre vean el último estado sin recrearse
  const stateRef = useRef(state)
  const demoRef = useRef(demo)
  const socketSendRef = useRef<(raw: string) => boolean>(() => false)
  useEffect(() => {
    stateRef.current = state
    demoRef.current = demo
  })

  const send = useCallback(
    (message: ClientMessage) => {
      const raw = JSON.stringify(buildEnvelope(message))
      log('out', raw)
      if (!demoRef.current && !socketSendRef.current(raw)) {
        log('sys', 'No enviado: sin conexión con el backend')
      }
    },
    [log],
  )

  const sendHeartbeat = useCallback(() => {
    const { battery, operational } = stateRef.current
    send({ type: 'TELEMETRY_HEARTBEAT', payload: { battery_percent: battery, state: operational } })
  }, [send])

  const onMessage = useCallback(
    (message: ServerMessage | null, raw: string) => {
      log('in', raw)
      if (message === null) {
        log('sys', 'Mensaje ignorado: no cumple el contrato')
      } else if (message.type === 'DISPENSE_DOSE') {
        dispatch({
          type: 'DISPENSE',
          doseId: message.payload.dose_id,
          pills: message.payload.pills,
          compartment: message.payload.compartment,
        })
      } else if (message.type === 'PING') {
        sendHeartbeat()
      }
    },
    [log, sendHeartbeat],
  )

  const socket = useDeviceSocket({ url, enabled: socketEnabled, onMessage })
  useEffect(() => {
    socketSendRef.current = socket.send
  }, [socket.send])

  const live = demo ? state.connected : socketEnabled && socket.status === 'open'
  const status = effectiveStatus({ ...state, connected: live })

  // Eventos físicos (dosis dispensada, atasco, pastilla retirada) hacia el backend
  const previous = useRef(state)
  useEffect(() => {
    deriveDeviceEvents(previous.current, state).forEach(send)
    previous.current = state
  }, [state, send])

  // Latido al conectar, ante cambios de estado o batería, y cada 30 s
  useEffect(() => {
    if (live) sendHeartbeat()
  }, [live, state.operational, state.battery, sendHeartbeat])
  useEffect(() => {
    if (!live) return
    const timer = window.setInterval(sendHeartbeat, HEARTBEAT_MS)
    return () => window.clearInterval(timer)
  }, [live, sendHeartbeat])

  /** Simula una orden DISPENSE_DOSE del backend (modo demo). */
  const simulateDispense = useCallback(() => {
    const doseId = crypto.randomUUID()
    const envelope = {
      type: 'DISPENSE_DOSE',
      id: crypto.randomUUID(),
      sent_at: new Date().toISOString(),
      payload: { dose_id: doseId, pills: 1, compartment: null },
    }
    log('in', JSON.stringify(envelope), 'simulado')
    dispatch({ type: 'DISPENSE', doseId, pills: 1, compartment: null })
  }, [log])

  useAutoDemo(autoDemo && demo, state, dispatch, simulateDispense)

  const applySettings = useCallback((next: Settings) => {
    saveSettings(next)
    setSettings(next)
    if (next.mode === 'online') setAutoDemo(false)
  }, [])

  return {
    state,
    status,
    settings,
    link: describeLink(settings, state.connected, socket.status, socket.attempt, socket.closeCode, url !== null),
    entries,
    autoDemo,
    setAutoDemo,
    actions: {
      applySettings,
      simulateDispense,
      takePill: () => dispatch({ type: 'PILL_TAKEN' }),
      toggleJam: () => dispatch({ type: state.operational === 'jammed' ? 'CLEAR_JAM' : 'JAM' }),
      batteryDrop: () => dispatch({ type: 'BATTERY_DROP', points: 20 }),
      toggleConnection: () => dispatch({ type: state.connected ? 'DISCONNECT' : 'CONNECT' }),
      refill: () => dispatch({ type: 'REFILL' }),
      reset: () => dispatch({ type: 'RESET' }),
    },
  }
}

export type TwinApp = ReturnType<typeof useTwinApp>