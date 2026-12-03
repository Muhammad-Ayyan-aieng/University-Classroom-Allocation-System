import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development, API calls are proxied to the FastAPI server.
// Override the target with VITE_API_TARGET if port 8000 is taken.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': process.env.VITE_API_TARGET ?? 'http://localhost:8000',
    },
  },
})
