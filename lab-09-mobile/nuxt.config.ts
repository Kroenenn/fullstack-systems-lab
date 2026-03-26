export default defineNuxtConfig({
  ssr: false,

  plugins: ['~/plugins/ionic.client.ts', '~/plugins/leaflet.client.ts'],

  css: [
    'leaflet/dist/leaflet.css',
    '@ionic/vue/css/core.css',
    '@ionic/vue/css/normalize.css',
    '@ionic/vue/css/structure.css',
    '@ionic/vue/css/typography.css',
    '@ionic/vue/css/padding.css',
    '@ionic/vue/css/float-elements.css',
    '@ionic/vue/css/text-alignment.css',
    '@ionic/vue/css/text-transformation.css',
    '@ionic/vue/css/flex-utils.css',
    '@ionic/vue/css/display.css',
  ],

  runtimeConfig: {
    public: {
      apiBase: process.env.NUXT_PUBLIC_API_BASE || 'http://localhost:8000',
    },
  },

  experimental: {
    // #app-manifest solo se genera en build; desactivar para evitar errores en dev con ssr:false
    appManifest: false,
  },

  // Leaflet UMD se sirve via server route (ver server/routes/leaflet-dist/leaflet.js.ts)
  // y se carga como <script> tag — Vite no lo procesa, window.L lo pone el UMD.
  app: {
    head: {
      script: [{ src: '/leaflet-dist/leaflet.js' }],
    },
  },

  vite: {
    optimizeDeps: {
      include: ['@ionic/vue', 'ionicons'],
    },
  },

  compatibilityDate: '2024-11-01',
})
