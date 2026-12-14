import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => ({
  plugins: [vue()],
  server: {
    proxy: {
      '/cemetery': loadEnv(mode, '.', 'VITE_').VITE_API_PROXY_TARGET || 'http://localhost:8000',
      '/personas': loadEnv(mode, '.', 'VITE_').VITE_API_PROXY_TARGET || 'http://localhost:8000',
    },
  },
}))
