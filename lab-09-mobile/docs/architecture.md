# Arquitectura — Lab 09: Mobile (Capacitor · Ionic · Nuxt 3)

## Visión General

El lab-09 empaqueta la web app de transporte como aplicación Android nativa usando Capacitor. El mismo código Vue/Nuxt corre en tres contextos: browser (Docker dev), WebView nativo (Android), y APK generado via Docker.

---

## Diagrama de Componentes

```
┌─────────────────────────────────────────────────────────────┐
│                        MODO DESARROLLO                       │
│                                                             │
│  Browser → http://localhost:3002                            │
│              │                                              │
│         ┌────▼────────────────────────────────┐            │
│         │  Docker: servicio web (Node 20)      │            │
│         │  Nuxt 3 dev server — puerto 3002     │            │
│         │                                      │            │
│         │  pages/index.vue   (Dashboard)       │            │
│         │  pages/routes.vue  (IonList)         │            │
│         │  pages/map.vue     (Leaflet + GPS)   │            │
│         │                                      │            │
│         │  server/api/routes.ts  ──────────────┼──► Lab 02 Django :8000
│         │  (BFF proxy — evita CORS)            │    /api/routes/
│         │                                      │
│         │  server/routes/leaflet-dist/         │
│         │  leaflet.js.ts ─────────────────────►│ node_modules/leaflet/
│         │  (sirve UMD en runtime)              │ dist/leaflet.js
│         └──────────────────────────────────────┘
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                       MODO NATIVO (Android)                  │
│                                                             │
│  Dispositivo / Emulador                                     │
│  ┌───────────────────────────────────────────────────┐     │
│  │  Android WebView                                   │     │
│  │  ┌─────────────────────────────────────────────┐  │     │
│  │  │  SPA estática (.output/public/)              │  │     │
│  │  │  Ionic components · Leaflet · useApi         │  │     │
│  │  └──────────────┬──────────────────────────────┘  │     │
│  │                 │                                   │     │
│  │  Capacitor Bridge (JS ↔ Native)                    │     │
│  │         │                                          │     │
│  │  @capacitor/geolocation → GPS chip del dispositivo │     │
│  └───────────────────────────────────────────────────┘     │
│                          │ HTTP /api/routes/                │
│               10.0.2.2:8000 (alias host del emulador)       │
│         ┌────────────────▼─────────────────────┐            │
│         │  Lab 02 — Django REST API :8000       │            │
│         └──────────────────────────────────────┘            │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                    PIPELINE DE BUILD (Docker)                │
│                                                             │
│  docker compose --profile build run --rm android-build      │
│                                                             │
│  Dockerfile.android (eclipse-temurin:17-jdk-jammy)          │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  1. pnpm generate                                     │  │
│  │     Nuxt → SPA estática en .output/public/            │  │
│  │                                                       │  │
│  │  2. npx cap sync android                              │  │
│  │     Copia assets → android/app/src/main/assets/public/ │  │
│  │                                                       │  │
│  │  3. ./gradlew assembleDebug                           │  │
│  │     Compila APK con Android SDK 34                    │  │
│  │                                                       │  │
│  │  Output:                                              │  │
│  │  android/app/build/outputs/apk/debug/app-debug.apk   │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## Flujo de Datos

### Rutas (API REST via BFF proxy)
```
pages/routes.vue
  └── onMounted → useApi().fetchRoutes()
        └── $fetch('/api/routes')          ← mismo origen, sin CORS
              └── server/api/routes.ts     ← BFF proxy (server-side)
                    └── $fetch('http://host.docker.internal:8000/api/routes/')
                          └── Lab 02 DRF → [{id, code, name, origin, destination}]
                                └── filtered (IonSearchbar) → RouteCard[]
```

### GPS
```
GpsStatus.vue / pages/map.vue
  └── useGeolocation().getCurrentPosition()
        ├── [nativo] Capacitor.isNativePlatform() = true
        │     └── @capacitor/geolocation.getCurrentPosition({ enableHighAccuracy: true })
        │           └── GPS chip → {latitude, longitude, accuracy}
        └── [web]    navigator.geolocation.getCurrentPosition({ enableHighAccuracy: false })
              └── Browser Geolocation API (IP/WiFi) → {latitude, longitude, accuracy}
```

---

## Composables

### `useGeolocation`
Detecta en tiempo de ejecución si corre dentro de Capacitor (`window.Capacitor?.isNativePlatform()`) y despacha hacia la API nativa o al fallback del browser. En browser usa `enableHighAccuracy: false` porque el desktop no tiene chip GPS. Expone `position`, `error`, `loading`, y `getCurrentPosition()`.

### `useApi`
Wrapper tipado sobre `$fetch` de Nuxt. Llama al server route proxy `/api/routes` (mismo origen) en lugar de llamar a Lab 02 directamente, evitando CORS en el browser.

---

## Decisiones de Diseño

| Decisión | Alternativa | Motivo |
|----------|-------------|--------|
| `ssr: false` en Nuxt | SSR activado | Capacitor requiere un bundle estático; el WebView no tiene servidor Node |
| `@ionic/vue` sobre Nuxt UI | Nuxt UI (como Lab 06) | Ionic provee gestos nativos, scroll momentum y look nativo en Android/iOS |
| BFF proxy `server/api/routes.ts` | Llamada directa al backend | Con `ssr: false` el browser hace las peticiones — `host.docker.internal` no resuelve desde el browser ni desde el WebView Android |
| `IonButton` + `router.back()` en lugar de `IonBackButton` | `IonBackButton` | `IonBackButton` requiere el `navManager` de `@ionic/vue-router`, incompatible con el router de Nuxt |
| `<div class="ion-page">` en vez de `<IonPage>` | `IonPage` | Mismo motivo: `IonPage` depende del router de Ionic |
| Leaflet UMD via server route | `import` desde Vite / `@nuxtjs/leaflet` | `leaflet-src.esm.js` tiene exports incompatibles con Vite; incluirlo en `optimizeDeps` causa OOM (>1.5 GB heap). El server route sirve el UMD directamente desde `node_modules` en runtime, Vite nunca lo toca |
| Fallback `navigator.geolocation` con `enableHighAccuracy: false` | Solo Capacitor / `enableHighAccuracy: true` | Permite probar GPS en Docker dev sin emulador. `enableHighAccuracy: true` falla en desktop (código 2 `POSITION_UNAVAILABLE`) porque no hay hardware GPS |
| Build Android en Docker | Android Studio local | Elimina dependencias de host; reproducible en CI |
| `eclipse-temurin:17` como base | `openjdk` oficial | JDK 17 LTS + JVM optimizada para builds Gradle |
| `--profile build` en docker-compose | Servicio siempre activo | El build Android tarda varios minutos; se invoca explícitamente |
| `NODE_OPTIONS=--max-old-space-size=3072` | Default Node (~1.5 GB) | Vite + Ionic + optimizeDeps consume más de 1.5 GB durante el arranque del dev server |

---

## Puertos

| Servicio | Puerto | Descripción |
|----------|--------|-------------|
| `web` | 3002 | Nuxt dev server (browser) |
| Lab 02 | 8000 | Django REST API — fuente de datos de rutas |
