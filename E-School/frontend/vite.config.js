import react, { reactCompilerPreset } from '@vitejs/plugin-react'
import babel from '@rolldown/plugin-babel'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    babel({ presets: [reactCompilerPreset()] })
  ],
  server: {
<<<<<<< HEAD:E-School/frontend/vite.config.js
    // The Django API (npm run api → backend/manage.py runserver) handles /api in development.
    proxy: { '/api': 'http://localhost:8000' },
  },
=======
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:4000',
        changeOrigin: true,
        secure: false,
      },
      '/media': {
        target: 'http://127.0.0.1:4000',
        changeOrigin: true,
        secure: false,
      },
      '/ws': {
        target: 'ws://127.0.0.1:4000',
        ws: true,
        changeOrigin: true,
        secure: false,
      }
    }
  }
>>>>>>> 7a5fdf2fb4c62486f152e506df8216ab201f52b8:E-School/vite.config.js
})
