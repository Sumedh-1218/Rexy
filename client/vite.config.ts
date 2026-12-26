import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const loopback = { host: '127.0.0.1', port: 1420, strictPort: true }
export default defineConfig({
  plugins: [react()],
  server: { ...loopback, watch: { ignored: ['**/src-tauri/**'] } },
  preview: loopback,
  clearScreen: false,
  build: { target: 'es2021', chunkSizeWarningLimit: 950 }
})
