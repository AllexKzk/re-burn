// @vitest-environment jsdom
import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { buildCemeteryLayout } from '../src/cemetery3d/domain/cemeteryLayout'
import type {
  CemeterySceneController,
  CemeterySceneOptions,
  ProjectedPlotAnchor,
} from '../src/cemetery3d/infrastructure/cemeteryScene'
import type {
  PlanetSceneController,
  PlanetSceneOptions,
  ProjectedCluster,
} from '../src/cemetery3d/infrastructure/planetScene'
import type { PlanetCluster } from '../src/cemetery3d/domain/types'

const sceneMocks = vi.hoisted(() => {
  const planetController: PlanetSceneController = {
    flyTo: vi.fn(),
    projectClusters: vi.fn((clusters: readonly PlanetCluster[]): ProjectedCluster[] =>
      clusters.map((cluster, idx) => ({
        cluster,
        x: 100 + idx * 40,
        y: 150,
        visible: true,
      })),
    ),
    getCameraDistance: vi.fn(() => 2.85),
    getCameraGeoPoint: vi.fn(() => ({ lat: 48.5, lon: 25.0 })),
    resize: vi.fn(),
    step: vi.fn(),
    dispose: vi.fn(),
  }

  let lastPlanetOptions: PlanetSceneOptions | undefined
  const createPlanetScene = vi.fn((_container: HTMLElement, options?: PlanetSceneOptions) => {
    lastPlanetOptions = options
    return planetController
  })

  let lastCemeteryOptions: CemeterySceneOptions | undefined
  const createCemeteryScene = vi.fn((_container: HTMLElement, options?: CemeterySceneOptions): CemeterySceneController => {
    lastCemeteryOptions = options
    const layout = buildCemeteryLayout(options?.siteId ?? 'default-sanctuary')
    return {
      layout,
      setValuationState: vi.fn(),
      focusPlot: vi.fn(),
      resetCamera: vi.fn(),
      projectPlots: vi.fn((): ProjectedPlotAnchor[] =>
        layout.plots.map((p) => ({
          x: p.x,
          y: p.y,
          px: 120 + p.x * 90,
          py: 140 + p.y * 70,
          visible: true,
          monumentKind: p.monumentKind,
        })),
      ),
      resize: vi.fn(),
      step: vi.fn(),
      dispose: vi.fn(),
    }
  })

  return {
    planetController,
    createPlanetScene,
    createCemeteryScene,
    getLastPlanetOptions: () => lastPlanetOptions,
    getLastCemeteryOptions: () => lastCemeteryOptions,
    resetOptions: () => {
      lastPlanetOptions = undefined
      lastCemeteryOptions = undefined
    },
  }
})

vi.mock('../src/cemetery3d/infrastructure/planetScene', () => ({
  createPlanetScene: sceneMocks.createPlanetScene,
}))

vi.mock('../src/cemetery3d/infrastructure/cemeteryScene', () => ({
  createCemeteryScene: sceneMocks.createCemeteryScene,
}))

import { resetAuthStateForTests, useAuth } from '../src/auth/useAuth'
import App from '../src/App.vue'

const plots = Array.from({ length: 25 }, (_, index) => ({
  x: index % 5,
  y: Math.floor(index / 5),
  price: 1,
}))
let cleanup: (() => void) | undefined

beforeEach(() => {
  vi.clearAllMocks()
  sceneMocks.resetOptions()
  resetAuthStateForTests()
})

afterEach(() => {
  cleanup?.()
  cleanup = undefined
  vi.unstubAllGlobals()
})

async function mountApp(authenticated = true) {
  if (authenticated) {
    useAuth().currentUser.value = {
      id: 1,
      telegram_id: 123456,
      username: 'allexkzk',
      first_name: 'Alex',
      last_name: null,
      photo_url: null,
      balance: 20,
    }
  }
  const element = document.createElement('div')
  document.body.append(element)
  const app = createApp(App)
  app.mount(element)
  cleanup = () => {
    app.unmount()
    element.remove()
  }
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  return element
}

async function mount(authenticated = true) {
  const element = await mountApp(authenticated)
  sceneMocks.getLastPlanetOptions()?.onFrame?.(1.0018)
  await nextTick()
  element.querySelector<HTMLButtonElement>('[data-cemetery-pin]')?.click()
  await nextTick()
  element.querySelector<HTMLButtonElement>('[data-enter-cemetery]')?.click()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  return element
}

