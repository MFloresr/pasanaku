import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'
import { VitePWA } from 'vite-plugin-pwa'
import { defineConfig } from 'vitest/config'

// The PWA plugin builds the service worker (src/sw.ts, with Workbox) and the manifest. It is left out of the unit tests.
const pwa = VitePWA({
  strategies: 'injectManifest', // our own worker: it also shows the push reminders
  srcDir: 'src',
  filename: 'sw.ts',
  registerType: 'prompt', // a new version is offered to the user, never applied behind their back
  injectRegister: false, // src/pwa/register.ts registers it
  manifest: {
    name: 'Pasanaku',
    short_name: 'Pasanaku',
    description: 'Organiza tu pasanaku: turnos de cobro, aportes y recordatorios. No maneja dinero.',
    lang: 'es',
    start_url: '/',
    scope: '/',
    display: 'standalone',
    background_color: '#12163C',
    theme_color: '#232A6B',
    icons: [
      { src: '/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
      { src: '/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
      { src: '/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
    ],
  },
  injectManifest: {
    // Static files only. index.html is not precached: the page always comes from the network (see sw.ts).
    globPatterns: ['assets/**/*.{js,css,woff2}', '*.{svg,png}', 'offline.html'],
    globIgnores: ['og-image.png'], // only link previews use it: the installed app has no reason to download it
  },
  devOptions: { enabled: true, type: 'module' },
})

export default defineConfig({
  plugins: [vue(), tailwindcss(), ...(process.env.VITEST ? [] : [pwa])],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      ...(process.env.VITEST ? { 'virtual:pwa-register': fileURLToPath(new URL('./src/pwa/virtual-stub.ts', import.meta.url)) } : {}),
    },
  },
  test: { environment: 'jsdom', globals: true },
})
