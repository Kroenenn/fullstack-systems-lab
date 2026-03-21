export default defineNuxtConfig({
  modules: ["@nuxt/ui", "@nuxtjs/leaflet"],

  runtimeConfig: {
    // Server-side only (used in server/api/ BFF routes)
    apiBase: "http://host.docker.internal:8000",
    wsBase: "ws://host.docker.internal:8001",
    // Public: accessible in the browser
    public: {
      appName: "SIMOVI Dashboard",
    },
  },

  devtools: { enabled: true },
  compatibilityDate: "2024-09-01",
});
