<template>
  <div ref="mapContainer" class="h-64 w-full rounded-lg z-0" />
</template>

<script setup lang="ts">
import type { Stop } from '~/composables/useApi'

const props = defineProps<{ stops: Stop[] }>()
const mapContainer = ref<HTMLElement | null>(null)

onMounted(async () => {
  if (!mapContainer.value || props.stops.length === 0) return

  const L = (await import('leaflet')).default
  await import('leaflet/dist/leaflet.css')

  // Fix default icon paths broken by bundlers
  delete (L.Icon.Default.prototype as unknown as Record<string, unknown>)._getIconUrl
  L.Icon.Default.mergeOptions({
    iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
    iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
    shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
  })

  const center = props.stops[0]
  const map = L.map(mapContainer.value).setView([center.lat, center.lon], 13)

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors',
  }).addTo(map)

  for (const stop of props.stops) {
    L.marker([stop.lat, stop.lon])
      .addTo(map)
      .bindPopup(`<strong>${stop.name}</strong>`)
  }
})
</script>
