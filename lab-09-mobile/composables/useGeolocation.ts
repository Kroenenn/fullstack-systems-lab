import { ref } from 'vue'

export interface GpsPosition {
  latitude: number
  longitude: number
  accuracy: number
}

export function useGeolocation() {
  const position = ref<GpsPosition | null>(null)
  const error = ref<string | null>(null)
  const loading = ref(false)

  async function getCurrentPosition() {
    loading.value = true
    error.value = null

    try {
      // En plataforma nativa Capacitor usa la API del dispositivo.
      // En browser (Docker dev) usa navigator.geolocation como fallback.
      if (
        typeof window !== 'undefined' &&
        (window as { Capacitor?: { isNativePlatform: () => boolean } })
          .Capacitor?.isNativePlatform()
      ) {
        const { Geolocation } = await import('@capacitor/geolocation')
        const result = await Geolocation.getCurrentPosition({ enableHighAccuracy: true })
        position.value = {
          latitude: result.coords.latitude,
          longitude: result.coords.longitude,
          accuracy: result.coords.accuracy,
        }
      } else {
        // En desktop no hay GPS hardware — enableHighAccuracy: false usa IP/WiFi
        const result = await new Promise<GeolocationPosition>((resolve, reject) =>
          navigator.geolocation.getCurrentPosition(resolve, reject, {
            enableHighAccuracy: false,
            timeout: 10000,
          })
        )
        console.log('[GPS] posición obtenida:', result.coords)
        position.value = {
          latitude: result.coords.latitude,
          longitude: result.coords.longitude,
          accuracy: result.coords.accuracy,
        }
      }
    } catch (e: unknown) {
      const geoErr = e as GeolocationPositionError
      console.error('[GPS] error code:', geoErr.code, 'message:', geoErr.message, 'raw:', e)
      const msgs: Record<number, string> = {
        1: 'Permiso denegado',
        2: 'Posición no disponible',
        3: 'Tiempo de espera agotado (10 s)',
      }
      error.value = msgs[geoErr.code] ?? (geoErr.message || 'Error obteniendo ubicación')
    } finally {
      loading.value = false
    }
  }

  return { position, error, loading, getCurrentPosition }
}
