import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In production the build is served by Django/WhiteNoise under /static/, so assets need that base path.
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/static/' : '/',
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000' } },
  build: { outDir: '../backend/frontend_dist', emptyOutDir: true },
}))
