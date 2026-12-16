import { useFrame } from '@react-three/fiber'
import { useRef } from 'react'
import type { Group } from 'three'
import { COMPARTMENT_COUNT } from '../state/status'
import { compartmentCenterAngle, SEGMENT, shortestAngleDelta } from '../state/math'

interface CarouselProps {
  index: number
  loaded: boolean[]
}

/** Carrusel de 6 compartimentos que gira para poner el elegido frente a la salida (+Z). */
export function Carousel({ index, loaded }: CarouselProps) {
  const group = useRef<Group>(null)
  const angle = useRef(0)

  useFrame((_, delta) => {
    const target = -compartmentCenterAngle(index)
    // Aproximación exponencial por el camino más corto
    angle.current += shortestAngleDelta(angle.current, target) * (1 - Math.exp(-5 * delta))
    if (group.current) group.current.rotation.y = angle.current
  })

  return (
    <group ref={group} position={[0, 0.5, 0]}>
      <mesh position={[0, 0.025, 0]}>
        <cylinderGeometry args={[1, 1, 0.05, 48]} />
        <meshStandardMaterial color="#e2e8f0" />
      </mesh>
      {Array.from({ length: COMPARTMENT_COUNT }, (_, i) => {
        const divider = i * SEGMENT
        const center = compartmentCenterAngle(i)
        return (
          <group key={i}>
            <mesh position={[0, 0.06, 0]}>
              <cylinderGeometry args={[0.98, 0.98, 0.012, 24, 1, false, divider + 0.03, SEGMENT - 0.06]} />
              <meshStandardMaterial color={i % 2 ? '#cbd5e1' : '#94a3b8'} />
            </mesh>
            <mesh
              position={[Math.sin(divider) * 0.5, 0.25, Math.cos(divider) * 0.5]}
              rotation={[0, divider, 0]}
            >
              <boxGeometry args={[0.03, 0.4, 1]} />
              <meshStandardMaterial color="#64748b" />
            </mesh>
            {loaded[i] && (
              <mesh
                position={[Math.sin(center) * 0.62, 0.15, Math.cos(center) * 0.62]}
                rotation={[0, center, Math.PI / 2]}
              >
                <capsuleGeometry args={[0.07, 0.14, 4, 12]} />
                <meshStandardMaterial color="#fb923c" />
              </mesh>
            )}
          </group>
        )
      })}
    </group>
  )
}