<template>
  <div class="ion-page">
    <ion-header>
      <ion-toolbar color="primary">
        <ion-title>SIMOVI Mobile</ion-title>
      </ion-toolbar>
    </ion-header>

    <ion-content class="ion-padding">
      <ion-card>
        <ion-card-header>
          <ion-card-subtitle>Rutas activas</ion-card-subtitle>
          <ion-card-title>{{ routeCount }}</ion-card-title>
        </ion-card-header>
      </ion-card>

      <GpsStatus />

      <ion-button expand="block" router-link="/routes" class="ion-margin-top">
        Ver Rutas
      </ion-button>
      <ion-button expand="block" fill="outline" router-link="/map" class="ion-margin-top">
        Abrir Mapa GPS
      </ion-button>
    </ion-content>
  </div>
</template>

<script setup lang="ts">
import {
  IonHeader, IonToolbar, IonTitle, IonContent,
  IonCard, IonCardHeader, IonCardSubtitle, IonCardTitle,
  IonButton,
} from '@ionic/vue'

const { fetchRoutes } = useApi()
const routeCount = ref(0)

onMounted(async () => {
  const routes = await fetchRoutes()
  routeCount.value = routes.length
})
</script>
