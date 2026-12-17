import { describe, expect, it } from 'vitest'
import { buildSocketUrl, DEFAULT_SETTINGS } from './config'

describe('URL del WebSocket', () => {
  const settings = { ...DEFAULT_SETTINGS, deviceId: 'dosia-abc123', credential: 'dsk_a+b/c=' }

  it('incluye el device_id y la credencial codificada', () => {
    expect(buildSocketUrl(settings)).toBe(
      'ws://localhost:8000/ws/dispenser/dosia-abc123?token=dsk_a%2Bb%2Fc%3D',
    )
    expect(buildSocketUrl({ ...settings, backendUrl: ' ws://localhost:8000// ' })).toContain(
      'ws://localhost:8000/ws/dispenser/',
    )
  })

  it('es null si falta algún dato', () => {
    expect(buildSocketUrl({ ...settings, deviceId: '  ' })).toBeNull()
    expect(buildSocketUrl({ ...settings, credential: '' })).toBeNull()
    expect(buildSocketUrl({ ...settings, backendUrl: '' })).toBeNull()
  })
})