<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center gap-3">
      <NuxtLink to="/routes">
        <UButton icon="i-heroicons-arrow-left" variant="ghost" size="sm" />
      </NuxtLink>
      <h1 class="text-2xl font-bold">{{ route?.name ?? 'Cargando...' }}</h1>
      <UBadge v-if="route" :color="route.is_active ? 'green' : 'gray'" variant="soft">
        {{ route.is_active ? 'Activa' : 'Inactiva' }}
      </UBadge>
    </div>

    <div v-if="pending" class="flex justify-center py-12">
      <UIcon name="i-heroicons-arrow-path" class="animate-spin text-3xl" />
    </div>

    <div v-else-if="error" class="text-red-500">
      No se encontró la ruta o el backend no está disponible.
    </div>

    <template v-else-if="route">
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <UCard>
          <template #header><span class="font-semibold">Información</span></template>
          <dl class="space-y-2 text-sm">
            <div class="flex justify-between">
              <dt class="text-gray-500">Origen</dt>
              <dd class="font-medium">{{ route.origin }}</dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-gray-500">Destino</dt>
              <dd class="font-medium">{{ route.destination }}</dd>
            </div>
            <div class="flex justify-between">
              <dt class="text-gray-500">Paradas</dt>
              <dd class="font-medium">{{ route.stops?.length ?? 0 }}</dd>
            </div>
          </dl>
        </UCard>

        <UCard>
          <template #header><span class="font-semibold">Paradas</span></template>
          <ul class="space-y-1 text-sm max-h-48 overflow-y-auto">
            <li
              v-for="stop in route.stops"
              :key="stop.id"
              class="flex justify-between text-gray-700"
            >
              <span>{{ stop.name }}</span>
              <span class="text-gray-400 font-mono text-xs">{{ stop.lat }}, {{ stop.lon }}</span>
            </li>
            <li v-if="!route.stops?.length" class="text-gray-400">Sin paradas registradas.</li>
          </ul>
        </UCard>
      </div>

      <UCard>
        <template #header><span class="font-semibold">Mapa de paradas</span></template>
        <ClientOnly>
          <MapView :stops="route.stops ?? []" />
          <template #fallback>
            <div class="h-64 flex items-center justify-center text-gray-400">Cargando mapa...</div>
          </template>
        </ClientOnly>
      </UCard>
    </template>
  </div>
</template>

<script setup lang="ts">
import type { Route, Stop } from '~/composables/useApi'

const currentRoute = useRoute()

const { data: route, pending, error } = await useFetch<Route & { stops: Stop[] }>(
  `/api/routes/${currentRoute.params.id}`,
)
</script>
