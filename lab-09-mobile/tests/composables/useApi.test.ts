import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mockear $fetch de Nuxt antes de importar el composable
const mockFetch = vi.fn()
vi.stubGlobal('$fetch', mockFetch)

// Importar después del mock para que el composable recoja el stub
const { useApi } = await import('~/composables/useApi')

describe('useApi', () => {
  beforeEach(() => {
    mockFetch.mockReset()
  })

  describe('fetchRoutes', () => {
    it('devuelve el array de rutas desde el proxy /api/routes', async () => {
      mockFetch.mockResolvedValue([
        { id: 1, code: 'R01', name: 'Ruta Escazu', origin: 'San Jose', destination: 'Escazu' },
        { id: 2, code: 'R02', name: 'Ruta Cartago', origin: 'San Jose', destination: 'Cartago' },
      ])

      const { fetchRoutes } = useApi()
      const routes = await fetchRoutes()

      expect(routes).toHaveLength(2)
      expect(routes[0].code).toBe('R01')
      expect(routes[1].destination).toBe('Cartago')
    })

    it('llama al endpoint del proxy (mismo origen, sin CORS)', async () => {
      mockFetch.mockResolvedValue([])

      const { fetchRoutes } = useApi()
      await fetchRoutes()

      expect(mockFetch).toHaveBeenCalledWith('/api/routes')
    })

    it('devuelve array vacío si el proxy no retorna rutas', async () => {
      mockFetch.mockResolvedValue([])

      const { fetchRoutes } = useApi()
      const routes = await fetchRoutes()

      expect(routes).toEqual([])
    })
  })
})
