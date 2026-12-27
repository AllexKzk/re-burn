// @vitest-environment jsdom
import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { PlanetSceneController, PlanetSceneOptions, ProjectedCluster } from '../../src/cemetery3d/infrastructure/planetScene'
import type { CemeterySite, GeoPoint, PlanetCluster } from '../../src/cemetery3d/domain/types'

const sceneMocks = vi.hoisted(() => {
  let currentGeo: GeoPoint = { lat: 48.5, lon: 25.0 }
  const controller: PlanetSceneController = {
    flyTo: vi.fn((lat: number, lon: number) => {
      currentGeo = { lat, lon }
    }),
    projectClusters: vi.fn((clusters: readonly PlanetCluster[]): ProjectedCluster[] =>
      clusters.map((cluster, idx) => ({
        cluster,
        x: 100 + idx * 40,
        y: 150,
        visible: true,
      })),
    ),
    getCameraDistance: vi.fn(() => 2.85),
    getCameraGeoPoint: vi.fn(() => currentGeo),
    resize: vi.fn(),
    step: vi.fn(),
    dispose: vi.fn(),
  }

  let lastOptions: PlanetSceneOptions | undefined
  const createPlanetScene = vi.fn((_container: HTMLElement, options?: PlanetSceneOptions) => {
    lastOptions = options
    currentGeo = options?.initialCenter ?? { lat: 48.5, lon: 25.0 }
    return controller
  })

  return {
    controller,
    createPlanetScene,
    setCameraGeo: (pt: GeoPoint) => {
      currentGeo = pt
    },
    getLastOptions: () => lastOptions,
    resetLastOptions: () => {
      lastOptions = undefined
      currentGeo = { lat: 48.5, lon: 25.0 }
    },
  }
})

vi.mock('../../src/cemetery3d/infrastructure/planetScene', () => ({
  createPlanetScene: sceneMocks.createPlanetScene,
}))

import PlanetView from '../../src/cemetery3d/components/PlanetView.vue'

let cleanup: (() => void) | undefined

function mountPlanetView(onEnterCemetery?: (site: CemeterySite) => void): HTMLElement {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(PlanetView, onEnterCemetery ? { 'onEnter-cemetery': onEnterCemetery } : undefined)
  app.mount(host)
  cleanup = () => {
    app.unmount()
    host.remove()
  }
  return host
}

