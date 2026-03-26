<template>
  <ion-item>
    <ion-label>
      <h2>{{ route.name }}</h2>
      <p>{{ route.origin }} → {{ route.destination }}</p>
    </ion-label>
    <ion-badge slot="end" color="primary">{{ route.code }}</ion-badge>
  </ion-item>
</template>

<script setup lang="ts">
import { IonItem, IonLabel, IonBadge } from '@ionic/vue'
import type { Route } from '~/composables/useApi'

defineProps<{ route: Route }>()
</script>
