<template>
  <div class="p-6 space-y-6">
    <div>
      <h1 class="text-2xl font-bold">SIMOVI Dashboard</h1>
      <p class="text-gray-500 mt-1">Sistema de Monitoreo de Vehículos</p>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
      <UCard>
        <template #header>
          <span class="font-semibold">Rutas activas</span>
        </template>
        <span class="text-3xl font-bold">{{ activeRoutes }}</span>
      </UCard>

      <UCard>
        <template #header>
          <span class="font-semibold">Total de rutas</span>
        </template>
        <span class="text-3xl font-bold">{{ routes.length }}</span>
      </UCard>

      <UCard>
        <template #header>
          <span class="font-semibold">Estado del sistema</span>
        </template>
        <UBadge color="green" variant="soft">Operativo</UBadge>
      </UCard>
    </div>

    <UCard>
      <template #header>
        <span class="font-semibold">Rutas recientes</span>
      </template>
      <div v-if="pending" class="flex justify-center py-8">
        <UIcon name="i-heroicons-arrow-path" class="animate-spin text-2xl" />
      </div>
      <div v-else-if="error" class="text-red-500 text-sm">
        No se pudo conectar con el backend. Verifique que el Lab 02 esté corriendo.
      </div>
      <div v-else class="space-y-2">
        <RouteCard
          v-for="route in routes.slice(0, 5)"
          :key="route.id"
          :route="route"
        />
        <NuxtLink to="/routes" class="text-sm text-primary-500 hover:underline block mt-2">
          Ver todas las rutas →
        </NuxtLink>
      </div>
    </UCard>
  </div>
</template>

<script setup lang="ts">
import type { Route } from '~/composables/useApi'

const { data: routes, pending, error, refresh } = await useFetch<Route[]>('/api/routes', {
  getCachedData: () => null,
  default: () => [],
})

const route = useRoute()
watch(() => route.fullPath, () => refresh())
onMounted(() => refresh())

const activeRoutes = computed(() => routes.value?.filter(r => r.is_active).length ?? 0)
</script>
