// @vitest-environment jsdom
import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { PlanetSceneController, PlanetSceneOptions, ProjectedCluster } from '../../src/cemetery3d/infrastructure/planetScene'
import type { CemeterySite, PlanetCluster } from '../../src/cemetery3d/domain/types'

const sceneMocks = vi.hoisted(() => {
  const controller: PlanetSceneController = {
    flyTo: vi.fn(),
    projectClusters: vi.fn((clusters: readonly PlanetCluster[]): ProjectedCluster[] =>
      clusters.map((cluster, idx) => ({
        cluster,
        x: 100 + idx * 40,
        y: 150,
        visible: true,
      })),
    ),
    getCameraDistance: vi.fn(() => 3.2),
    resize: vi.fn(),
    step: vi.fn(),
    dispose: vi.fn(),
  }

  let lastOptions: PlanetSceneOptions | undefined
  const createPlanetScene = vi.fn((_container: HTMLElement, options?: PlanetSceneOptions) => {
    lastOptions = options
    return controller
  })

  return {
    controller,
    createPlanetScene,
    getLastOptions: () => lastOptions,
    resetLastOptions: () => {
      lastOptions = undefined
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

  it('renders quick-jump pills for all 7 cities and flies to the clicked city', async () => {
    const host = mountPlanetView()
    await nextTick()

    const pills = Array.from(host.querySelectorAll<HTMLButtonElement>('[data-city-pill]'))
    const labels = pills.map((btn) => btn.textContent?.trim())
    expect(labels).toEqual([
      'New York',
      'Miami',
      'Moscow',
      'Berlin',
      'Paris (France)',
      'Tokyo',
      'Beijing (Pekin)',
    ])

    const parisPill = pills.find((btn) => btn.textContent?.includes('Paris (France)'))
    parisPill?.click()
    await nextTick()

    expect(sceneMocks.controller.flyTo).toHaveBeenCalledTimes(1)
    const [lat, lon, distance] = vi.mocked(sceneMocks.controller.flyTo).mock.calls[0]
    expect(lat).toBeCloseTo(48.86, 1)
    expect(lon).toBeCloseTo(2.35, 1)
    expect(distance).toBeGreaterThanOrEqual(1.00032)
    expect(distance).toBeLessThan(1.05)
  })

  it('renders projected cluster badges and single-cemetery pins, zooming on cluster click and selecting on pin click', async () => {
    const host = mountPlanetView()
    await nextTick()

    const onFrame = sceneMocks.getLastOptions()?.onFrame
    expect(onFrame).toBeTypeOf('function')

    // Mock projectClusters: hide the last cluster to verify back-face culling
    vi.mocked(sceneMocks.controller.projectClusters).mockImplementation((clusters) =>
      clusters.map((cluster, idx) => ({
        cluster,
        x: 120 + idx * 50,
        y: 200,
        visible: idx !== clusters.length - 1,
      })),
    )

    // Far zoom: multi-site clusters should appear
    onFrame?.(5.0)
    await nextTick()

    const badges = host.querySelectorAll<HTMLButtonElement>('[data-cluster-badge]')
    expect(badges.length).toBeGreaterThan(0)
    const firstBadge = badges[0]
    expect(Number(firstBadge.textContent?.trim())).toBeGreaterThan(1)
    expect(firstBadge.style.left).toBe('120px')
    expect(firstBadge.style.top).toBe('200px')

    firstBadge.click()
    await nextTick()
    expect(sceneMocks.controller.flyTo).toHaveBeenCalledTimes(1)
    const zoomedDistance = vi.mocked(sceneMocks.controller.flyTo).mock.calls[0][2]
    expect(zoomedDistance).toBeLessThan(5.0)
    expect(host.querySelector('[data-cemetery-card]')).toBeNull()

    // Close zoom: individual cemetery pins should appear
    vi.mocked(sceneMocks.controller.flyTo).mockClear()
    onFrame?.(1.00032)
    await nextTick()

    expect(host.querySelectorAll('[data-cluster-badge]')).toHaveLength(0)
    const pins = host.querySelectorAll<HTMLButtonElement>('[data-cemetery-pin]')
    // 21 sites total, 1 hidden by mock => 20 visible
    expect(pins).toHaveLength(20)

    pins[0].click()
    await nextTick()

    expect(sceneMocks.controller.flyTo).toHaveBeenCalledTimes(1)
    expect(host.querySelector('[data-cemetery-card]')).not.toBeNull()
  })

  it('shows selected cemetery details, emits enter-cemetery hook, and clears on close or reset', async () => {
    const onEnterCemetery = vi.fn()
    const host = mountPlanetView(onEnterCemetery)
    await nextTick()

    const onFrame = sceneMocks.getLastOptions()?.onFrame
    onFrame?.(1.00032)
    await nextTick()

    const pin = host.querySelector<HTMLButtonElement>('[data-cemetery-pin]')
    expect(pin).not.toBeNull()
    pin?.click()
    await nextTick()

    const card = host.querySelector('[data-cemetery-card]')
    expect(card).not.toBeNull()
    expect(card?.textContent).toContain('Enter Cemetery (Stage 2)')

    const enterBtn = host.querySelector<HTMLButtonElement>('[data-enter-cemetery]')
    enterBtn?.click()
    await nextTick()

    expect(onEnterCemetery).toHaveBeenCalledTimes(1)
    expect(onEnterCemetery.mock.calls[0][0]).toMatchObject({
      id: expect.any(String),
      name: expect.any(String),
      city: expect.any(String),
    })

    // Close button clears selection
    host.querySelector<HTMLButtonElement>('[data-close-card]')?.click()
    await nextTick()
    expect(host.querySelector('[data-cemetery-card]')).toBeNull()

    // Re-select and verify Reset View clears selection and flies to overview
    pin?.click()
    await nextTick()
    expect(host.querySelector('[data-cemetery-card]')).not.toBeNull()

    vi.mocked(sceneMocks.controller.flyTo).mockClear()
    host.querySelector<HTMLButtonElement>('[data-reset-view]')?.click()
    await nextTick()

    expect(host.querySelector('[data-cemetery-card]')).toBeNull()
    expect(sceneMocks.controller.flyTo).toHaveBeenCalledWith(0, 0, 3.2)
  })
})
