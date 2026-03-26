import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import RouteCard from '~/components/RouteCard.vue'
import type { Route } from '~/composables/useApi'

// Stubs con template para que el slot se renderice y wrapper.text() funcione
const ionStubs = {
  IonItem: { template: '<div><slot /></div>' },
  IonLabel: { template: '<div><slot /></div>' },
  IonBadge: { template: '<span><slot /></span>' },
}

const route: Route = {
  id: 1,
  code: 'R01',
  name: 'Ruta Escazu',
  origin: 'San Jose',
  destination: 'Escazu',
}

describe('RouteCard', () => {
  it('muestra el nombre de la ruta', () => {
    const wrapper = mount(RouteCard, { props: { route }, global: { stubs: ionStubs } })
    expect(wrapper.text()).toContain('Ruta Escazu')
  })

  it('muestra origen → destino', () => {
    const wrapper = mount(RouteCard, { props: { route }, global: { stubs: ionStubs } })
    expect(wrapper.text()).toContain('San Jose')
    expect(wrapper.text()).toContain('Escazu')
  })

  it('muestra el código de ruta', () => {
    const wrapper = mount(RouteCard, { props: { route }, global: { stubs: ionStubs } })
    expect(wrapper.text()).toContain('R01')
  })
})
