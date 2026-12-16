import { DoubleSide } from 'three'
import type { DispenserStatus } from '../state/status'
import { Carousel } from './Carousel'
import { Led } from './Led'
import { TAU } from '../state/math'
import { PillDrop } from './PillDrop'

interface DispenserProps {
  status: DispenserStatus
  dispensing: boolean
  carouselIndex: number
  loaded: boolean[]
  trayPills: number
}

/** Pastillero procedural: base, carrusel de 6 compartimentos, tapa, bandeja y LED. Sin modelos. */
export function Dispenser({ status, dispensing, carouselIndex, loaded, trayPills }: DispenserProps) {
  return (
    <group>
      {/* Suelo */}
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[4, 64]} />
        <meshStandardMaterial color="#0f172a" />
      </mesh>

      {/* Base cilíndrica */}
      <mesh position={[0, 0.25, 0]}>
        <cylinderGeometry args={[1.3, 1.3, 0.5, 64]} />
        <meshStandardMaterial color="#1e293b" roughness={0.6} />
      </mesh>

      {/* Pared exterior, con la abertura de salida al frente (+Z) */}
      <mesh position={[0, 0.75, 0]}>
        <cylinderGeometry args={[1.05, 1.05, 0.5, 64, 1, true, 0.3, TAU - 0.6]} />
        <meshStandardMaterial color="#475569" side={DoubleSide} />
      </mesh>

      <Carousel index={carouselIndex} loaded={loaded} />

      {/* Tapa semitransparente */}
      <mesh position={[0, 1, 0]}>
        <sphereGeometry args={[1.1, 48, 24, 0, TAU, 0, Math.PI / 2]} />
        <meshStandardMaterial
          color="#bfdbfe"
          transparent
          opacity={0.22}
          depthWrite={false}
          side={DoubleSide}
          roughness={0.1}
        />
      </mesh>
      <mesh position={[0, 1, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[1.1, 0.03, 12, 64]} />
        <meshStandardMaterial color="#94a3b8" />
      </mesh>

      {/* Canal de salida */}
      <mesh position={[0, 0.58, 1.18]} rotation={[0.5, 0, 0]}>
        <boxGeometry args={[0.36, 0.04, 0.7]} />
        <meshStandardMaterial color="#334155" />
      </mesh>

      {/* Bandeja frontal con bordes */}
      <group position={[0, 0.2, 1.55]}>
        <mesh>
          <boxGeometry args={[0.9, 0.08, 0.6]} />
          <meshStandardMaterial color="#e2e8f0" />
        </mesh>
        {[-0.43, 0.43].map((x) => (
          <mesh key={x} position={[x, 0.07, 0]}>
            <boxGeometry args={[0.05, 0.1, 0.6]} />
            <meshStandardMaterial color="#cbd5e1" />
          </mesh>
        ))}
        <mesh position={[0, 0.07, 0.28]}>
          <boxGeometry args={[0.9, 0.1, 0.05]} />
          <meshStandardMaterial color="#cbd5e1" />
        </mesh>
        {Array.from({ length: trayPills }, (_, i) => (
          <mesh
            key={i}
            position={[((i % 5) - 2) * 0.14, 0.1, i < 5 ? -0.08 : 0.1]}
            rotation={[0, 0.4 * i, Math.PI / 2]}
          >
            <capsuleGeometry args={[0.06, 0.12, 4, 12]} />
            <meshStandardMaterial color="#fb923c" />
          </mesh>
        ))}
      </group>

      <PillDrop active={dispensing} />
      <Led status={status} />
    </group>
  )
}