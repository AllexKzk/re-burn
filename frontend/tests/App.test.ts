// @vitest-environment jsdom
import { createApp, nextTick } from 'vue'
import { afterEach, expect, test, vi } from 'vitest'
import App from '../src/App.vue'

const plots = Array.from({ length: 25 }, (_, index) => ({ x: index % 5, y: Math.floor(index / 5), price: 1 }))
let cleanup: (() => void) | undefined

afterEach(() => {
  cleanup?.()
  cleanup = undefined
  vi.unstubAllGlobals()
})

async function mount() {
  const element = document.createElement('div')
  document.body.append(element)
  const app = createApp(App)
  app.mount(element)
  cleanup = () => { app.unmount(); element.remove() }
  await new Promise((resolve) => setTimeout(resolve, 0))
  await nextTick()
  return element
}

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

test('renders the persona chat drawer when a plot is selected', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ plots }) }))
  const element = await mount()
  expect(element.querySelector('[data-chat-form]')).toBeNull()
  ;(element.querySelector('[data-plot]') as HTMLButtonElement).click()
  await nextTick()
  expect(element.querySelector('[data-chat-form]')).not.toBeNull()
})