test('renders 3D Planet by default with header location, profile icon, and no view toggle', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots }) }))
  const element = await mountApp(false)

  expect(element.querySelector('[data-view-toggle]')).toBeNull()
  expect(element.querySelector('[data-header-location]')?.textContent?.trim()).toBe('GLOBAL SANCTUARY')
  expect(element.querySelector('[data-profile-button]')).not.toBeNull()
  expect(element.querySelector('[data-planet-canvas]')).not.toBeNull()
  expect(element.querySelectorAll('[data-plot]')).toHaveLength(0)

  sceneMocks.getLastPlanetOptions()?.onFrame?.(1.0018)
  await nextTick()
  element.querySelector<HTMLButtonElement>('[data-cemetery-pin]')?.click()
  await nextTick()
  element.querySelector<HTMLButtonElement>('[data-enter-cemetery]')?.click()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()

  expect(element.querySelector('[data-cemetery-canvas]')).not.toBeNull()
  expect(element.querySelector('[data-cloud-transition]')).not.toBeNull()
  expect(element.querySelectorAll('[data-plot]')).toHaveLength(25)

  ;(element.querySelector('[data-back-to-planet]') as HTMLButtonElement | null)?.click()
  await nextTick()
  expect(element.querySelector('[data-planet-canvas]')).not.toBeNull()
})

test('blocks plot purchase and archive upload until user signs in via Telegram', async () => {
  const mockFetch = vi.fn().mockImplementation(async (input: string) => {
    if (input === '/cemetery') return { ok: true, json: async () => ({ plots }) }
    return { ok: false }
  })
  vi.stubGlobal('fetch', mockFetch)
  const element = await mount(false)
  ;(element.querySelector('[data-plot]') as HTMLButtonElement).click()
  await nextTick()

  expect(element.querySelector('[data-auth-gate]')).not.toBeNull()
  expect(element.querySelector('#price')).toBeNull()
  expect(element.querySelector('[data-archive-input]')).toBeNull()
  expect(element.querySelector('[data-chat-form]')).toBeNull()
  expect(mockFetch).not.toHaveBeenCalledWith('/cemetery/plots', expect.anything())
})

test('loads the 3D cemetery and displays 25 projected plot prices', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots }) }))
  const element = await mount()
  expect(fetch).toHaveBeenCalledWith('/cemetery')
  const cells = element.querySelectorAll('[data-plot]')
  expect(cells).toHaveLength(25)
  expect(cells[0]?.textContent).toContain('$1.00')
})

test('submits a selected plot and displays the returned neighbor price', async () => {
  const updated = plots.map((plot) =>
    plot.x === 0 && plot.y === 0
      ? { ...plot, price: 10 }
      : plot.x === 1 && plot.y === 0
        ? { ...plot, price: 4.31091 }
        : plot,
  )
  const mockFetch = vi.fn().mockImplementation(async (input: string) => {
    if (input === '/cemetery') return { ok: true, json: async () => ({ plots }) }
    if (input === '/cemetery/plots') return { ok: true, json: async () => ({ plots: updated }) }
    if (input.startsWith('/auth/')) return { ok: false }
    return { ok: true, json: async () => ({ chunk_count: 0, profile: null }) }
  })
  vi.stubGlobal('fetch', mockFetch)
  const element = await mount()
  ;(element.querySelector('[data-plot]') as HTMLButtonElement).click()
  await nextTick()
  const input = element.querySelector('#price') as HTMLInputElement
  input.value = '10'
  input.dispatchEvent(new Event('input'))
  input.form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  expect(mockFetch).toHaveBeenCalledWith(
    '/cemetery/plots',
    expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ x: 0, y: 0, price: 10 }),
    }),
  )
  expect(element.querySelectorAll('[data-plot]')[1]?.textContent).toContain('$4.31')
})

