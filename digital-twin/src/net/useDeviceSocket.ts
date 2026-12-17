import { useCallback, useEffect, useRef, useState } from 'react'
import { parseServerMessage, type ServerMessage } from '../protocol/messages'
import { reconnectDelay, shouldReconnect } from '../protocol/reconnect'

export type SocketStatus = 'disabled' | 'connecting' | 'open' | 'waiting' | 'stopped'

interface Options {
  url: string | null
  enabled: boolean
  /** `message` es null si el texto no cumple el contrato. */
  onMessage: (message: ServerMessage | null, raw: string) => void
}

/** WebSocket con reconexión exponencial. Se detiene si el servidor lo reemplaza o revoca. */
export function useDeviceSocket({ url, enabled, onMessage }: Options) {
  const [status, setStatus] = useState<SocketStatus>('disabled')
  const [attempt, setAttempt] = useState(0)
  const [closeCode, setCloseCode] = useState<number | null>(null)
  const socketRef = useRef<WebSocket | null>(null)
  const onMessageRef = useRef(onMessage)

  useEffect(() => {
    onMessageRef.current = onMessage
  })

  useEffect(() => {
    if (!enabled || !url) {
      setStatus('disabled')
      return
    }
    let disposed = false
    let timer: number | undefined
    let failures = 0

    const open = () => {
      setStatus('connecting')
      const socket = new WebSocket(url)
      socketRef.current = socket
      socket.onopen = () => {
        failures = 0
        setAttempt(0)
        setCloseCode(null)
        setStatus('open')
      }
      socket.onmessage = (event: MessageEvent) => {
        if (typeof event.data !== 'string') return
        onMessageRef.current(parseServerMessage(event.data), event.data)
      }
      socket.onclose = (event: CloseEvent) => {
        socketRef.current = null
        if (disposed) return
        setCloseCode(event.code)
        if (!shouldReconnect(event.code)) {
          setStatus('stopped')
          return
        }
        setStatus('waiting')
        const delay = reconnectDelay(failures)
        failures += 1
        setAttempt(failures)
        timer = window.setTimeout(open, delay)
      }
    }
    open()

    return () => {
      disposed = true
      window.clearTimeout(timer)
      const socket = socketRef.current
      socketRef.current = null
      if (socket) {
        socket.onopen = null
        socket.onmessage = null
        socket.onclose = null
        socket.close()
      }
    }
  }, [url, enabled])

  const send = useCallback((raw: string): boolean => {
    const socket = socketRef.current
    if (!socket || socket.readyState !== WebSocket.OPEN) return false
    socket.send(raw)
    return true
  }, [])

  return { status, attempt, closeCode, send }
}