<template>
  <ion-card>
    <ion-card-header>
      <ion-card-subtitle>Posición GPS</ion-card-subtitle>
    </ion-card-header>
    <ion-card-content>
      <div v-if="position">
        <p><strong>Lat:</strong> {{ position.latitude.toFixed(6) }}</p>
        <p><strong>Lon:</strong> {{ position.longitude.toFixed(6) }}</p>
        <p><strong>Precisión:</strong> ±{{ position.accuracy.toFixed(0) }} m</p>
      </div>
      <p v-else-if="error" color="danger">{{ error }}</p>
      <p v-else>Sin posición — presione el botón para obtener GPS.</p>
      <ion-button
        expand="block"
        size="small"
        :disabled="loading"
        class="ion-margin-top"
        @click="getCurrentPosition"
      >
        <ion-spinner v-if="loading" name="crescent" />
        <span v-else>Obtener posición</span>
      </ion-button>
    </ion-card-content>
  </ion-card>
</template>

<script setup lang="ts">
import {
  IonCard, IonCardHeader, IonCardSubtitle, IonCardContent,
  IonButton, IonSpinner,
} from '@ionic/vue'
import { useGeolocation } from '~/composables/useGeolocation'

const { position, error, loading, getCurrentPosition } = useGeolocation()
</script>