test('reports invalid prices and failed updates without changing displayed prices', async () => {
  const mockFetch = vi.fn().mockImplementation(async (input: string) => {
    if (input === '/cemetery') return { ok: true, json: async () => ({ plots }) }
    if (input === '/cemetery/plots') return { ok: false }
    if (input.startsWith('/auth/')) return { ok: false }
    return { ok: true, json: async () => ({ chunk_count: 0, profile: null }) }
  })
  vi.stubGlobal('fetch', mockFetch)
  const element = await mount()
  ;(element.querySelector('[data-plot]') as HTMLButtonElement).click()
  await nextTick()
  const input = element.querySelector('#price') as HTMLInputElement
  const form = element.querySelector('form') as HTMLFormElement
  input.value = '0.5'
  input.dispatchEvent(new Event('input'))
  form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await nextTick()
  expect(element.querySelector('[role=alert]')?.textContent).toContain('at least $1')
  expect(mockFetch).not.toHaveBeenCalledWith('/cemetery/plots', expect.anything())
  input.value = '10'
  input.dispatchEvent(new Event('input'))
  form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  expect(element.querySelector('[role=alert]')?.textContent).toContain('Unable to update')
  expect(element.querySelector('[data-plot]')?.textContent).toContain('$1.00')
})

test('offers retry after loading fails', async () => {
  let cemeteryCalls = 0
  const mockFetch = vi.fn().mockImplementation(async (input: string) => {
    if (input === '/cemetery') {
      cemeteryCalls += 1
      if (cemeteryCalls === 1) throw new Error('offline')
      return { ok: true, json: async () => ({ plots }) }
    }
    return { ok: false }
  })
  vi.stubGlobal('fetch', mockFetch)
  const element = await mount()
  expect(element.querySelector('[role=alert]')?.textContent).toContain('Unable to load')
  ;(element.querySelector('.retry') as HTMLButtonElement).click()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  expect(element.querySelectorAll('[data-plot]')).toHaveLength(25)
})

test('keeps a large price accessible and uses the same plot coordinates as the details', async () => {
  const expensive = plots.map((plot, index) => (index === 0 ? { ...plot, price: 1000000 } : plot))
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots: expensive }) }))
  const element = await mount()
  const cell = element.querySelector('[data-plot]') as HTMLButtonElement
  expect(cell.getAttribute('title')).toBe('$1000000.00')
  expect(cell.getAttribute('aria-label')).toBe('Plot 1, 1: $1000000.00')
  cell.click()
  await nextTick()
  expect(element.querySelector('.detail-row')?.textContent).toContain('1 / 1')
})

test('shows large finite prices as dollars and cents without exponential notation', async () => {
  const expensive = plots.map((plot, index) => (index === 0 ? { ...plot, price: 1e21 } : plot))
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots: expensive }) }))
  const element = await mount()
  const cell = element.querySelector('[data-plot]') as HTMLButtonElement
  expect(cell.title).toBe('$1000000000000000000000.00')
  cell.click()
  await nextTick()
  expect(element.querySelectorAll('.detail-row')[1]?.textContent).toContain('$1000000000000000000000.00')
})

test('blocks persona chat until plot is bought, then unlocks chat and updates balance', async () => {
  const boughtPlots = plots.map((plot) =>
    plot.x === 0 && plot.y === 0 ? { ...plot, price: 10, owner_user_id: 1 } : plot,
  )
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(async (input: string) => {
      if (input === '/auth/me') return { ok: true, json: async () => ({ user: useAuth().currentUser.value }) }
      if (input === '/cemetery') return { ok: true, json: async () => ({ plots }) }
      if (input === '/cemetery/plots') return { ok: true, json: async () => ({ plots: boughtPlots, balance: 10 }) }
      return { ok: true, json: async () => ({ chunk_count: 0, profile: null }) }
    }),
  )
  const element = await mount()
  expect(element.querySelector('[data-user-balance]')?.textContent).toContain('$20.00')
  expect(element.querySelector('[data-chat-form]')).toBeNull()

  ;(element.querySelector('[data-plot]') as HTMLButtonElement).click()
  await nextTick()
  expect(element.querySelector('[data-purchase-gate]')).not.toBeNull()
  expect(element.querySelector('[data-chat-form]')).toBeNull()

  const input = element.querySelector('#price') as HTMLInputElement
  input.value = '10'
  input.dispatchEvent(new Event('input'))
  input.form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()

  expect(element.querySelector('[data-user-balance]')?.textContent).toContain('$10.00')
  expect(element.querySelector('[data-purchase-gate]')).toBeNull()
  expect(element.querySelector('#price')).toBeNull()
  expect(element.querySelector('[data-plot-owned]')).not.toBeNull()
  expect(element.querySelector('[data-open-chat]')).not.toBeNull()
})
