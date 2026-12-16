import { useFrame } from '@react-three/fiber'
import { useRef } from 'react'
import type { MeshStandardMaterial, PointLight } from 'three'
import { STATUS_COLOR, type DispenserStatus } from '../state/status'

function pulseFor(status: DispenserStatus, t: number): number {
  switch (status) {
    case 'jammed':
      return 0.5 + 0.5 * Math.sin(t * 9) // parpadeo rápido
    case 'dispensing':
      return 0.7 + 0.3 * Math.sin(t * 5)
    case 'low_battery':
      return 0.6 + 0.4 * Math.sin(t * 2.5) // latido lento
    case 'disconnected':
      return 0.25 // casi apagado
    default:
      return 1
  }
}

/** LED físico frontal: su color y su ritmo reflejan el estado efectivo del pastillero. */
export function Led({ status }: { status: DispenserStatus }) {
  const material = useRef<MeshStandardMaterial>(null)
  const light = useRef<PointLight>(null)
  const color = STATUS_COLOR[status]

  useFrame(({ clock }) => {
    const pulse = pulseFor(status, clock.elapsedTime)
    if (material.current) material.current.emissiveIntensity = 0.4 + 2.2 * pulse
    if (light.current) light.current.intensity = status === 'disconnected' ? 0.05 : 0.8 * pulse
  })

  return (
    <group position={[0, 0.36, 1.3]}>
      <mesh>
        <sphereGeometry args={[0.075, 24, 16]} />
        <meshStandardMaterial ref={material} color={color} emissive={color} toneMapped={false} />
      </mesh>
      <pointLight ref={light} color={color} distance={3} decay={2} />
    </group>
  )
}