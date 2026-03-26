import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useGeolocation } from '~/composables/useGeolocation'

function mockBrowserGeolocation(coords: { latitude: number; longitude: number; accuracy: number }) {
  Object.defineProperty(navigator, 'geolocation', {
    value: {
      getCurrentPosition: vi.fn((success) =>
        success({ coords })
      ),
    },
    configurable: true,
  })
}

function setNativePlatform(isNative: boolean) {
  Object.defineProperty(window, 'Capacitor', {
    value: isNative ? { isNativePlatform: () => true } : undefined,
    configurable: true,
    writable: true,
  })
}

describe('useGeolocation', () => {
  beforeEach(() => {
    setNativePlatform(false)
    vi.restoreAllMocks()
  })

  describe('ruta browser (web)', () => {
    it('obtiene posición desde navigator.geolocation', async () => {
      mockBrowserGeolocation({ latitude: 9.9281, longitude: -84.0907, accuracy: 15 })

      const { position, error, getCurrentPosition } = useGeolocation()
      await getCurrentPosition()

      expect(error.value).toBeNull()
      expect(position.value).toEqual({ latitude: 9.9281, longitude: -84.0907, accuracy: 15 })
    })

    it('establece loading durante la solicitud', async () => {
      let resolveGeo!: (p: any) => void
      Object.defineProperty(navigator, 'geolocation', {
        value: {
          getCurrentPosition: vi.fn((success) => {
            resolveGeo = success
          }),
        },
        configurable: true,
      })

      const { loading, getCurrentPosition } = useGeolocation()
      const promise = getCurrentPosition()

      expect(loading.value).toBe(true)
      resolveGeo({ coords: { latitude: 0, longitude: 0, accuracy: 1 } })
      await promise
      expect(loading.value).toBe(false)
    })

    it('captura error si geolocation falla', async () => {
      Object.defineProperty(navigator, 'geolocation', {
        value: {
          getCurrentPosition: vi.fn((_success, error) =>
            error(new Error('Permission denied'))
          ),
        },
        configurable: true,
      })

      const { position, error, getCurrentPosition } = useGeolocation()
      await getCurrentPosition()

      expect(position.value).toBeNull()
      expect(error.value).toBe('Permission denied')
    })
  })

  describe('ruta nativa (Capacitor)', () => {
    it('usa @capacitor/geolocation cuando isNativePlatform es true', async () => {
      setNativePlatform(true)

      const mockGetCurrentPosition = vi.fn().mockResolvedValue({
        coords: { latitude: 9.9337, longitude: -84.0800, accuracy: 5 },
      })

      vi.doMock('@capacitor/geolocation', () => ({
        Geolocation: { getCurrentPosition: mockGetCurrentPosition },
      }))

      const { position, getCurrentPosition } = useGeolocation()
      await getCurrentPosition()

      expect(mockGetCurrentPosition).toHaveBeenCalledWith({ enableHighAccuracy: true })
      expect(position.value?.latitude).toBe(9.9337)
    })
  })
})
