import { useFrame } from '@react-three/fiber'
import { useRef } from 'react'
import { MathUtils, type Mesh } from 'three'
import { DROP_MS, ROTATE_MS } from '../state/timing'

/** Pastilla que cae por la salida hacia la bandeja una vez que el carrusel ha girado. */
export function PillDrop({ active }: { active: boolean }) {
  const mesh = useRef<Mesh>(null)
  const elapsed = useRef(0)

  useFrame((_, delta) => {
    if (!mesh.current) return
    if (!active) {
      elapsed.current = 0
      mesh.current.visible = false
      return
    }
    elapsed.current += delta * 1000
    const t = (elapsed.current - ROTATE_MS) / DROP_MS
    mesh.current.visible = t > 0 && t < 1.05
    if (!mesh.current.visible) return
    const k = Math.min(t, 1)
    // Cae con aceleración (k²) mientras avanza hacia la bandeja
    mesh.current.position.set(0, MathUtils.lerp(0.78, 0.3, k * k), MathUtils.lerp(0.9, 1.5, k))
  })

  return (
    <mesh ref={mesh} visible={false} rotation={[0, 0, Math.PI / 2]}>
      <capsuleGeometry args={[0.07, 0.14, 4, 12]} />
      <meshStandardMaterial color="#fb923c" />
    </mesh>
  )
}