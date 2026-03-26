export interface Route {
  id: number
  code: string
  name: string
  origin: string
  destination: string
}

export function useApi() {
  // Llama al server route de Nuxt (mismo origen → sin CORS).
  // El proxy server-side resuelve hacia Lab 02 via host.docker.internal.
  async function fetchRoutes(): Promise<Route[]> {
    return $fetch<Route[]>('/api/routes')
  }

  return { fetchRoutes }
}
