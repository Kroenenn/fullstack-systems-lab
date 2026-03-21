<template>
  <div class="space-y-2">
    <div v-if="alerts.length === 0" class="text-gray-400 text-sm text-center py-4">
      Sin alertas recientes.
    </div>
    <div
      v-for="alert in alerts"
      :key="alert.id"
      class="flex items-start gap-2 text-sm"
    >
      <UBadge
        :color="alert.severity === 'critical' ? 'red' : alert.severity === 'warning' ? 'yellow' : 'blue'"
        variant="soft"
        size="xs"
        class="shrink-0 mt-0.5"
      >
        {{ alert.severity }}
      </UBadge>
      <span class="text-gray-700">{{ alert.message }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { Alert } from '~/composables/useWebSocket'

defineProps<{ alerts: Alert[] }>()
</script>
