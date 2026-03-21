export interface Route {
  id: number
  code: string
  name: string
  origin: string
  destination: string
  is_active: boolean
}

export interface Stop {
  id: number
  name: string
  lat: number
  lon: number
  route: number
}

export function useApi() {
  async function getRoutes(): Promise<Route[]> {
    return $fetch<Route[]>('/api/routes')
  }

  async function getRoute(id: number | string): Promise<Route & { stops: Stop[] }> {
    return $fetch(`/api/routes/${id}`)
  }

  return { getRoutes, getRoute }
}
