import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => ({
  plugins: [vue()],
  build: {
    chunkSizeWarningLimit: 650,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              name: 'vendor-three',
              test: /node_modules[\\/]three/,
            },
          ],
        },
      },
    },
  },
  server: {
    proxy: {
      '/cemetery': loadEnv(mode, '.', 'VITE_').VITE_API_PROXY_TARGET || 'http://localhost:8100',
    },
  },
}))
