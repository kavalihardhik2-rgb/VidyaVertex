import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import basicSsl from '@vitejs/plugin-basic-ssl'
import { loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const backend = env.VIDYA_API_PROXY_TARGET || 'http://127.0.0.1:8000'
  // `npm run dev:lan`: serve over HTTPS on the local network so a second phone or laptop can use its microphone
  // (browsers allow microphones only on https:// or localhost). The certificate is self-signed for development.
  const lan = mode === 'lan'
  return {
  plugins: [react(), tailwindcss(), ...(lan ? [basicSsl()] : [])],
  // The 3D viewer (Three.js) is a ~1 MB chunk loaded only on the 3D Explore page.
  build: { chunkSizeWarningLimit: 1200 },
  server: {
    port: 5173,
    host: lan ? true : undefined,
    proxy: {
      // ws: LiveTalk's live connection (/api/livetalk/ws/...) goes through the same proxy.
      '/api': { target: backend, changeOrigin: true, ws: true },
    },
  },
  }
})
