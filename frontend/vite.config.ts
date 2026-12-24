import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The content security policy allows files from this origin only, so nothing is inlined as data:.
  build: { assetsInlineLimit: 0 },
  test: { environment: 'jsdom', include: ['src/**/*.test.ts'] },
  // The object form keeps the Host header, which Django compares with Origin on writes.
  server: { proxy: { '/api': { target: 'http://localhost:8000', changeOrigin: false } } },
})
