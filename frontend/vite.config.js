import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import basicSsl from '@vitejs/plugin-basic-ssl'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), basicSsl()],
  server: {
    allowedHosts: ['fixearthur', 'localhost', '100.98.113.101'],
    proxy: {
      '/api': {
        // target: 'http://localhost:8000',
        target: 'http://backend:8000',
        changeOrigin: true
      }
    }
  }
})
