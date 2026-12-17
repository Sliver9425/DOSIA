import { OrbitControls } from '@react-three/drei'
import { Canvas } from '@react-three/fiber'
import { useTwinApp } from './state/useTwinApp'
import { Dispenser } from './three/Dispenser'
import { Hud } from './ui/Hud'

export function App() {
  const app = useTwinApp()
  const { state, status } = app
  return (
    <div className="relative h-screen w-screen overflow-hidden">
      {/* DPR limitado a [1, 1.5] para no penalizar equipos modestos */}
      <Canvas dpr={[1, 1.5]} camera={{ position: [3.4, 2.6, 4.4], fov: 40 }}>
        <color attach="background" args={['#020617']} />
        <ambientLight intensity={0.7} />
        <directionalLight position={[3, 5, 3]} intensity={1.4} />
        <Dispenser
          status={status}
          dispensing={state.operational === 'dispensing'}
          carouselIndex={state.carouselIndex}
          loaded={state.loaded}
          trayPills={state.trayPills}
        />
        <OrbitControls
          enablePan={false}
          minDistance={4}
          maxDistance={9}
          maxPolarAngle={Math.PI / 2.05}
          target={[0, 0.7, 0.5]}
        />
      </Canvas>
      <Hud app={app} />
    </div>
  )
}