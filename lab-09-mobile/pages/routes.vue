<template>
  <div class="ion-page">
    <ion-header>
      <ion-toolbar color="primary">
        <ion-buttons slot="start">
          <ion-button fill="clear" color="light" @click="router.back()">
            <ion-icon :icon="arrowBack" slot="icon-only" />
          </ion-button>
        </ion-buttons>
        <ion-title>Rutas</ion-title>
      </ion-toolbar>
      <ion-toolbar>
        <ion-searchbar v-model="search" placeholder="Buscar ruta..." />
      </ion-toolbar>
    </ion-header>

    <ion-content>
      <div v-if="loading" class="ion-padding ion-text-center">
        <ion-spinner />
      </div>
      <ion-list v-else>
        <RouteCard v-for="route in filtered" :key="route.id" :route="route" />
        <ion-item v-if="filtered.length === 0">
          <ion-label class="ion-text-center">Sin resultados</ion-label>
        </ion-item>
      </ion-list>
    </ion-content>
  </div>
</template>

<script setup lang="ts">
import {
  IonHeader, IonToolbar, IonTitle, IonContent,
  IonList, IonItem, IonLabel, IonSearchbar, IonSpinner,
  IonButtons, IonButton, IonIcon,
} from '@ionic/vue'
import { arrowBack } from 'ionicons/icons'
import type { Route } from '~/composables/useApi'

const router = useRouter()

const { fetchRoutes } = useApi()
const routes = ref<Route[]>([])
const search = ref('')
const loading = ref(true)

const filtered = computed(() => {
  const q = search.value.toLowerCase()
  return routes.value.filter(r =>
    r.name.toLowerCase().includes(q) ||
    r.origin.toLowerCase().includes(q) ||
    r.destination.toLowerCase().includes(q)
  )
})

onMounted(async () => {
  routes.value = await fetchRoutes()
  loading.value = false
})
</script>
