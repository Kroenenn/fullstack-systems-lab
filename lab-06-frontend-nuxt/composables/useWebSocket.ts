export interface VehiclePosition {
  type: string
  vehicle_id: string
  lat: number
  lon: number
  speed_kmh: number
  timestamp: string
}

export function useWebSocket(url: string) {
  const positions = ref<VehiclePosition[]>([])
  const connected = ref(false)
  let ws: WebSocket | null = null

  function connect() {
    ws = new WebSocket(url)

    ws.onopen = () => {
      connected.value = true
    }

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as VehiclePosition
        // Keep only the latest position per vehicle
        const idx = positions.value.findIndex(p => p.vehicle_id === data.vehicle_id)
        if (idx >= 0) {
          positions.value[idx] = data
        } else {
          positions.value.unshift(data)
        }
      } catch {
        // ignore malformed messages
      }
    }

    ws.onclose = () => {
      connected.value = false
      setTimeout(connect, 3000)
    }

    ws.onerror = () => {
      ws?.close()
    }
  }

  function disconnect() {
    ws?.close()
    ws = null
  }

  return { positions, connected, connect, disconnect }
}
