export interface Settings {
  mode: 'online' | 'demo'
  backendUrl: string
  deviceId: string
  credential: string
}

const STORAGE_KEY = 'dosia-twin-settings'
const CREDENTIAL_KEY = 'dosia-twin-credential'

export const DEFAULT_SETTINGS: Settings = {
  mode: 'demo', // funciona sin backend ni credenciales
  backendUrl: 'ws://localhost:8000',
  deviceId: '',
  credential: '',
}

export function loadSettings(): Settings {
  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}') as Partial<Settings>
    const credential = sessionStorage.getItem(CREDENTIAL_KEY) ?? ''
    return { ...DEFAULT_SETTINGS, ...stored, credential }
  } catch {
    return DEFAULT_SETTINGS
  }
}

export function saveSettings(settings: Settings): void {
  const { credential, ...persistent } = settings
  localStorage.setItem(STORAGE_KEY, JSON.stringify(persistent))
  // La credencial solo vive mientras la pestaña esté abierta
  sessionStorage.setItem(CREDENTIAL_KEY, credential)
}

/** URL del WebSocket del backend (`?token=` solo para desarrollo local). Null si faltan datos. */
export function buildSocketUrl(settings: Settings): string | null {
  const base = settings.backendUrl.trim().replace(/\/+$/, '')
  const deviceId = settings.deviceId.trim()
  const credential = settings.credential.trim()
  if (!base || !deviceId || !credential) return null
  return `${base}/ws/dispenser/${encodeURIComponent(deviceId)}?token=${encodeURIComponent(credential)}`
}