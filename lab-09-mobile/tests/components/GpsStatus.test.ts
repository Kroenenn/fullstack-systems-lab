import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { ref } from 'vue'

const ionStubs = {
  IonCard: { template: '<div><slot /></div>' },
  IonCardHeader: { template: '<div><slot /></div>' },
  IonCardSubtitle: { template: '<div><slot /></div>' },
  IonCardContent: { template: '<div><slot /></div>' },
  IonButton: { template: '<button><slot /></button>' },
  IonSpinner: { template: '<span />' },
}

// useGeolocation como vi.fn() para poder usar mockReturnValueOnce
vi.mock('~/composables/useGeolocation', () => ({
  useGeolocation: vi.fn(() => ({
    position: ref(null),
    error: ref(null),
    loading: ref(false),
    getCurrentPosition: vi.fn(),
  })),
}))

import GpsStatus from '~/components/GpsStatus.vue'
import { useGeolocation } from '~/composables/useGeolocation'

describe('GpsStatus', () => {
  it('muestra mensaje por defecto sin posición', () => {
    const wrapper = mount(GpsStatus, { global: { stubs: ionStubs } })
    expect(wrapper.text()).toContain('Sin posición')
  })

  it('muestra coordenadas cuando hay posición', () => {
    vi.mocked(useGeolocation).mockReturnValueOnce({
      position: ref({ latitude: 9.9281, longitude: -84.0907, accuracy: 12 }),
      error: ref(null),
      loading: ref(false),
      getCurrentPosition: vi.fn(),
    })

    const wrapper = mount(GpsStatus, { global: { stubs: ionStubs } })
    expect(wrapper.text()).toContain('9.928100')
    expect(wrapper.text()).toContain('-84.090700')
    expect(wrapper.text()).toContain('±12')
  })

  it('muestra el error cuando falla el GPS', () => {
    vi.mocked(useGeolocation).mockReturnValueOnce({
      position: ref(null),
      error: ref('Posición no disponible'),
      loading: ref(false),
      getCurrentPosition: vi.fn(),
    })

    const wrapper = mount(GpsStatus, { global: { stubs: ionStubs } })
    expect(wrapper.text()).toContain('Posición no disponible')
  })
})
