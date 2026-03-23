# Lab 06 — Arquitectura y Funcionamiento

Este documento explica el patrón BFF, el flujo de datos desde el backend hasta la UI, y la integración WebSocket.

---

## Visión General

```
┌──────────────────────────────────────────────────────────────────┐
│  Browser                                                         │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │                     Nuxt 3 (SSR + CSR)                   │    │
│  │                                                          │    │
│  │  pages/index.vue ──▶ useFetch('/api/routes')             │   │
│  │  pages/routes/   ──▶ useFetch('/api/routes')             │   │
│  │  pages/live.vue  ──▶ useFleetWebSocket()                 │   │
│  │                              │                           │    │
│  │              ┌───────────────┴──────────────┐            │    │
│  │              ▼                              ▼            │    │
│  │   server/api/routes.ts            ws://localhost:8001    │    │
│  │   (BFF — Nuxt server route)       /ws/fleet/             │    │
│  └──────────────────┬───────────────────────────────────────┘    │
└─────────────────────┼────────────────────────────────────────────┘
                      │ HTTP (host.docker.internal)
                      ▼
         ┌─────────────────────────────┐
         │  Lab 02 — Django DRF        │
         │  GET /api/routes/           │
         │  port 8000                  │
         └─────────────────────────────┘

         ┌─────────────────────────────┐
         │  Lab 03 — Django Channels   │
         │  ws://.../ws/fleet/         │
         │  port 8001                  │
         └─────────────────────────────┘
```

---

## Patrón BFF (Backend for Frontend)

Los **server routes** de Nuxt (`server/api/*.ts`) actúan como BFF: el browser nunca llama directamente a los backends de Django. En cambio:

1. El browser llama `/api/routes` (mismo origen → sin CORS)
2. El server route de Nuxt llama `http://host.docker.internal:8000/api/routes/`
3. Transforma la respuesta paginada DRF `{ count, results: [...] }` en un array plano
4. Devuelve al browser

Ventajas:
- CORS no es problema (mismo origen para el browser)
- Permite transformar, filtrar o combinar respuestas de múltiples backends
- El backend URL nunca se expone al cliente

---

## Renderizado — SSR + Hydration

Nuxt 3 usa SSR (Server-Side Rendering) por defecto:

1. En el servidor: `useFetch('/api/routes')` ejecuta el server route, obtiene datos, renderiza HTML
2. El HTML inicial llega al browser con datos embebidos (no hay flash de contenido vacío)
3. Vue hydrata el HTML estático y toma control del DOM

**Problema de cache SSR resuelto:** Si el servidor renderizó la página cuando no había datos y los cacheó, `onMounted(() => refresh())` fuerza una re-fetch client-side al montar el componente, garantizando datos frescos.

---

## WebSocket — Flota en Tiempo Real

`useFleetWebSocket()` (composable en `composables/useWebSocket.ts`) gestiona la conexión WebSocket:

```typescript
const ws = new WebSocket('ws://localhost:8001/ws/fleet/')

ws.onmessage = (event) => {
    const data = JSON.parse(event.data)
    // actualiza el mapa reactivo de vehículos
    vehicles.value.set(data.vehicle_id, data)
}
```

El composable maneja reconexión automática y limpia la conexión en `onUnmounted`. La página `/live` se suscribe al grupo `fleet` de Lab 03, que recibe posiciones de todos los buses simultáneamente.

---

## Componentes Vue

| Componente | Responsabilidad |
|---|---|
| `pages/index.vue` | Dashboard: KPIs (rutas activas, total) + lista reciente |
| `pages/routes/index.vue` | Tabla de rutas con búsqueda y filtrado |
| `pages/routes/[id].vue` | Detalle de una ruta específica |
| `pages/live.vue` | Tabla en tiempo real de posiciones vehiculares |

---

## Composables TypeScript

| Composable | Qué expone |
|---|---|
| `useWebSocket.ts` | `vehicles` (ref reactivo), `connected` (estado WS) |

Los composables encapsulan lógica stateful y son reutilizables entre páginas.

---

## Dependencias de Labs Externos

Lab 06 depende de Labs 02 y 03 corriendo simultáneamente. Ambos usan el puerto 8000 en su configuración original — en esta implementación Lab 03 corre en el puerto **8001** para evitar la colisión.

El acceso desde el contenedor de Lab 06 a los otros labs usa `host.docker.internal` (nombre DNS especial que resuelve a la IP del host en Docker Desktop para Windows/Mac).

---

## Decisiones de Diseño

| Decisión | Alternativa | Razón |
|---|---|---|
| BFF con server routes | Llamadas directas desde el browser | Sin CORS, transformación de respuesta, URL de backend no expuesta |
| `onMounted(() => refresh())` | Solo SSR / solo CSR | Garantiza datos frescos en F5 y en navegación de vuelta con el router |
| Nuxt UI | Vuetify / PrimeVue | Diseñado para Nuxt 3, integra Tailwind CSS, componentes con dark mode por defecto |
| `host.docker.internal` | Nombres de servicio Docker | Los labs corren en redes Docker separadas; `host.docker.internal` cruza la frontera de redes |
| WebSocket directo (no BFF) | Proxy WS en server route | Nuxt no soporta proxy de WebSockets en server routes; el browser conecta directamente a Lab 03 |
