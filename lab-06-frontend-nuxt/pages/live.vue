<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold">Flota en Tiempo Real</h1>
      <UBadge :color="connected ? 'green' : 'red'" variant="soft">
        {{ connected ? 'Conectado' : 'Desconectado' }}
      </UBadge>
    </div>

    <UCard>
      <template #header>
        <span class="font-semibold">Posiciones de vehículos</span>
      </template>

      <div v-if="positions.length === 0" class="text-gray-400 text-sm py-6 text-center">
        Sin datos. Verifique que el Lab 03 esté corriendo y que haya vehículos activos.
      </div>

      <UTable v-else :rows="positions" :columns="columns">
        <template #speed_kmh-data="{ row }">
          {{ row.speed_kmh.toFixed(1) }} km/h
        </template>
        <template #timestamp-data="{ row }">
          {{ new Date(row.timestamp).toLocaleTimeString() }}
        </template>
      </UTable>
    </UCard>
  </div>
</template>

<script setup lang="ts">
const { positions, connected, connect, disconnect } = useWebSocket('ws://localhost:8001/ws/fleet/')

const columns = [
  { key: 'vehicle_id', label: 'Vehículo' },
  { key: 'lat', label: 'Latitud' },
  { key: 'lon', label: 'Longitud' },
  { key: 'speed_kmh', label: 'Velocidad' },
  { key: 'timestamp', label: 'Última actualización' },
]

onMounted(() => connect())
onUnmounted(() => disconnect())
</script>
