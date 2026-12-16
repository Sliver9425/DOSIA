import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // 5173 está permitido en el CORS del backend; si estuviera ocupado, falla en vez de cambiar de puerto
  server: { port: 5173, strictPort: true },
})