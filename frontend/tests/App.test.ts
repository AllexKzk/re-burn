// @vitest-environment jsdom
import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { PlanetSceneController, PlanetSceneOptions, ProjectedCluster } from '../src/cemetery3d/infrastructure/planetScene'
import type { PlanetCluster } from '../src/cemetery3d/domain/types'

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

vi.mock('../src/cemetery3d/infrastructure/planetScene', () => ({
  createPlanetScene: sceneMocks.createPlanetScene,
}))

import App from '../src/App.vue'

const plots = Array.from({ length: 25 }, (_, index) => ({ x: index % 5, y: Math.floor(index / 5), price: 1 }))
let cleanup: (() => void) | undefined

beforeEach(() => {
  vi.clearAllMocks()
  sceneMocks.resetLastOptions()
})

afterEach(() => {
  cleanup?.()
  cleanup = undefined
  vi.unstubAllGlobals()
})

async function mountApp() {
  const element = document.createElement('div')
  document.body.append(element)
  const app = createApp(App)
  app.mount(element)
  cleanup = () => { app.unmount(); element.remove() }
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  return element
}

async function mount() {
  const element = await mountApp()
  ;(element.querySelector('[data-view-toggle="grid"]') as HTMLButtonElement | null)?.click()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  return element
}

test('renders 3D Planet as the default landing view and toggles to Plot Grid and back', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots }) }))
  const element = await mountApp()

  const planetToggle = element.querySelector('[data-view-toggle="planet"]') as HTMLButtonElement | null
  const gridToggle = element.querySelector('[data-view-toggle="grid"]') as HTMLButtonElement | null
  expect(planetToggle?.getAttribute('aria-pressed')).toBe('true')
  expect(gridToggle?.getAttribute('aria-pressed')).toBe('false')
  expect(element.querySelector('[data-planet-canvas]')).not.toBeNull()
  expect(element.querySelectorAll('[data-plot]')).toHaveLength(0)

  gridToggle?.click()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()

  expect(planetToggle?.getAttribute('aria-pressed')).toBe('false')
  expect(gridToggle?.getAttribute('aria-pressed')).toBe('true')
  expect(element.querySelector('[data-planet-canvas]')).toBeNull()
  expect(element.querySelectorAll('[data-plot]')).toHaveLength(25)

  planetToggle?.click()
  await nextTick()
  expect(element.querySelector('[data-planet-canvas]')).not.toBeNull()
})

test('enters Plot Grid when PlanetView emits enter-cemetery', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots }) }))
  const element = await mountApp()

  const minDistance = sceneMocks.getLastOptions()?.minDistance ?? 1.00032
  sceneMocks.getLastOptions()?.onFrame?.(minDistance)
  await nextTick()

  const pin = element.querySelector<HTMLButtonElement>('[data-cemetery-pin]')
  expect(pin).not.toBeNull()
  pin?.click()
  await nextTick()

  const enterBtn = element.querySelector<HTMLButtonElement>('[data-enter-cemetery]')
  expect(enterBtn).not.toBeNull()
  enterBtn?.click()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()

  expect(element.querySelector('[data-view-toggle="grid"]')?.getAttribute('aria-pressed')).toBe('true')
  expect(element.querySelectorAll('[data-plot]')).toHaveLength(25)
})

test('loads the cemetery and displays 25 prices', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots }) }))
  const element = await mount()
  expect(fetch).toHaveBeenCalledWith('/cemetery')
  const cells = element.querySelectorAll('[data-plot]')
  expect(cells).toHaveLength(25)
  expect(cells[0]?.textContent).toContain('$1.00')
})

test('submits a selected plot and displays the returned neighbor price', async () => {
  const updated = plots.map((plot) => plot.x === 0 && plot.y === 0 ? { ...plot, price: 10 } : plot.x === 1 && plot.y === 0 ? { ...plot, price: 4.31091 } : plot)
  const mockFetch = vi.fn().mockResolvedValueOnce({ ok: true, json: async () => ({ plots }) }).mockResolvedValueOnce({ ok: true, json: async () => ({ plots: updated }) })
  vi.stubGlobal('fetch', mockFetch)
  const element = await mount()
  ;(element.querySelector('[data-plot]') as HTMLButtonElement).click()
  await nextTick()
  const input = element.querySelector('#price') as HTMLInputElement
  input.value = '10'
  input.dispatchEvent(new Event('input'))
  element.querySelector('form')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  expect(mockFetch).toHaveBeenLastCalledWith('/cemetery/plots', expect.objectContaining({ method: 'POST', body: JSON.stringify({ x: 0, y: 0, price: 10 }) }))
  expect(element.querySelectorAll('[data-plot]')[1]?.textContent).toContain('$4.31')
})

test('reports invalid prices and failed updates without changing displayed prices', async () => {
  const mockFetch = vi.fn().mockResolvedValueOnce({ ok: true, json: async () => ({ plots }) }).mockResolvedValueOnce({ ok: false })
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
  expect(mockFetch).toHaveBeenCalledTimes(1)
  input.value = '10'
  input.dispatchEvent(new Event('input'))
  form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  expect(element.querySelector('[role=alert]')?.textContent).toContain('Unable to update')
  expect(element.querySelector('[data-plot]')?.textContent).toContain('$1.00')
})

test('offers retry after loading fails', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({ ok: true, json: async () => ({ plots }) }))
  const element = await mount()
  expect(element.querySelector('[role=alert]')?.textContent).toContain('Unable to load')
  ;(element.querySelector('.retry') as HTMLButtonElement).click()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  expect(element.querySelectorAll('[data-plot]')).toHaveLength(25)
})

test('keeps a large price accessible and uses the same plot coordinates as the details', async () => {
  const expensive = plots.map((plot, index) => index === 0 ? { ...plot, price: 1000000 } : plot)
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
  const expensive = plots.map((plot, index) => index === 0 ? { ...plot, price: 1e21 } : plot)
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots: expensive }) }))
  const element = await mount()
  const cell = element.querySelector('[data-plot]') as HTMLButtonElement
  expect(cell.title).toBe('$1000000000000000000000.00')
  cell.click()
  await nextTick()
  expect(element.querySelectorAll('.detail-row')[1]?.textContent).toContain('$1000000000000000000000.00')
})
