<template>
  <NuxtLink :to="`/routes/${route.id}`" class="block">
    <div class="flex items-center justify-between p-3 rounded-lg hover:bg-gray-50 border border-gray-100 transition-colors">
      <div>
        <p class="font-medium text-sm">{{ route.name }}</p>
        <p class="text-xs text-gray-400 mt-0.5">{{ route.origin }} → {{ route.destination }}</p>
      </div>
      <UBadge :color="route.is_active ? 'green' : 'gray'" variant="soft" size="xs">
        {{ route.is_active ? 'Activa' : 'Inactiva' }}
      </UBadge>
    </div>
  </NuxtLink>
</template>

<script setup lang="ts">
import type { Route } from '~/composables/useApi'

defineProps<{ route: Route }>()
</script>
