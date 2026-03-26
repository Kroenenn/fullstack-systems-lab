<template>
  <div style="height: 100vh; display: flex; flex-direction: column; overflow: hidden;">
    <ion-header style="flex-shrink: 0;">
      <ion-toolbar color="primary">
        <ion-buttons slot="start">
          <ion-button fill="clear" color="light" @click="router.back()">
            <ion-icon :icon="arrowBack" slot="icon-only" />
          </ion-button>
        </ion-buttons>
        <ion-title>Mapa GPS</ion-title>
      </ion-toolbar>
    </ion-header>

    <div style="position: relative; flex: 1; min-height: 0;">
      <div ref="mapEl" style="height: 100%; width: 100%;" />

      <div v-if="error" style="position: absolute; top: 12px; left: 12px; right: 12px; z-index: 1000;
        background: #b00020; color: white; padding: 10px 14px; border-radius: 8px; font-size: 14px;">
        {{ error }}
      </div>

      <ion-button
        style="position: absolute; bottom: 20px; right: 16px; z-index: 1000;"
        shape="round"
        color="primary"
        :disabled="loading"
        @click="locate"
      >
        <ion-icon :icon="locateOutline" slot="icon-only" />
      </ion-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  IonHeader, IonToolbar, IonTitle, IonButtons,
  IonButton, IonIcon,
} from '@ionic/vue'
import { arrowBack, locateOutline } from 'ionicons/icons'

const router = useRouter()
const mapEl = ref<HTMLElement | null>(null)
const { position, error, loading, getCurrentPosition } = useGeolocation()

let leafletMap: any = null
let marker: any = null

function getL(): any {
  return (window as any).L
}

onMounted(async () => {
  const L = getL()

  leafletMap = L.map(mapEl.value).setView([9.9281, -84.0907], 13)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors',
  }).addTo(leafletMap)
})

async function locate() {
  await getCurrentPosition()
  if (position.value && leafletMap) {
    const { latitude, longitude, accuracy } = position.value
    const L = getL()

    if (marker) marker.remove()
    marker = L.marker([latitude, longitude])
      .addTo(leafletMap)
      .bindPopup(`Mi posición · ±${accuracy.toFixed(0)} m`)
      .openPopup()
    leafletMap.setView([latitude, longitude], 16)
  }
}
</script>
