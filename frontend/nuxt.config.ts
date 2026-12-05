export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  ssr: false,
  devtools: { enabled: false },
  css: ['~/assets/css/main.css', '~/assets/css/extra.css'],
  devServer: { host: 'localhost', port: 3010 },
  app: { head: { title: 'Twenty Questions', meta: [{ name: 'referrer', content: 'no-referrer' }] } },
  runtimeConfig: { backendUrl: process.env.NUXT_BACKEND_URL || 'http://127.0.0.1:8401' },
  nitro: { prerender: { routes: ['/'] } }
})
