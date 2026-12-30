import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  server: {
    port: 5173,
    host: '127.0.0.1',
    fs: {
      allow: [path.resolve(import.meta.dirname)],
    },
    proxy: {
      // REST + SSE → FastAPI
      '/api': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
      // WebSocket → FastAPI
      '/ws': {
        target: 'ws://127.0.0.1:8010',
        ws: true,
        changeOrigin: true,
      },
    },
  },
})
