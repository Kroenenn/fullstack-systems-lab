<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold">Rutas</h1>
      <UInput
        v-model="search"
        placeholder="Buscar ruta..."
        icon="i-heroicons-magnifying-glass"
        class="w-64"
      />
    </div>

    <div v-if="pending" class="flex justify-center py-12">
      <UIcon name="i-heroicons-arrow-path" class="animate-spin text-3xl" />
    </div>

    <div v-else-if="error" class="text-red-500">
      No se pudo conectar con el backend. Verifique que el Lab 02 esté corriendo en el puerto 8000.
    </div>

    <div v-else>
      <UTable :rows="filtered" :columns="columns">
        <template #active-data="{ row }">
          <UBadge :color="row.is_active ? 'green' : 'gray'" variant="soft">
            {{ row.is_active ? 'Activa' : 'Inactiva' }}
          </UBadge>
        </template>
        <template #actions-data="{ row }">
          <NuxtLink :to="`/routes/${row.id}`">
            <UButton size="xs" variant="ghost" icon="i-heroicons-eye" />
          </NuxtLink>
        </template>
      </UTable>
      <p class="text-sm text-gray-400 mt-2">{{ filtered.length }} resultado(s)</p>
    </div>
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

const search = ref('')

const filtered = computed(() =>
  (routes.value ?? []).filter(r =>
    r.name.toLowerCase().includes(search.value.toLowerCase()) ||
    r.origin.toLowerCase().includes(search.value.toLowerCase()) ||
    r.destination.toLowerCase().includes(search.value.toLowerCase()),
  ),
)

const columns = [
  { key: 'id', label: 'ID' },
  { key: 'name', label: 'Nombre' },
  { key: 'origin', label: 'Origen' },
  { key: 'destination', label: 'Destino' },
  { key: 'active', label: 'Estado' },
  { key: 'actions', label: '' },
]
</script>