describe('PlanetView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    sceneMocks.resetLastOptions()
  })

  afterEach(() => {
    cleanup?.()
    cleanup = undefined
  })

  it('mounts planetScene in a full-viewport canvas host, renders HUD title & reset button, and disposes on unmount', async () => {
    const host = mountPlanetView()
    await nextTick()

    expect(sceneMocks.createPlanetScene).toHaveBeenCalledTimes(1)
    expect(host.querySelector('[data-planet-canvas]')).not.toBeNull()
    expect(host.textContent).toContain('RE:BURN')

    const resetBtn = host.querySelector('[data-reset-view]') as HTMLButtonElement | null
    expect(resetBtn).not.toBeNull()

    window.dispatchEvent(new Event('resize'))
    expect(sceneMocks.controller.resize).toHaveBeenCalledTimes(1)

    cleanup?.()
    cleanup = undefined
    expect(sceneMocks.controller.dispose).toHaveBeenCalledTimes(1)
  })

  it('renders quick-jump pills for Moscow, Minsk, and Rome and flies to the clicked city', async () => {
    const host = mountPlanetView()
    await nextTick()

    const pills = Array.from(host.querySelectorAll<HTMLButtonElement>('[data-city-pill]'))
    const labels = pills.map((btn) => btn.textContent?.trim())
    expect(labels).toEqual(['Moscow', 'Minsk', 'Rome'])

    const romePill = pills.find((btn) => btn.textContent?.includes('Rome'))
    romePill?.click()
    await nextTick()

    expect(sceneMocks.controller.flyTo).toHaveBeenCalledTimes(1)
    const [lat, lon, distance] = vi.mocked(sceneMocks.controller.flyTo).mock.calls[0]
    expect(lat).toBeCloseTo(41.92, 1)
    expect(lon).toBeCloseTo(12.5, 1)
    expect(distance).toBeGreaterThanOrEqual(1.0018)
    expect(distance).toBeLessThan(1.05)
  })

  it('renders projected cluster badges and single-cemetery pins, zooming on cluster click and selecting on pin click', async () => {
    const host = mountPlanetView()
    await nextTick()

    const onFrame = sceneMocks.getLastOptions()?.onFrame
    expect(onFrame).toBeTypeOf('function')

    vi.mocked(sceneMocks.controller.projectClusters).mockImplementation((clusters) =>
      clusters.map((cluster, idx) => ({
        cluster,
        x: 120 + idx * 50,
        y: 200,
        visible: idx !== clusters.length - 1,
      })),
    )

    // Regional zoom (2 clusters: Moscow+Minsk and Rome): 1 visible after back-face mock
    onFrame?.(3.8)
    await nextTick()

    const badges = host.querySelectorAll<HTMLButtonElement>('[data-cluster-badge]')
    expect(badges.length).toBeGreaterThan(0)
    const firstBadge = badges[0]
    expect(Number(firstBadge.textContent?.trim())).toBeGreaterThan(1)

    firstBadge.click()
    await nextTick()
    expect(sceneMocks.controller.flyTo).toHaveBeenCalledTimes(1)
    const zoomedDistance = vi.mocked(sceneMocks.controller.flyTo).mock.calls[0][2]
    expect(zoomedDistance).toBeLessThan(3.8)
    expect(host.querySelector('[data-cemetery-card]')).toBeNull()

    // City zoom above cloud dive threshold: 9 sites total, 1 hidden by mock => 8 visible
    vi.mocked(sceneMocks.controller.flyTo).mockClear()
    onFrame?.(1.0018)
    await nextTick()

    expect(host.querySelectorAll('[data-cluster-badge]')).toHaveLength(0)
    const pins = host.querySelectorAll<HTMLButtonElement>('[data-cemetery-pin]')
    expect(pins).toHaveLength(8)

    pins[0].click()
    await nextTick()

    expect(sceneMocks.controller.flyTo).toHaveBeenCalledTimes(1)
    expect(host.querySelector('[data-cemetery-card]')).not.toBeNull()
  })

  it('emits enter-cemetery via card button, second click on selected pin, or wheel zoom through clouds', async () => {
    const onEnterCemetery = vi.fn()
    const host = mountPlanetView(onEnterCemetery)
    await nextTick()

    const onFrame = sceneMocks.getLastOptions()?.onFrame
    onFrame?.(1.0012)
    await nextTick()
    expect(host.querySelector('[data-altitude-clouds]')).not.toBeNull()

    const pin = host.querySelector<HTMLButtonElement>('[data-cemetery-pin]')
    expect(pin).not.toBeNull()
    pin?.click()
    await nextTick()

    // 1. Clicking card button enters cemetery
    host.querySelector<HTMLButtonElement>('[data-enter-cemetery]')?.click()
    await nextTick()
    expect(onEnterCemetery).toHaveBeenCalledTimes(1)

    // 2. Clicking the already-selected pin a second time enters cemetery directly
    pin?.click()
    await nextTick()
    expect(onEnterCemetery).toHaveBeenCalledTimes(2)

    // Close card, hover camera over Moscow Novodevichy, and scroll-zoom across cloud dive threshold
    host.querySelector<HTMLButtonElement>('[data-close-card]')?.click()
    await nextTick()
    expect(host.querySelector('[data-cemetery-card]')).toBeNull()

    sceneMocks.setCameraGeo({ lat: 55.7244, lon: 37.5542 })
    onFrame?.(1.0015)
    onFrame?.(1.0007)
    await nextTick()
    expect(onEnterCemetery).toHaveBeenCalledTimes(3)
    expect(onEnterCemetery.mock.calls[2][0]).toMatchObject({
      id: 'moscow-novodevichy',
      city: 'Moscow',
    })

    // Reset View clears selection and flies back to Europe overview
    vi.mocked(sceneMocks.controller.flyTo).mockClear()
    host.querySelector<HTMLButtonElement>('[data-reset-view]')?.click()
    await nextTick()
    expect(sceneMocks.controller.flyTo).toHaveBeenCalledWith(48.5, 25, 2.85)
  })
})
